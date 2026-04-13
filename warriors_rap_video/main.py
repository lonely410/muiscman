"""Warriors Rap Video Generator — Main Pipeline.

Usage:
    python main.py              # Process today's game (if any)
    python main.py --game-id XXXXX  # Process a specific game
    python main.py --demo       # Run with mock data (no API keys needed except Claude)
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime

from pipeline.media_collector import MediaAssets, collect_media
from pipeline.music_generator import generate_music
from pipeline.nba_data import (
    GameSummary,
    KeyPlay,
    PlayerStats,
    fetch_warriors_game_today,
    get_game_summary,
)
from pipeline.rap_generator import RapLyrics, generate_rap_lyrics
from pipeline.video_composer import compose_video


def _create_demo_summary() -> GameSummary:
    """Create a mock game summary for testing."""
    return GameSummary(
        game_id="0022400999",
        game_date=datetime.now().strftime("%Y-%m-%d"),
        warriors_score=121,
        opponent_score=108,
        opponent_name="Lakers",
        opponent_abbreviation="LAL",
        is_home=True,
        won=True,
        warriors_players=[
            PlayerStats(201939, "Stephen Curry", 35, 5, 10, 2, 0, 8, "38:00"),
            PlayerStats(1627783, "Andrew Wiggins", 22, 7, 3, 1, 2, 3, "36:00"),
            PlayerStats(1628398, "Jonathan Kuminga", 20, 8, 2, 1, 2, 2, "32:00"),
        ],
        key_plays=[
            KeyPlay(4, "1:30", "Curry 3PT 32ft pull-up transition", "119", "106", "3pt"),
            KeyPlay(4, "3:45", "Curry 3PT 28ft step-back", "112", "101", "3pt"),
            KeyPlay(3, "6:20", "Wiggins DUNK driving alley-oop", "88", "82", "dunk"),
            KeyPlay(3, "2:10", "Kuminga BLOCK at the rim", "95", "90", "block"),
            KeyPlay(2, "8:00", "Curry 3PT catch and shoot corner", "62", "55", "3pt"),
        ],
        mvp_player=PlayerStats(201939, "Stephen Curry", 35, 5, 10, 2, 0, 8, "38:00"),
    )


def run_pipeline(game_id: str | None = None, demo: bool = False) -> str | None:
    """Run the full pipeline. Returns path to generated video or None."""

    # Step 1: Get game data
    print("=" * 60)
    print("WARRIORS RAP VIDEO GENERATOR")
    print("=" * 60)

    if demo:
        print("\n[DEMO MODE] Using mock game data")
        summary = _create_demo_summary()
    elif game_id:
        print(f"\nFetching game data for: {game_id}")
        summary = get_game_summary(game_id)
    else:
        print("\nChecking for today's Warriors game...")
        game = fetch_warriors_game_today()
        if not game:
            print("No Warriors game today. Use --demo or --game-id to test.")
            return None
        game_id = game.get("gameId")
        print(f"Found game: {game_id}")
        summary = get_game_summary(game_id)

    print(f"\n{'='*40}")
    print(f"  {summary.score_line}")
    print(f"  Result: {summary.result_text}")
    if summary.mvp_player:
        mvp = summary.mvp_player
        print(f"  MVP: {mvp.name} — {mvp.points}pts {mvp.rebounds}reb {mvp.assists}ast")
    print(f"{'='*40}\n")

    # Step 2: Generate rap lyrics
    print("[Step 2/5] Generating rap lyrics...")
    lyrics = generate_rap_lyrics(summary)
    print(f"  Title: {lyrics.title}")
    print(f"  Tags: {lyrics.style_tags}")
    print(f"  Lyrics preview: {lyrics.lyrics[:100]}...")

    # Step 3: Generate music with Suno
    print("\n[Step 3/5] Generating music with Suno...")
    audio_path = generate_music(lyrics)
    print(f"  Audio: {audio_path}")

    # Step 4: Collect media assets
    print("\n[Step 4/5] Collecting media assets...")
    media = collect_media(summary)
    print(f"  Images: {len(media.images)}, Videos: {len(media.videos)}")

    # Step 5: Compose video
    print("\n[Step 5/5] Composing final video...")
    video_path = compose_video(audio_path, media, lyrics)

    print(f"\n{'='*60}")
    print(f"DONE! Video saved to: {video_path}")
    print(f"{'='*60}")

    return video_path


def main():
    parser = argparse.ArgumentParser(description="Warriors Rap Video Generator")
    parser.add_argument("--game-id", type=str, help="Specific NBA game ID to process")
    parser.add_argument("--demo", action="store_true", help="Run with mock data")
    args = parser.parse_args()

    result = run_pipeline(game_id=args.game_id, demo=args.demo)
    if result is None:
        sys.exit(1)


if __name__ == "__main__":
    main()
