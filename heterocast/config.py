from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if not raw:
        return default
    return int(raw)


def _env_list(name: str) -> list[str]:
    raw = os.environ.get(name, "")
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass
class Settings:
    """Runtime configuration. Everything can come from the environment so the
    hub runs the same way under systemd, Docker, or a shell."""

    library_dir: Path = field(default_factory=lambda: Path(os.environ.get("HETEROCAST_LIBRARY", "./music")))
    bind_host: str = field(default_factory=lambda: os.environ.get("HETEROCAST_BIND", "0.0.0.0"))
    port: int = field(default_factory=lambda: _env_int("HETEROCAST_PORT", 8099))
    # Host/IP that Cast receivers and Alexa should use to reach this hub.
    advertise_host: str = field(default_factory=lambda: os.environ.get("HETEROCAST_ADVERTISE_HOST", ""))
    # Public HTTPS origin (e.g. https://hub.example.com). Required for Alexa:
    # Amazon's cloud fetches stream URLs, so localhost/LAN URLs never work.
    public_base_url: str = field(default_factory=lambda: os.environ.get("HETEROCAST_PUBLIC_URL", "").rstrip("/"))
    # Alexa stream pacing: prepend this many ms of silence so a laggy leg
    # (Bluetooth, slow decoder) can be nudged into rough sync with Cast.
    skill_delay_ms: int = field(default_factory=lambda: _env_int("HETEROCAST_SKILL_DELAY_MS", 0))
    # Optional explicit queue for the Alexa skill; empty = whole library sorted.
    skill_queue: list[str] = field(default_factory=lambda: _env_list("HETEROCAST_SKILL_QUEUE"))
    ffmpeg: str = field(default_factory=lambda: os.environ.get("HETEROCAST_FFMPEG", "ffmpeg"))
    ytdlp: str = field(default_factory=lambda: os.environ.get("HETEROCAST_YTDLP", "yt-dlp"))

    @property
    def cast_origin(self) -> str:
        """Origin Cast receivers should fetch media from."""
        host = self.advertise_host or "127.0.0.1"
        return f"http://{host}:{self.port}"
