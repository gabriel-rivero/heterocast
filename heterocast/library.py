from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import quote

# Google Cast (Chromecast Audio / Google Home / Home Mini) decodes these natively:
# FLAC, HE-AAC, LC-AAC, MP3, Opus, Vorbis, WAV. ALAC and AIFF are NOT on the list,
# so they are transcoded by the hub.
DIRECT_MIME: dict[str, str] = {
    ".mp3": "audio/mpeg",
    ".flac": "audio/flac",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",
    ".oga": "audio/ogg",
    ".wav": "audio/wav",
    ".webm": "audio/webm",
}

# Not decodable by Cast receivers -> served as transcoded MP3.
NEEDS_TRANSCODE: dict[str, str] = {
    ".alac": "audio/mpeg",
    ".aiff": "audio/mpeg",
    ".aif": "audio/mpeg",
    ".wma": "audio/mpeg",
    ".m4b": "audio/mpeg",
}

AUDIO_EXTS = set(DIRECT_MIME) | set(NEEDS_TRANSCODE)


@dataclass
class Track:
    path: str  # relative to library root
    title: str
    mime: str
    needs_transcode: bool

    def to_json(self) -> dict:
        return asdict(self)


class Library:
    def __init__(self, root: Path):
        self.root = Path(root).expanduser().resolve()

    def exists(self) -> bool:
        return self.root.is_dir()

    def scan(self) -> list[Track]:
        if not self.exists():
            return []
        tracks: list[Track] = []
        for p in sorted(self.root.rglob("*")):
            if not p.is_file():
                continue
            ext = p.suffix.lower()
            if ext not in AUDIO_EXTS:
                continue
            rel = p.relative_to(self.root).as_posix()
            mime = DIRECT_MIME.get(ext) or NEEDS_TRANSCODE[ext]
            tracks.append(
                Track(
                    path=rel,
                    title=p.stem.replace("_", " "),
                    mime=mime,
                    needs_transcode=ext in NEEDS_TRANSCODE,
                )
            )
        return tracks

    def resolve(self, rel: str) -> Path | None:
        """Resolve a request path inside the library root, refusing traversal."""
        if not rel:
            return None
        candidate = (self.root / rel).resolve()
        try:
            candidate.relative_to(self.root)
        except ValueError:
            return None
        if not candidate.is_file():
            return None
        if candidate.suffix.lower() not in AUDIO_EXTS:
            return None
        return candidate

    def track_for(self, rel: str) -> Track | None:
        for t in self.scan():
            if t.path == rel:
                return t
        return None


def quoted_path(rel: str) -> str:
    return quote(rel, safe="/")
