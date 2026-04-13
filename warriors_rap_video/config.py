"""Configuration for Warriors Rap Video Generator."""

import os

# --- NBA ---
WARRIORS_TEAM_ID = 1610612744
WARRIORS_ABBREVIATION = "GSW"
NBA_CDN_BASE = "https://cdn.nba.com"
NBA_HEADSHOT_URL = f"{NBA_CDN_BASE}/headshots/nba/latest/1040x760/{{player_id}}.png"
NBA_PLAYBYPLAY_URL = f"{NBA_CDN_BASE}/static/json/liveData/playbyplay/playbyplay_{{game_id}}.json"
NBA_REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Referer": "https://www.nba.com/",
}

# --- Anthropic (Claude) ---
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = "claude-sonnet-4-20250514"

# --- Suno API Proxy ---
SUNO_API_BASE = os.environ.get("SUNO_API_BASE", "https://api.sunoapi.org")
SUNO_API_KEY = os.environ.get("SUNO_API_KEY", "")
SUNO_MODEL = "suno-v4.5-beta"
SUNO_POLL_INTERVAL = 10  # seconds
SUNO_MAX_WAIT = 300  # seconds

# --- Highlightly (video highlights) ---
HIGHLIGHTLY_API_KEY = os.environ.get("HIGHLIGHTLY_API_KEY", "")
HIGHLIGHTLY_BASE = "https://api.highlightly.net/nba"

# --- Video Output ---
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
VIDEO_FPS = 30
VIDEO_CODEC = "libx264"

# --- Paths ---
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")
ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")
FONT_PATH = os.path.join(ASSETS_DIR, "fonts", "NotoSansSC-Bold.ttf")
