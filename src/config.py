"""Configuration loader for ClipLedger-HI (env + YAML + theme.json)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT_DIR / "config"
EPISODES_DIR = ROOT_DIR / "episodes"
VIDEO_ENGINE_DIR = ROOT_DIR / "video_engine"


def _env_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def default_cache_dir() -> Path:
    custom = os.getenv("CLIPLEDGER_CACHE_DIR", "").strip()
    if custom:
        return Path(custom).expanduser()
    return Path.home() / ".cache" / "clipledger" / "models"


def load_yaml_config(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return data if isinstance(data, dict) else {}


def load_theme_config() -> dict[str, Any]:
    """Load config/theme.json, falling back to config/theme.example.json."""
    theme_path = CONFIG_DIR / "theme.json"
    example_path = CONFIG_DIR / "theme.example.json"
    target = theme_path if theme_path.exists() else example_path
    with target.open("r", encoding="utf-8") as fh:
        return json.load(fh)


@dataclass(frozen=True)
class Settings:
    dry_run: bool = field(default_factory=lambda: _env_bool("DRY_RUN", False))
    groq_api_key: str = field(default_factory=lambda: os.getenv("GROQ_API_KEY", "").strip())
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    openrouter_api_key: str = field(default_factory=lambda: os.getenv("OPENROUTER_API_KEY", "").strip())
    cloudflare_account_id: str = field(default_factory=lambda: os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip())
    cloudflare_api_token: str = field(default_factory=lambda: os.getenv("CLOUDFLARE_API_TOKEN", "").strip())

    supabase_url: str = field(default_factory=lambda: os.getenv("SUPABASE_URL", "").strip())
    supabase_service_role_key: str = field(
        default_factory=lambda: os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    )

    wiki_user_agent: str = field(
        default_factory=lambda: os.getenv(
            "WIKI_USER_AGENT",
            "ClipLedger-HI/1.0 (https://github.com/clipledger-hi; contact@example.com)",
        ).strip()
    )
    firecrawl_api_key: str = field(default_factory=lambda: os.getenv("FIRECRAWL_API_KEY", "").strip())

    youtube_client_id: str = field(default_factory=lambda: os.getenv("YOUTUBE_CLIENT_ID", "").strip())
    youtube_client_secret: str = field(default_factory=lambda: os.getenv("YOUTUBE_CLIENT_SECRET", "").strip())
    youtube_refresh_token: str = field(default_factory=lambda: os.getenv("YOUTUBE_REFRESH_TOKEN", "").strip())

    telegram_bot_token: str = field(default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN", "").strip())
    telegram_chat_id: str = field(default_factory=lambda: os.getenv("TELEGRAM_CHAT_ID", "").strip())

    ig_user_id: str = field(default_factory=lambda: os.getenv("IG_USER_ID", "").strip())
    ig_access_token: str = field(default_factory=lambda: os.getenv("IG_ACCESS_TOKEN", "").strip())

    cache_dir: Path = field(default_factory=default_cache_dir)
    models_cfg: dict[str, Any] = field(default_factory=lambda: load_yaml_config(CONFIG_DIR / "models.yaml"))
    sources_cfg: dict[str, Any] = field(default_factory=lambda: load_yaml_config(CONFIG_DIR / "sources.yaml"))
    theme: dict[str, Any] = field(default_factory=load_theme_config)


def get_settings() -> Settings:
    return Settings()
