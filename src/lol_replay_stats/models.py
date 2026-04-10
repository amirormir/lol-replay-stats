"""Pydantic models for game stats."""

from pydantic import BaseModel


class PlayerStats(BaseModel):
    """Enriched stats for a single player."""

    # Identity
    name: str
    champion: str
    team: int  # 100 (blue) or 200 (red)
    win: bool

    # Raw scoreboard
    kills: int
    deaths: int
    assists: int
    gold_earned: int
    minions_killed: int
    neutral_minions_killed: int
    total_damage_to_champions: int
    physical_damage_to_champions: int
    magic_damage_to_champions: int
    true_damage_to_champions: int
    total_damage_taken: int
    damage_self_mitigated: int
    vision_score: int
    wards_placed: int
    wards_killed: int
    control_wards_bought: int
    turret_kills: int
    inhibitor_kills: int
    dragon_kills: int
    baron_kills: int
    largest_killing_spree: int
    largest_multi_kill: int
    items: list[int]

    # Derived stats
    cs: int
    cs_per_min: float
    gold_per_min: float
    damage_per_min: float
    damage_taken_per_min: float
    kda: float
    kill_participation: float
    damage_share: float
    gold_share: float
    physical_damage_pct: float
    magic_damage_pct: float
    true_damage_pct: float


class TeamStats(BaseModel):
    """Aggregate stats for a team."""

    team_id: int  # 100 or 200
    win: bool
    total_kills: int
    total_deaths: int
    total_assists: int
    total_gold: int
    total_damage_to_champions: int
    dragon_kills: int
    baron_kills: int


class GameStats(BaseModel):
    """Full enriched game result."""

    game_duration_seconds: float
    game_duration_minutes: float
    game_version: str
    game_mode: str | None = None
    winning_team: int
    teams: list[TeamStats]
    players: list[PlayerStats]
