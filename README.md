# LoL Replay Stats

Parse League of Legends `.rofl` replay files and extract enriched scoreboard stats (DPM, GPM, CS/min, KP%, damage share, etc.) for all 10 players.

Supports **ROFL2** (patch 14.9+) and legacy ROFL formats.

## Install

```bash
pip install -e .

# With dev dependencies (pytest, httpx):
pip install -e ".[dev]"
```

## CLI Usage

```bash
# Parse a replay and print enriched stats
lol-stats parse game.rofl

# Raw metadata (as stored in the file)
lol-stats parse game.rofl --raw

# Save to file
lol-stats parse game.rofl -o stats.json
```

## API Usage

```bash
# Start the server
lol-stats serve --port 8000

# Upload a replay
curl -F "file=@game.rofl" http://localhost:8000/replays | jq

# Health check
curl http://localhost:8000/health
```

## Tests

```bash
pytest
```

## Enriched Stats Per Player

| Stat | Formula |
|------|---------|
| CS | `MINIONS_KILLED + NEUTRAL_MINIONS_KILLED` |
| CS/min | `CS / minutes` |
| GPM | `GOLD_EARNED / minutes` |
| DPM | `TOTAL_DAMAGE_DEALT_TO_CHAMPIONS / minutes` |
| KDA | `(K + A) / max(D, 1)` |
| Kill Participation | `(K + A) / team_total_kills` |
| Damage Share | `damage / team_total_damage` |
| Gold Share | `gold / team_total_gold` |

## Project Structure

```
src/lol_replay_stats/
  parser.py   # Binary .rofl parsing → raw metadata dict
  stats.py    # Enrichment: DPM, KP%, etc.
  models.py   # Pydantic models (PlayerStats, TeamStats, GameStats)
  cli.py      # Typer CLI (parse / serve)
  api.py      # FastAPI (POST /replays, GET /health)
```
