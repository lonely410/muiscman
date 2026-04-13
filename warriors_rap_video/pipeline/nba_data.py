"""Step 1: Fetch Golden State Warriors game data from NBA API."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Optional

import requests
from nba_api.live.nba.endpoints import boxscore, scoreboard

from config import (
    NBA_HEADSHOT_URL,
    NBA_PLAYBYPLAY_URL,
    NBA_REQUEST_HEADERS,
    WARRIORS_TEAM_ID,
)


@dataclass
class PlayerStats:
    player_id: int
    name: str
    points: int
    rebounds: int
    assists: int
    steals: int
    blocks: int
    three_pointers_made: int
    minutes: str


@dataclass
class KeyPlay:
    period: int
    clock: str
    description: str
    score_home: str
    score_away: str
    action_type: str  # e.g. "3pt", "dunk", "block", "steal"


@dataclass
class GameSummary:
    game_id: str
    game_date: str
    warriors_score: int
    opponent_score: int
    opponent_name: str
    opponent_abbreviation: str
    is_home: bool
    won: bool
    warriors_players: list[PlayerStats] = field(default_factory=list)
    opponent_players: list[PlayerStats] = field(default_factory=list)
    key_plays: list[KeyPlay] = field(default_factory=list)
    mvp_player: Optional[PlayerStats] = None

    @property
    def score_line(self) -> str:
        if self.is_home:
            return f"勇士 {self.warriors_score} - {self.opponent_score} {self.opponent_name}"
        return f"{self.opponent_name} {self.opponent_score} - {self.warriors_score} 勇士"

    @property
    def result_text(self) -> str:
        return "胜" if self.won else "负"

    @property
    def top_scorers(self) -> list[PlayerStats]:
        return sorted(self.warriors_players, key=lambda p: p.points, reverse=True)[:3]


def fetch_warriors_game_today() -> Optional[dict]:
    """Check if Warriors have a game today. Returns game dict or None."""
    sb = scoreboard.ScoreBoard()
    data = sb.get_dict()

    scoreboard_data = data.get("scoreboard", data)
    games = scoreboard_data.get("games", [])

    for game in games:
        home_id = game.get("homeTeam", {}).get("teamId")
        away_id = game.get("awayTeam", {}).get("teamId")
        if home_id == WARRIORS_TEAM_ID or away_id == WARRIORS_TEAM_ID:
            return game

    return None


def get_game_summary(game_id: str) -> GameSummary:
    """Fetch full box score and build a GameSummary."""
    bs = boxscore.BoxScore(game_id=game_id)
    data = bs.get_dict()
    game_data = data.get("game", data)

    home_team = game_data["homeTeam"]
    away_team = game_data["awayTeam"]

    is_home = home_team["teamId"] == WARRIORS_TEAM_ID
    warriors_team = home_team if is_home else away_team
    opponent_team = away_team if is_home else home_team

    warriors_score = int(warriors_team.get("score", 0))
    opponent_score = int(opponent_team.get("score", 0))

    def parse_players(team_data: dict) -> list[PlayerStats]:
        players = []
        for p in team_data.get("players", []):
            stats = p.get("statistics", {})
            players.append(PlayerStats(
                player_id=p.get("personId", 0),
                name=p.get("name", p.get("nameI", "Unknown")),
                points=int(stats.get("points", 0)),
                rebounds=int(stats.get("reboundsTotal", 0)),
                assists=int(stats.get("assists", 0)),
                steals=int(stats.get("steals", 0)),
                blocks=int(stats.get("blocks", 0)),
                three_pointers_made=int(stats.get("threePointersMade", 0)),
                minutes=stats.get("minutesCalculated", stats.get("minutes", "0")),
            ))
        return players

    warriors_players = parse_players(warriors_team)
    opponent_players = parse_players(opponent_team)

    # Determine MVP (highest game score approximation: pts + reb + ast)
    mvp = max(warriors_players, key=lambda p: p.points + p.rebounds + p.assists) if warriors_players else None

    # Fetch key plays
    key_plays = _fetch_key_plays(game_id, is_home)

    return GameSummary(
        game_id=game_id,
        game_date=game_data.get("gameTimeUTC", ""),
        warriors_score=warriors_score,
        opponent_score=opponent_score,
        opponent_name=opponent_team.get("teamName", "Unknown"),
        opponent_abbreviation=opponent_team.get("teamTricode", "UNK"),
        is_home=is_home,
        won=warriors_score > opponent_score,
        warriors_players=warriors_players,
        opponent_players=opponent_players,
        key_plays=key_plays,
        mvp_player=mvp,
    )


def _fetch_key_plays(game_id: str, warriors_is_home: bool) -> list[KeyPlay]:
    """Fetch play-by-play from NBA CDN and extract key moments."""
    url = NBA_PLAYBYPLAY_URL.format(game_id=game_id)
    try:
        resp = requests.get(url, headers=NBA_REQUEST_HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        return []

    actions = data.get("game", {}).get("actions", [])
    key_plays = []

    # Key action types to capture
    key_action_types = {
        "3pt": ["3pt", "three"],
        "dunk": ["dunk", "slam"],
        "block": ["block"],
        "steal": ["steal"],
    }

    for action in actions:
        desc = action.get("description", "").lower()
        team_id = action.get("teamId")

        # Only Warriors plays
        if team_id != WARRIORS_TEAM_ID:
            continue

        action_type = None
        for atype, keywords in key_action_types.items():
            if any(kw in desc for kw in keywords):
                action_type = atype
                break

        if action_type:
            key_plays.append(KeyPlay(
                period=action.get("period", 0),
                clock=action.get("clock", ""),
                description=action.get("description", ""),
                score_home=action.get("scoreHome", ""),
                score_away=action.get("scoreAway", ""),
                action_type=action_type,
            ))

    # Limit to most impactful plays (last quarter + highest scoring)
    return sorted(key_plays, key=lambda p: (p.period, p.clock), reverse=True)[:15]


def get_player_headshot_url(player_id: int) -> str:
    """Get NBA CDN headshot URL for a player."""
    return NBA_HEADSHOT_URL.format(player_id=player_id)


if __name__ == "__main__":
    # Quick test
    game = fetch_warriors_game_today()
    if game:
        game_id = game.get("gameId")
        print(f"Found Warriors game: {game_id}")
        summary = get_game_summary(game_id)
        print(f"Score: {summary.score_line}")
        print(f"Result: {summary.result_text}")
        if summary.mvp_player:
            mvp = summary.mvp_player
            print(f"MVP: {mvp.name} - {mvp.points}pts {mvp.rebounds}reb {mvp.assists}ast")
        print(f"Key plays: {len(summary.key_plays)}")
    else:
        print("No Warriors game today.")
