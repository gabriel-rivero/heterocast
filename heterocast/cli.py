from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import asdict
from pathlib import Path
from urllib.parse import quote

from . import __version__
from .config import Settings
from .library import Library, quoted_path


def _print_error(msg: str) -> int:
    print(f"error: {msg}", file=sys.stderr)
    return 1


def cmd_serve(args: argparse.Namespace) -> int:
    from aiohttp import web
    from .server import create_app

    settings = Settings()
    if args.library:
        settings.library_dir = Path(args.library).expanduser()
    if args.port:
        settings.port = args.port
    library = Library(settings.library_dir)
    if not library.exists():
        print(f"warning: library dir {settings.library_dir} missing; creating it")
        library.root.mkdir(parents=True, exist_ok=True)
    print(
        f"heterocast hub on http://{settings.bind_host}:{settings.port} "
        f"library={library.root} tracks={len(library.scan())} cast_origin={settings.cast_origin}"
    )
    web.run_app(create_app(settings), host=settings.bind_host, port=settings.port)


def cmd_devices(args: argparse.Namespace) -> int:
    from . import cast_adapter

    targets = cast_adapter.discover(timeout=args.timeout)
    if args.json:
        print(json.dumps([asdict(t) for t in targets], indent=2))
        return 0
    if not targets:
        print("no Google Cast devices found on this LAN")
        return 0
    for t in targets:
        kind = "group" if "group" in t.cast_type else "device"
        print(f"{kind:6} {t.name!r}  model={t.model}  {t.host}:{t.port}  type={t.cast_type}")
    return 0


def _load_track(rel: str) -> tuple[Path, str | None]:
    settings = Settings()
    library = Library(settings.library_dir)
    track = library.track_for(rel)
    if track is None:
        raise LookupError(f"track {rel!r} not found under {library.root}")
    endpoint = "/stream/" if track.needs_transcode else "/media/"
    url = f"{settings.cast_origin}{endpoint}{quoted_path(track.path)}"
    return Path(url), track.title


def cmd_play(args: argparse.Namespace) -> int:
    from . import cast_adapter
    from . import library as lib

    settings = Settings()
    if args.advertise_host:
        settings.advertise_host = args.advertise_host
    library = Library(settings.library_dir)

    if args.source.startswith(("http://", "https://")):
        url = args.source
        title = args.source.rsplit("/", 1)[-1] or "stream"
        mime = args.mime or "audio/mpeg"
        live = args.live or bool(args.mime)
    else:
        track = library.track_for(args.source)
        if track is None:
            # allow a bare filename with extension
            matches = [t for t in library.scan() if t.path.endswith(args.source)]
            if len(matches) != 1:
                return _print_error(f"track {args.source!r} not found (or ambiguous)")
            track = matches[0]
        endpoint = "/stream/" if track.needs_transcode else "/media/"
        url = f"{settings.cast_origin}{endpoint}{quoted_path(track.path)}"
        title = track.title
        mime = "audio/mpeg" if track.needs_transcode else track.mime
        live = False

    target = cast_adapter.play(args.target, url, mime, title=title, live=live, timeout=args.timeout)
    print(f"casting to {target.name} ({target.cast_type}, {target.host}): {url} [{mime}]")
    return 0


def cmd_yt(args: argparse.Namespace) -> int:
    """Resolve a YouTube Music URL/search with yt-dlp on the hub and cast the
    hub's transcoded live stream to a Cast device or speaker group."""
    from . import cast_adapter

    settings = Settings()
    if args.advertise_host:
        settings.advertise_host = args.advertise_host
    source = args.query
    stream_url = f"{settings.cast_origin}/yt?q={quote(source, safe='')}"
    if args.delay_ms:
        stream_url += f"&delay_ms={args.delay_ms}"
    target = cast_adapter.play(
        args.target, stream_url, "audio/mpeg", title="YouTube Music", live=True, timeout=args.timeout
    )
    print(f"casting YouTube Music via hub to {target.name}: {stream_url}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="heterocast", description="One hub for a mixed Cast / Alexa household.")
    p.add_argument("--version", action="version", version=f"heterocast {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("serve", help="run the HTTP media hub + Alexa skill endpoint")
    s.add_argument("--library", help="music directory (default $HETEROCAST_LIBRARY or ./music)")
    s.add_argument("--port", type=int, help="port (default 8099)")
    s.set_defaults(func=cmd_serve)

    d = sub.add_parser("devices", help="discover Cast devices and speaker groups")
    d.add_argument("--timeout", type=float, default=6.0)
    d.add_argument("--json", action="store_true")
    d.set_defaults(func=cmd_devices)

    pl = sub.add_parser("play", help="cast a library track (or direct URL) to a device/group")
    pl.add_argument("target", help="Cast friendly name (device or Google Home speaker group)")
    pl.add_argument("source", help="library-relative path, unique suffix, or http(s) URL")
    pl.add_argument("--live", action="store_true", help="treat URL as live stream (STREAM_TYPE_LIVE)")
    pl.add_argument("--mime", help="override content type (implies --live for URLs)")
    pl.add_argument("--advertise-host", help="host/IP reachable by Cast receivers (default $HETEROCAST_ADVERTISE_HOST)")
    pl.add_argument("--timeout", type=float, default=8.0)
    pl.set_defaults(func=cmd_play)

    yt = sub.add_parser("yt", help="resolve YouTube Music via yt-dlp and cast hub's live transcode")
    yt.add_argument("target")
    yt.add_argument("query", help="YouTube Music URL or search text")
    yt.add_argument("--delay-ms", type=int, default=0)
    yt.add_argument("--advertise-host")
    yt.add_argument("--timeout", type=float, default=8.0)
    yt.set_defaults(func=cmd_yt)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except LookupError as exc:
        return _print_error(str(exc))
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
