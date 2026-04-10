"""Compute enriched stats from raw .rofl metadata."""

from __future__ import annotations

from typing import Any

from .models import GameStats, PlayerStats, TeamStats


def enrich(raw_metadata: dict[str, Any]) -> GameStats:
    """Take raw metadata from parser.parse_rofl() and return enriched GameStats."""
    game_length_ms = int(raw_metadata["gameLength"])
    game_length_seconds = game_length_ms / 1000.0
    minutes = game_length_seconds / 60.0

    players_raw = raw_metadata["statsJson"]
    game_version = raw_metadata.get("gameVersion", "unknown")

    # Build per-team totals first (needed for KP% and damage/gold share)
    team_kills: dict[int, int] = {}
    team_damage: dict[int, int] = {}
    team_gold: dict[int, int] = {}

    for p in players_raw:
        team = int(p["TEAM"])
        kills = int(p["CHAMPIONS_KILLED"])
        damage = int(p["TOTAL_DAMAGE_DEALT_TO_CHAMPIONS"])
        gold = int(p["GOLD_EARNED"])
        team_kills[team] = team_kills.get(team, 0) + kills
        team_damage[team] = team_damage.get(team, 0) + damage
        team_gold[team] = team_gold.get(team, 0) + gold

    # Determine winning team
    winning_team = 0
    for p in players_raw:
        if p.get("WIN", "") == "Win":
            winning_team = int(p["TEAM"])
            break

    # Build enriched player stats
    players: list[PlayerStats] = []
    for p in players_raw:
        team = int(p["TEAM"])
        kills = int(p["CHAMPIONS_KILLED"])
        deaths = int(p["NUM_DEATHS"])
        assists = int(p["ASSISTS"])
        gold = int(p["GOLD_EARNED"])
        minions = int(p["MINIONS_KILLED"])
        neutrals = int(p["NEUTRAL_MINIONS_KILLED"])
        damage = int(p["TOTAL_DAMAGE_DEALT_TO_CHAMPIONS"])
        phys = int(p["PHYSICAL_DAMAGE_DEALT_TO_CHAMPIONS"])
        magic = int(p["MAGIC_DAMAGE_DEALT_TO_CHAMPIONS"])
        true_dmg = int(p["TRUE_DAMAGE_DEALT_TO_CHAMPIONS"])
        damage_taken = int(p["TOTAL_DAMAGE_TAKEN"])

        cs = minions + neutrals
        t_kills = team_kills[team]
        t_damage = team_damage[team]
        t_gold = team_gold[team]

        players.append(
            PlayerStats(
                name=p["NAME"],
                champion=p["SKIN"],
                team=team,
                win=p.get("WIN", "") == "Win",
                kills=kills,
                deaths=deaths,
                assists=assists,
                gold_earned=gold,
                minions_killed=minions,
                neutral_minions_killed=neutrals,
                total_damage_to_champions=damage,
                physical_damage_to_champions=phys,
                magic_damage_to_champions=magic,
                true_damage_to_champions=true_dmg,
                total_damage_taken=damage_taken,
                damage_self_mitigated=int(p.get("DAMAGE_SELF_MITIGATED", 0)),
                vision_score=int(p.get("VISION_SCORE", 0)),
                wards_placed=int(p.get("WARD_PLACED", 0)),
                wards_killed=int(p.get("WARD_KILLED", 0)),
                control_wards_bought=int(
                    p.get("VISION_WARDS_BOUGHT_IN_GAME", 0)
                ),
                turret_kills=int(p.get("TURRET_KILLS", 0)),
                inhibitor_kills=int(p.get("BARRACKS_KILLED", 0)),
                dragon_kills=int(p.get("DRAGON_KILLS", 0)),
                baron_kills=int(p.get("BARON_KILLS", 0)),
                largest_killing_spree=int(p.get("LARGEST_KILLING_SPREE", 0)),
                largest_multi_kill=int(p.get("LARGEST_MULTI_KILL", 0)),
                items=[int(p.get(f"ITEM{i}", 0)) for i in range(7)],
                cs=cs,
                cs_per_min=_safe_per_min(cs, minutes),
                gold_per_min=_safe_per_min(gold, minutes),
                damage_per_min=_safe_per_min(damage, minutes),
                damage_taken_per_min=_safe_per_min(damage_taken, minutes),
                kda=round((kills + assists) / max(deaths, 1), 2),
                kill_participation=_safe_pct(kills + assists, t_kills),
                damage_share=_safe_pct(damage, t_damage),
                gold_share=_safe_pct(gold, t_gold),
                physical_damage_pct=_safe_pct(phys, damage),
                magic_damage_pct=_safe_pct(magic, damage),
                true_damage_pct=_safe_pct(true_dmg, damage),
            )
        )

    # Build team stats
    teams: list[TeamStats] = []
    for team_id in sorted(team_kills.keys()):
        team_players = [p for p in players if p.team == team_id]
        teams.append(
            TeamStats(
                team_id=team_id,
                win=team_id == winning_team,
                total_kills=team_kills[team_id],
                total_deaths=sum(p.deaths for p in team_players),
                total_assists=sum(p.assists for p in team_players),
                total_gold=team_gold[team_id],
                total_damage_to_champions=team_damage[team_id],
                dragon_kills=sum(p.dragon_kills for p in team_players),
                baron_kills=sum(p.baron_kills for p in team_players),
            )
        )

    return GameStats(
        game_duration_seconds=round(game_length_seconds, 2),
        game_duration_minutes=round(minutes, 2),
        game_version=game_version,
        winning_team=winning_team,
        teams=teams,
        players=players,
    )


def _safe_per_min(value: int | float, minutes: float) -> float:
    if minutes <= 0:
        return 0.0
    return round(value / minutes, 2)


def _safe_pct(part: int | float, total: int | float) -> float:
    if total <= 0:
        return 0.0
    return round(part / total, 4)
