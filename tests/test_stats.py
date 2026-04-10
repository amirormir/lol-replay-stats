"""Unit tests for stats enrichment — uses mocked metadata, no .rofl needed."""

from lol_replay_stats.stats import enrich


def _make_player(
    name: str,
    team: int,
    kills: int,
    deaths: int,
    assists: int,
    gold: int = 10000,
    minions: int = 150,
    neutrals: int = 30,
    damage: int = 20000,
    phys: int = 10000,
    magic: int = 8000,
    true_dmg: int = 2000,
    damage_taken: int = 15000,
    win: str = "Fail",
) -> dict:
    return {
        "NAME": name,
        "SKIN": f"Champion{name}",
        "TEAM": str(team),
        "WIN": win,
        "CHAMPIONS_KILLED": str(kills),
        "NUM_DEATHS": str(deaths),
        "ASSISTS": str(assists),
        "GOLD_EARNED": str(gold),
        "MINIONS_KILLED": str(minions),
        "NEUTRAL_MINIONS_KILLED": str(neutrals),
        "TOTAL_DAMAGE_DEALT_TO_CHAMPIONS": str(damage),
        "PHYSICAL_DAMAGE_DEALT_TO_CHAMPIONS": str(phys),
        "MAGIC_DAMAGE_DEALT_TO_CHAMPIONS": str(magic),
        "TRUE_DAMAGE_DEALT_TO_CHAMPIONS": str(true_dmg),
        "TOTAL_DAMAGE_TAKEN": str(damage_taken),
        "DAMAGE_SELF_MITIGATED": "5000",
        "VISION_SCORE": "25",
        "WARD_PLACED": "10",
        "WARD_KILLED": "3",
        "VISION_WARDS_BOUGHT_IN_GAME": "2",
        "TURRET_KILLS": "1",
        "BARRACKS_KILLED": "0",
        "DRAGON_KILLS": "1",
        "BARON_KILLS": "0",
        "LARGEST_KILLING_SPREE": str(kills),
        "LARGEST_MULTI_KILL": "2",
        "ITEM0": "3006",
        "ITEM1": "3031",
        "ITEM2": "3036",
        "ITEM3": "3072",
        "ITEM4": "3046",
        "ITEM5": "3363",
        "ITEM6": "0",
    }


def _make_metadata(players: list[dict], game_length_ms: int = 1800000) -> dict:
    """Build a fake metadata dict as parse_rofl would return."""
    return {
        "gameLength": game_length_ms,
        "gameVersion": "14.12.1",
        "statsJson": players,
    }


def _default_10_players() -> list[dict]:
    """5v5 with simple numbers for easy mental math."""
    blue = [
        _make_player("Alice", 100, kills=10, deaths=2, assists=8, gold=12000, damage=25000, phys=15000, magic=8000, true_dmg=2000, win="Win"),
        _make_player("Bob", 100, kills=5, deaths=3, assists=12, gold=9000, damage=15000, phys=5000, magic=8000, true_dmg=2000, win="Win"),
        _make_player("Carol", 100, kills=3, deaths=4, assists=10, gold=8000, damage=20000, phys=2000, magic=16000, true_dmg=2000, win="Win"),
        _make_player("Dave", 100, kills=1, deaths=5, assists=15, gold=7000, damage=10000, phys=3000, magic=5000, true_dmg=2000, win="Win"),
        _make_player("Eve", 100, kills=6, deaths=1, assists=5, gold=11000, damage=30000, phys=20000, magic=8000, true_dmg=2000, win="Win"),
    ]
    red = [
        _make_player("Frank", 200, kills=5, deaths=5, assists=5, gold=10000, damage=18000),
        _make_player("Grace", 200, kills=3, deaths=5, assists=7, gold=8000, damage=16000),
        _make_player("Heidi", 200, kills=4, deaths=5, assists=4, gold=9000, damage=22000),
        _make_player("Ivan", 200, kills=2, deaths=5, assists=8, gold=7000, damage=12000),
        _make_player("Judy", 200, kills=1, deaths=5, assists=6, gold=6000, damage=14000),
    ]
    return blue + red


class TestDPM:
    def test_damage_per_min(self):
        """30 min game, 25000 damage => 833.33 DPM."""
        players = _default_10_players()
        meta = _make_metadata(players, game_length_ms=1800000)  # 30 min
        result = enrich(meta)
        alice = result.players[0]
        assert alice.damage_per_min == round(25000 / 30, 2)

    def test_zero_duration(self):
        """0ms game should not crash (division by zero guard)."""
        players = _default_10_players()
        meta = _make_metadata(players, game_length_ms=0)
        result = enrich(meta)
        assert result.players[0].damage_per_min == 0.0


class TestKillParticipation:
    def test_kp_simple(self):
        """Alice: 10K+8A=18 out of team 25 kills => 72%."""
        players = _default_10_players()
        meta = _make_metadata(players)
        result = enrich(meta)
        alice = result.players[0]
        # Team 100 total kills = 10+5+3+1+6 = 25
        expected_kp = round((10 + 8) / 25, 4)
        assert alice.kill_participation == expected_kp

    def test_kp_sums_reasonable(self):
        """Every player's KP should be between 0 and 1."""
        players = _default_10_players()
        meta = _make_metadata(players)
        result = enrich(meta)
        for p in result.players:
            assert 0.0 <= p.kill_participation <= 1.0


class TestDamageShare:
    def test_damage_share_sums_to_one(self):
        """Damage shares within each team should sum to ~1.0."""
        players = _default_10_players()
        meta = _make_metadata(players)
        result = enrich(meta)

        blue_share = sum(p.damage_share for p in result.players if p.team == 100)
        red_share = sum(p.damage_share for p in result.players if p.team == 200)

        assert abs(blue_share - 1.0) < 0.01
        assert abs(red_share - 1.0) < 0.01


class TestKDA:
    def test_kda_normal(self):
        """Alice: (10+8)/2 = 9.0 KDA."""
        players = _default_10_players()
        meta = _make_metadata(players)
        result = enrich(meta)
        alice = result.players[0]
        assert alice.kda == 9.0

    def test_kda_zero_deaths(self):
        """Zero deaths should use max(deaths, 1) = 1."""
        p = _make_player("Perf", 100, kills=10, deaths=0, assists=5, win="Win")
        meta = _make_metadata([p, *[_make_player(f"P{i}", 200, 1, 1, 1) for i in range(9)]])
        result = enrich(meta)
        assert result.players[0].kda == 15.0


class TestCSPerMin:
    def test_cs_calculation(self):
        """CS = minions + neutrals, CS/min = CS / minutes."""
        players = _default_10_players()
        meta = _make_metadata(players, game_length_ms=1800000)
        result = enrich(meta)
        alice = result.players[0]
        assert alice.cs == 150 + 30  # default values
        assert alice.cs_per_min == round(180 / 30, 2)


class TestGameStats:
    def test_winning_team(self):
        players = _default_10_players()
        meta = _make_metadata(players)
        result = enrich(meta)
        assert result.winning_team == 100

    def test_team_totals(self):
        players = _default_10_players()
        meta = _make_metadata(players)
        result = enrich(meta)
        blue_team = [t for t in result.teams if t.team_id == 100][0]
        assert blue_team.total_kills == 25  # 10+5+3+1+6
        assert blue_team.win is True

    def test_game_duration(self):
        meta = _make_metadata(_default_10_players(), game_length_ms=1800000)
        result = enrich(meta)
        assert result.game_duration_seconds == 1800.0
        assert result.game_duration_minutes == 30.0
