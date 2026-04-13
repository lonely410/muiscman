"""Step 4: Collect game images and video clips."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import requests
from PIL import Image

from config import (
    HIGHLIGHTLY_API_KEY,
    HIGHLIGHTLY_BASE,
    NBA_CDN_BASE,
    NBA_HEADSHOT_URL,
    NBA_REQUEST_HEADERS,
    OUTPUT_DIR,
    VIDEO_HEIGHT,
    VIDEO_WIDTH,
)
from pipeline.nba_data import GameSummary


@dataclass
class MediaAssets:
    images: list[str] = field(default_factory=list)  # local file paths
    videos: list[str] = field(default_factory=list)  # local file paths
    team_logo: str = ""


def _ensure_media_dir(game_id: str) -> str:
    media_dir = os.path.join(OUTPUT_DIR, f"media_{game_id}")
    os.makedirs(media_dir, exist_ok=True)
    return media_dir


def _download_file(url: str, filepath: str, headers: dict | None = None) -> bool:
    """Download a file, return True on success."""
    try:
        resp = requests.get(url, headers=headers or NBA_REQUEST_HEADERS, timeout=30)
        resp.raise_for_status()
        with open(filepath, "wb") as f:
            f.write(resp.content)
        return True
    except Exception as e:
        print(f"  Failed to download {url}: {e}")
        return False


def _crop_to_vertical(image_path: str) -> str:
    """Crop/resize image to 9:16 vertical aspect ratio (1080x1920)."""
    img = Image.open(image_path)
    target_ratio = VIDEO_WIDTH / VIDEO_HEIGHT  # 0.5625

    w, h = img.size
    current_ratio = w / h

    if current_ratio > target_ratio:
        # Image is wider — crop sides
        new_w = int(h * target_ratio)
        left = (w - new_w) // 2
        img = img.crop((left, 0, left + new_w, h))
    else:
        # Image is taller — crop top/bottom
        new_h = int(w / target_ratio)
        top = (h - new_h) // 2
        img = img.crop((0, top, w, top + new_h))

    img = img.resize((VIDEO_WIDTH, VIDEO_HEIGHT), Image.LANCZOS)
    img.save(image_path)
    return image_path


def _create_player_card(player_img_path: str, output_path: str) -> str:
    """Create a vertical player card with the headshot centered on a dark background."""
    bg = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), (15, 23, 42))  # Dark navy
    player_img = Image.open(player_img_path).convert("RGBA")

    # Scale player image to fit width with some padding
    scale = (VIDEO_WIDTH - 100) / player_img.width
    new_size = (int(player_img.width * scale), int(player_img.height * scale))
    player_img = player_img.resize(new_size, Image.LANCZOS)

    # Center horizontally, place in upper portion
    x = (VIDEO_WIDTH - new_size[0]) // 2
    y = VIDEO_HEIGHT // 4 - new_size[1] // 4
    bg.paste(player_img, (x, y), player_img)

    bg.save(output_path)
    return output_path


def collect_player_headshots(summary: GameSummary, media_dir: str) -> list[str]:
    """Download headshots for top Warriors players."""
    images = []
    for player in summary.top_scorers:
        url = NBA_HEADSHOT_URL.format(player_id=player.player_id)
        raw_path = os.path.join(media_dir, f"headshot_{player.player_id}_raw.png")
        card_path = os.path.join(media_dir, f"player_card_{player.player_id}.png")

        if _download_file(url, raw_path):
            _create_player_card(raw_path, card_path)
            images.append(card_path)
            print(f"  Downloaded headshot: {player.name}")

    return images


def collect_team_logos(summary: GameSummary, media_dir: str) -> list[str]:
    """Download team logos and create a matchup image."""
    images = []

    # Warriors logo
    warriors_logo_url = f"{NBA_CDN_BASE}/logos/nba/1610612744/global/L/logo.svg"
    # Opponent logo
    opponent_id_map = _get_team_id_by_abbreviation(summary.opponent_abbreviation)

    # Create a simple matchup background image
    matchup_path = os.path.join(media_dir, "matchup.png")
    bg = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), (0, 51, 102))  # Warriors blue
    bg.save(matchup_path)
    images.append(matchup_path)

    return images


def collect_highlight_videos(summary: GameSummary, media_dir: str) -> list[str]:
    """Fetch highlight video clips from Highlightly API."""
    if not HIGHLIGHTLY_API_KEY:
        print("  No Highlightly API key — skipping video highlights")
        return []

    videos = []
    headers = {
        "Authorization": f"Bearer {HIGHLIGHTLY_API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        # Search for game highlights
        url = f"{HIGHLIGHTLY_BASE}/highlights"
        params = {"team": "Golden State Warriors", "limit": 5}
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        highlights = data if isinstance(data, list) else data.get("data", [])
        for i, highlight in enumerate(highlights[:5]):
            video_url = highlight.get("video_url") or highlight.get("url")
            if video_url:
                video_path = os.path.join(media_dir, f"highlight_{i}.mp4")
                if _download_file(video_url, video_path, headers):
                    videos.append(video_path)
                    print(f"  Downloaded highlight clip {i}")

    except Exception as e:
        print(f"  Failed to fetch highlights: {e}")

    return videos


def _get_team_id_by_abbreviation(abbr: str) -> int:
    """Map team abbreviation to NBA team ID."""
    team_ids = {
        "ATL": 1610612737, "BOS": 1610612738, "BKN": 1610612751, "CHA": 1610612766,
        "CHI": 1610612741, "CLE": 1610612739, "DAL": 1610612742, "DEN": 1610612743,
        "DET": 1610612765, "GSW": 1610612744, "HOU": 1610612745, "IND": 1610612754,
        "LAC": 1610612746, "LAL": 1610612747, "MEM": 1610612763, "MIA": 1610612748,
        "MIL": 1610612749, "MIN": 1610612750, "NOP": 1610612740, "NYK": 1610612752,
        "OKC": 1610612760, "ORL": 1610612753, "PHI": 1610612755, "PHX": 1610612756,
        "POR": 1610612757, "SAC": 1610612758, "SAS": 1610612759, "TOR": 1610612761,
        "UTA": 1610612762, "WAS": 1610612764,
    }
    return team_ids.get(abbr, 0)


def collect_media(summary: GameSummary) -> MediaAssets:
    """Collect all media assets for the game."""
    media_dir = _ensure_media_dir(summary.game_id)
    print(f"Collecting media assets to: {media_dir}")

    # Collect images
    images = []
    images.extend(collect_team_logos(summary, media_dir))
    images.extend(collect_player_headshots(summary, media_dir))

    # Collect video highlights
    videos = collect_highlight_videos(summary, media_dir)

    assets = MediaAssets(images=images, videos=videos)
    print(f"  Total images: {len(assets.images)}, videos: {len(assets.videos)}")
    return assets
