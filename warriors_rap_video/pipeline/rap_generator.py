"""Step 2: Generate rap lyrics from game data using OpenAI GPT."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from openai import OpenAI

from config import OPENAI_API_KEY, OPENAI_MODEL
from pipeline.nba_data import GameSummary

TEMPLATE_PATH = Path(__file__).parent.parent / "templates" / "rap_prompt.txt"


@dataclass
class RapLyrics:
    title: str
    lyrics: str
    style_tags: str

    @property
    def lyrics_for_suno(self) -> str:
        """Return lyrics formatted for Suno (with section tags)."""
        return self.lyrics

    @property
    def lyrics_lines(self) -> list[str]:
        """Return lyrics as plain lines (no section tags)."""
        return [
            line.strip()
            for line in self.lyrics.split("\n")
            if line.strip() and not line.strip().startswith("[")
        ]


def _build_prompt(summary: GameSummary) -> str:
    """Build the LLM prompt from game summary and template."""
    template = TEMPLATE_PATH.read_text(encoding="utf-8")

    mvp = summary.mvp_player
    mvp_name = mvp.name if mvp else "N/A"
    mvp_stats = (
        f"{mvp.points}分 {mvp.rebounds}篮板 {mvp.assists}助攻"
        if mvp
        else "N/A"
    )

    top_scorers_text = "\n".join(
        f"- {p.name}: {p.points}分 {p.rebounds}篮板 {p.assists}助攻 {p.three_pointers_made}个三分"
        for p in summary.top_scorers
    )

    key_plays_text = "\n".join(
        f"- [{play.action_type}] 第{play.period}节 {play.clock}: {play.description}"
        for play in summary.key_plays[:8]
    )
    if not key_plays_text:
        key_plays_text = "- 暂无详细精彩时刻数据"

    return template.format(
        score_line=summary.score_line,
        result_text=summary.result_text,
        mvp_name=mvp_name,
        mvp_stats=mvp_stats,
        top_scorers=top_scorers_text,
        key_plays=key_plays_text,
    )


def _parse_response(text: str) -> RapLyrics:
    """Parse Claude's response into RapLyrics."""
    # Extract TITLE
    title_match = re.search(r"TITLE:\s*(.+)", text)
    title = title_match.group(1).strip() if title_match else "Warriors Anthem"

    # Extract TAGS
    tags_match = re.search(r"TAGS:\s*(.+)", text)
    tags = tags_match.group(1).strip() if tags_match else "trap rap, chinese hip-hop, basketball energy"

    # Extract LYRICS (everything after "LYRICS:" until end or next ```)
    lyrics_match = re.search(r"LYRICS:\s*\n([\s\S]+?)(?:```|$)", text)
    if lyrics_match:
        lyrics = lyrics_match.group(1).strip()
    else:
        # Fallback: find section tags
        lines = text.split("\n")
        lyrics_lines = []
        in_lyrics = False
        for line in lines:
            if line.strip().startswith("["):
                in_lyrics = True
            if in_lyrics:
                lyrics_lines.append(line)
        lyrics = "\n".join(lyrics_lines).strip() if lyrics_lines else text

    return RapLyrics(title=title, lyrics=lyrics, style_tags=tags)


def generate_rap_lyrics(summary: GameSummary) -> RapLyrics:
    """Generate rap lyrics for a Warriors game using OpenAI GPT."""
    client = OpenAI(api_key=OPENAI_API_KEY)
    prompt = _build_prompt(summary)

    response = client.chat.completions.create(
        model=OPENAI_MODEL,
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = response.choices[0].message.content
    return _parse_response(response_text)


if __name__ == "__main__":
    # Test with mock data
    from pipeline.nba_data import KeyPlay, PlayerStats

    mock_summary = GameSummary(
        game_id="0022400001",
        game_date="2025-04-13",
        warriors_score=118,
        opponent_score=105,
        opponent_name="Lakers",
        opponent_abbreviation="LAL",
        is_home=True,
        won=True,
        warriors_players=[
            PlayerStats(201939, "Stephen Curry", 32, 5, 8, 2, 0, 7, "36:00"),
            PlayerStats(1627783, "Andrew Wiggins", 22, 6, 3, 1, 1, 3, "34:00"),
            PlayerStats(1628398, "Jonathan Kuminga", 18, 7, 2, 1, 2, 1, "30:00"),
        ],
        key_plays=[
            KeyPlay(4, "2:30", "Curry 3PT 30ft pullup", "110", "102", "3pt"),
            KeyPlay(3, "5:15", "Wiggins DUNK driving", "88", "85", "dunk"),
        ],
        mvp_player=PlayerStats(201939, "Stephen Curry", 32, 5, 8, 2, 0, 7, "36:00"),
    )

    lyrics = generate_rap_lyrics(mock_summary)
    print(f"Title: {lyrics.title}")
    print(f"Tags: {lyrics.style_tags}")
    print(f"\nLyrics:\n{lyrics.lyrics}")
