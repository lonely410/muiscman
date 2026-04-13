"""Step 3: Generate music using Suno API proxy."""

from __future__ import annotations

import os
import time
from pathlib import Path

import requests

from config import (
    OUTPUT_DIR,
    SUNO_API_BASE,
    SUNO_API_KEY,
    SUNO_MAX_WAIT,
    SUNO_MODEL,
    SUNO_POLL_INTERVAL,
)
from pipeline.rap_generator import RapLyrics


def _suno_headers() -> dict:
    return {
        "Authorization": f"Bearer {SUNO_API_KEY}",
        "Content-Type": "application/json",
    }


def _submit_generation(lyrics: RapLyrics) -> list[str]:
    """Submit lyrics to Suno API and return task IDs."""
    url = f"{SUNO_API_BASE}/api/custom_generate"
    payload = {
        "prompt": lyrics.lyrics_for_suno,
        "tags": lyrics.style_tags,
        "title": lyrics.title,
        "make_instrumental": False,
        "model": SUNO_MODEL,
        "wait_audio": False,
    }

    resp = requests.post(url, json=payload, headers=_suno_headers(), timeout=30)
    resp.raise_for_status()
    data = resp.json()

    # Response typically contains a list of generated clips
    if isinstance(data, list):
        return [item["id"] for item in data if "id" in item]
    elif isinstance(data, dict):
        if "id" in data:
            return [data["id"]]
        if "data" in data:
            items = data["data"] if isinstance(data["data"], list) else [data["data"]]
            return [item["id"] for item in items if "id" in item]

    raise ValueError(f"Unexpected Suno API response format: {data}")


def _poll_status(task_ids: list[str]) -> dict:
    """Poll Suno API until generation is complete. Returns best result."""
    ids_param = ",".join(task_ids)
    url = f"{SUNO_API_BASE}/api/get?ids={ids_param}"

    elapsed = 0
    while elapsed < SUNO_MAX_WAIT:
        time.sleep(SUNO_POLL_INTERVAL)
        elapsed += SUNO_POLL_INTERVAL

        resp = requests.get(url, headers=_suno_headers(), timeout=15)
        resp.raise_for_status()
        data = resp.json()

        results = data if isinstance(data, list) else data.get("data", [data])

        # Check if any result is complete
        for result in results:
            status = result.get("status", "")
            if status == "complete" and result.get("audio_url"):
                return result

        # Check for errors
        for result in results:
            if result.get("status") == "error":
                raise RuntimeError(f"Suno generation failed: {result.get('error_message', 'Unknown error')}")

        print(f"  Suno generating... ({elapsed}s elapsed)")

    raise TimeoutError(f"Suno generation timed out after {SUNO_MAX_WAIT}s")


def _download_audio(audio_url: str, title: str) -> str:
    """Download the generated audio file."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    safe_title = "".join(c if c.isalnum() or c in "-_ " else "" for c in title)[:50]
    filename = f"{safe_title}.mp3"
    filepath = os.path.join(OUTPUT_DIR, filename)

    resp = requests.get(audio_url, timeout=60)
    resp.raise_for_status()

    with open(filepath, "wb") as f:
        f.write(resp.content)

    return filepath


def generate_music(lyrics: RapLyrics) -> str:
    """Full flow: submit lyrics -> poll -> download. Returns local MP3 path."""
    print(f"Submitting to Suno: '{lyrics.title}'...")
    task_ids = _submit_generation(lyrics)
    print(f"  Task IDs: {task_ids}")

    print("Waiting for Suno to generate music...")
    result = _poll_status(task_ids)
    audio_url = result["audio_url"]
    print(f"  Audio URL: {audio_url}")

    print("Downloading audio...")
    filepath = _download_audio(audio_url, lyrics.title)
    print(f"  Saved to: {filepath}")

    return filepath


if __name__ == "__main__":
    # Test with mock lyrics (requires real API key)
    mock_lyrics = RapLyrics(
        title="Splash Zone 水花区",
        lyrics="""[Intro]
Bay Area 的夜晚闪着光
Chase Center 里人声沸腾响
Dub Nation 今晚要开场
勇士军团无人能阻挡

[Verse 1]
Curry 持球过半场三分线
拔起就投球如流星划过天
三十二分今晚他是王
七记三分让对手心发慌""",
        style_tags="trap rap, chinese hip-hop, basketball energy, hard beat",
    )

    if SUNO_API_KEY:
        path = generate_music(mock_lyrics)
        print(f"Generated: {path}")
    else:
        print("Set SUNO_API_KEY to test music generation.")
