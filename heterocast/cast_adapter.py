from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import pychromecast
from pychromecast.discovery import CAST_TYPE_GROUP
from pychromecast.controllers.media import STREAM_TYPE_BUFFERED, STREAM_TYPE_LIVE

log = logging.getLogger("heterocast.cast")


@dataclass
class CastTarget:
    name: str
    cast_type: str
    model: str
    host: str
    port: int


def discover(timeout: float = 6.0) -> list[CastTarget]:
    """List every Google Cast device and speaker group visible on the LAN."""
    infos, browser = pychromecast.discover_chromecasts(timeout=timeout)
    try:
        return sorted(
            (
                CastTarget(
                    name=i.friendly_name,
                    cast_type=i.cast_type or "",
                    model=i.model_name or "",
                    host=i.host,
                    port=i.port,
                )
                for i in infos
            ),
            key=lambda t: (t.cast_type != CAST_TYPE_GROUP, t.name.lower()),
        )
    finally:
        browser.stop_discovery()


def find(names: list[str], timeout: float = 8.0) -> list[pychromecast.Chromecast]:
    """Resolve friendly names (devices or speaker groups) to ready Chromecast objects."""
    wanted = {n.strip().lower() for n in names}
    # Speaker-group friendly names are resolved by discovery as well; pychromecast
    # marks them cast_type == "group".
    casts, browser = pychromecast.get_listed_chromecasts(
        friendly_names=names, discovery_timeout=timeout
    )
    found = [c for c in casts if c.cast_info.friendly_name.lower() in wanted]
    missing = wanted - {c.cast_info.friendly_name.lower() for c in found}
    if missing:
        browser.stop_discovery()
        raise LookupError(f"cast target(s) not found: {', '.join(sorted(missing))}")
    for c in found:
        c.wait(timeout=5)
    return found


def play(
    name: str,
    url: str,
    mime: str,
    title: str | None = None,
    live: bool = False,
    timeout: float = 8.0,
) -> CastTarget:
    """Cast `url` to one device or Google Home speaker group and wait for the
    receiver to accept the load."""
    casts = find([name], timeout=timeout)
    cast = casts[0]
    # Google Home speaker groups only accept audio while the group receiver runs;
    # play_media on the discovered group object fans out to every member, synced.
    stream_type = STREAM_TYPE_LIVE if live else STREAM_TYPE_BUFFERED
    cast.media_controller.play_media(
        url,
        mime,
        title=title,
        stream_type=stream_type,
        autoplay=True,
    )
    deadline = time.time() + 10
    while time.time() < deadline:
        status = cast.media_controller.status
        if status and status.player_state in ("PLAYING", "BUFFERING"):
            break
        time.sleep(0.3)
    target = CastTarget(
        name=cast.cast_info.friendly_name,
        cast_type=str(cast.cast_info.cast_type or ""),
        model=cast.cast_info.model_name or "",
        host=cast.cast_info.host,
        port=cast.cast_info.port,
    )
    return target
