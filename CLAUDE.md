# CLAUDE.md — LoL Replay Stats Microservice

## 🎯 Objectif

Microservice **simple** qui prend en entrée un fichier `.rofl` (replay League of Legends)
et retourne les **stats scoreboard enrichies** des 10 joueurs (DPM, GPM, CS/min, KP%, etc.).

Cas d'usage : analyser nos games customs sans passer par la Tournament API de Riot.

**Non-objectifs** (volontairement) :

- Pas de frontend web
- Pas de tracking de positions / wards / pathing
- Pas de base de données persistante au début (stateless)
- Pas de support multi-patch garanti pour le payload chiffré

---

## 🧠 Contexte technique : le format `.rofl`

À lire avant de coder. Important pour ne pas partir dans la mauvaise direction.

### Deux versions du format

- **ROFL** (pre-patch 14.9) : ancien format, payload partiellement parsable.
- **ROFL2** (patch 14.11+) : nouveau format. **Le payload (données de packets) est chiffré
  et obfusqué, et l'obfuscation change à chaque patch.** Aucun parser open-source ne
  décode le payload de façon fiable sans émulateur (Unicorn Engine + binaire LoL).

### Ce qui est accessible SANS décoder le payload

Heureusement, **les stats scoreboard sont stockées en clair dans un blob JSON de metadata**
embarqué dans le fichier `.rofl`, peu importe la version. C'est exactement ce qu'on veut.

Ce blob contient pour chaque joueur :

- `NAME`, `SKIN` (champion), `TEAM` (100/200), `WIN` ("Win"/"Fail")
- `CHAMPIONS_KILLED`, `NUM_DEATHS`, `ASSISTS`
- `GOLD_EARNED`, `MINIONS_KILLED`, `NEUTRAL_MINIONS_KILLED`
- `TOTAL_DAMAGE_DEALT_TO_CHAMPIONS`, `PHYSICAL_DAMAGE_DEALT_TO_CHAMPIONS`,
  `MAGIC_DAMAGE_DEALT_TO_CHAMPIONS`, `TRUE_DAMAGE_DEALT_TO_CHAMPIONS`
- `TOTAL_DAMAGE_TAKEN`, `DAMAGE_SELF_MITIGATED`
- `VISION_SCORE`, `WARD_PLACED`, `WARD_KILLED`, `VISION_WARDS_BOUGHT_IN_GAME`
- `TURRET_KILLS`, `BARRACKS_KILLED` (inhibs), `DRAGON_KILLS`, `BARON_KILLS`
- `LARGEST_KILLING_SPREE`, `LARGEST_MULTI_KILL`
- `ITEM0`..`ITEM6`, `KEYSTONE_ID`, etc.

Et au niveau game : `gameLength` (ms), `gameVersion`, `gameMode`.

### Structure binaire du `.rofl`

[ Magic "RIOT\0\0" ]
[ Header (signature + lengths/offsets) ]
[ metadata length (uint32) ]
[ payload header length (uint16) ]
[ ... ]
[ JSON metadata blob ] ← CE QU'ON VEUT
[ Payload header ]
[ Chunks chiffrés ] ← on ignore
[ Keyframes chiffrés ] ← on ignore

Le JSON metadata peut être extrait en lisant les offsets du header. Plusieurs parsers
open-source font déjà ça :

### Références à consulter en priorité

1. **`Fraxiinus.Rofl.Extract.Data`** (C#, NuGet) — parser le plus à jour, supporte
   ROFL et ROFL2. Bonne référence pour comprendre la structure.
   https://github.com/fraxiinus/roflxd
2. **`lolrofl`** (Rust) — `cargo install --bin lolrofl --features "clap json payload"`.
   Permet d'extraire metadata en JSON via CLI, utile pour valider notre parser.
3. Gist Python rapide pour comprendre le header :
   https://gist.github.com/neko-neko-nyan/82b6119a23eb65cc5b0222bb8448310b
4. Article 2025 de Henry Zhu sur le scraping LoL — explique pourquoi le payload est
   inaccessible sans émulateur : https://maknee.github.io/blog/2025/League-Data-Scraping/

**Avant d'écrire le parser, lire l'implémentation Fraxiinus pour confirmer le layout
exact des offsets du header ROFL2.** Ne pas se fier uniquement à la mémoire.

---

## 🏗️ Stack & architecture

- **Langage** : Python 3.11+
- **Framework** : FastAPI (1 endpoint d'upload) + Uvicorn
- **CLI** : Typer (pour tester sans HTTP)
- **Tests** : pytest
- **Pas de DB**, pas de queue, pas de Docker au début (à ajouter si besoin plus tard)

### Arborescence cible

lol-replay-stats/
├── CLAUDE.md
├── README.md
├── pyproject.toml
├── src/
│ └── lol_replay_stats/
│ ├── init.py
│ ├── parser.py # Parsing binaire du .rofl → dict metadata brut
│ ├── stats.py # Enrichissement : DPM, GPM, CS/min, KP%, etc.
│ ├── models.py # Pydantic : PlayerStats, GameStats
│ ├── api.py # FastAPI app (POST /replays)
│ └── cli.py # Typer CLI (parse / serve)
├── tests/
│ ├── fixtures/ # .rofl d'exemple (gitignored si trop lourds)
│ ├── test_parser.py
│ └── test_stats.py
└── .gitignore

---

## 📦 Composants

### 1. `parser.py` — extraction du JSON metadata

Une seule fonction publique :

```python
def parse_rofl(path: str | Path) -> dict:
    """Lit un .rofl et retourne le dict JSON metadata brut (clés Riot non transformées)."""
```

Étapes :

1. Vérifier le magic `RIOT` au début.
2. Lire le header pour récupérer `metadataOffset` et `metadataLength`.
3. Seek + read + `json.loads()`.
4. Le champ `statsJson` du metadata est lui-même une string JSON → re-parser.
5. Retourner `{ "game": {...}, "players": [...] }` (10 entrées).

⚠️ Bien gérer ROFL vs ROFL2 (le magic / layout diffère légèrement). Détecter via le
header et brancher sur la bonne fonction.

### 2. `stats.py` — enrichissement

```python
def enrich(raw: dict) -> GameStats: ...
```

Stats dérivées à calculer **par joueur** :

- `cs = MINIONS_KILLED + NEUTRAL_MINIONS_KILLED`
- `cs_per_min = cs / minutes`
- `gold_per_min = GOLD_EARNED / minutes`
- `damage_per_min = TOTAL_DAMAGE_DEALT_TO_CHAMPIONS / minutes`
- `damage_taken_per_min = TOTAL_DAMAGE_TAKEN / minutes`
- `kda = (K + A) / max(D, 1)`
- `kill_participation = (K + A) / team_total_kills`
- `damage_share = damage / team_total_damage`
- `gold_share = gold / team_total_gold`
- Répartition `physical_pct / magic_pct / true_pct` des dégâts

`minutes = gameLength_ms / 1000 / 60` (arrondi à 2 décimales).

Au niveau **game** : durée, patch, mode, équipe gagnante, totaux par équipe.

### 3. `models.py` — Pydantic

`PlayerStats`, `TeamStats`, `GameStats`. Sérialisation JSON propre pour l'API.

### 4. `api.py` — FastAPI

Un seul endpoint utile :
POST /replays multipart/form-data, champ "file" = .rofl
→ 200 { game: {...}, teams: [...], players: [...] }
Plus un `GET /health`. C'est tout. Pas d'auth, pas d'upload persistant — on parse en
mémoire et on renvoie le JSON.

### 5. `cli.py` — Typer

lol-stats parse path/to/game.rofl # affiche le JSON enrichi (joli, via rich)
lol-stats parse path/to/game.rofl --raw # JSON metadata brut
lol-stats parse path/to/game.rofl -o out.json # écrit dans un fichier
lol-stats serve --port 8000 # lance l'API FastAPI

---

## 🧪 Tests

- `tests/fixtures/` doit contenir au moins **un `.rofl` ROFL2 récent** et idéalement un
  ancien ROFL pour valider les deux branches du parser.
- `test_parser.py` : vérifie qu'on extrait bien 10 joueurs, que les noms et champions
  sont cohérents, que `gameLength > 0`.
- `test_stats.py` : vérifie les calculs (DPM, KP%, somme des `damage_share` ≈ 1.0 par
  équipe, etc.).
- Validation croisée : passer le même `.rofl` dans `lolrofl` (Rust CLI) et comparer le
  JSON metadata pour s'assurer qu'on lit la même chose.

---

## 🚀 Comment tester rapidement (DX)

C'est le critère #1 du projet. Après `pip install -e .` :

```bash
# Le plus simple : CLI direct sur un fichier local
lol-stats parse ~/Documents/League\ of\ Legends/Replays/EUW1-1234567.rofl

# Pour tester l'API
lol-stats serve
curl -F "file=@game.rofl" http://localhost:8000/replays | jq
```

Pas de docker compose, pas de migration, pas de seed. Un `pip install` et c'est jouable.

---

## ⚠️ Pièges connus

1. **Ne PAS essayer de décoder le payload chiffré.** C'est un trou noir, ça change à
   chaque patch, et on n'en a pas besoin pour le scoreboard.
2. **`statsJson` est une string dans le JSON metadata** — il faut faire `json.loads()`
   deux fois. Erreur classique.
3. **Compatibilité ROFL2** : si Riot change le layout du header dans un futur patch,
   notre parser pourrait casser. Garder le code de lecture du header isolé et bien testé.
4. **Encodage des noms de joueurs** : UTF-8, attention aux Riot IDs avec `#TAG`.
5. **Champions** : le champ s'appelle `SKIN` dans le metadata Riot — c'est en réalité le
   nom interne du champion (ex: `MonkeyKing` pour Wukong). Prévoir un mapping si on veut
   les noms d'affichage propres (Data Dragon).
6. **Taille des fichiers** : un `.rofl` peut faire 20–40 Mo. Configurer FastAPI pour
   accepter des uploads jusqu'à ~100 Mo.

---

## 🗺️ Roadmap (post-MVP, pour info)

- Mapping `championId` / `SKIN` → nom propre via Data Dragon (cache local)
- Endpoint `POST /replays/batch` pour analyser plusieurs replays d'un coup et sortir
  des stats agrégées par joueur sur N games
- Persistance optionnelle (SQLite) pour historiser les customs
- Export CSV des stats pour Google Sheets

Mais **rien de tout ça dans le MVP**. MVP = parse un `.rofl`, sort un JSON enrichi.
Quelques notes hors-fichier :
Le point critique à retenir : sur les patches récents (ROFL2, 14.9+), le payload — qui contiendrait les events détaillés (dégâts par skill, positions, timings de kills) — est chiffré et obfusqué d'une façon qui change à chaque patch. Tous les projets sérieux qui essaient d'aller plus loin (Henry Zhu, pyLoL) finissent par utiliser soit un émulateur Unicorn sur le binaire LoL, soit un script qui lance le client et fait du scraping mémoire / OCR. C'est lourd et fragile.
La bonne nouvelle : le scoreboard complet (ce que tu veux) est dans le blob JSON metadata en clair, et c'est trivial à extraire. Donc ton MVP est tout à fait réaliste avec juste du Python pur, sans dépendance bizarre.
