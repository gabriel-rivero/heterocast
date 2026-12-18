from __future__ import annotations

import asyncio
import shutil
from typing import AsyncIterator

from aiohttp import web

from .alexa_skill import AlexaSkill
from .config import Settings
from .library import Library, quoted_path

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "*",
    "Access-Control-Allow-Methods": "GET, HEAD, POST, OPTIONS",
}

SETTINGS_KEY: web.AppKey[Settings] = web.AppKey("settings", Settings)
LIBRARY_KEY: web.AppKey[Library] = web.AppKey("library", Library)


def _mp3_ffmpeg_cmd(settings: Settings, source: str, delay_ms: int) -> list[str]:
    """ffmpeg command that decodes `source` (path or URL) into a 128k MP3 pipe,
    optionally prefixed with `delay_ms` of silence for cross-room sync nudging."""
    base_out = ["-vn", "-ac", "2", "-ar", "44100", "-b:a", "128k", "-f", "mp3", "pipe:1"]
    if delay_ms > 0:
        seconds = delay_ms / 1000.0
        return [
            settings.ffmpeg, "-v", "error", "-nostdin",
            "-f", "lavfi", "-t", f"{seconds:.3f}", "-i", "anullsrc=r=44100:cl=stereo",
            "-i", source,
            "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1",
            *base_out,
        ]
    return [settings.ffmpeg, "-v", "error", "-nostdin", "-i", source, *base_out]


async def _pipe_ffmpeg(request: web.Request, cmd: list[str]) -> web.StreamResponse:
    if not shutil.which(cmd[0]):
        raise web.HTTPInternalServerError(text=f"{cmd[0]} not found on hub")
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    response = web.StreamResponse(
        status=200,
        headers={
            "Content-Type": "audio/mpeg",
            "Cache-Control": "no-store",
            **CORS_HEADERS,
        },
    )
    await response.prepare(request)
    assert proc.stdout is not None
    try:
        while True:
            chunk = await proc.stdout.read(32 * 1024)
            if not chunk:
                break
            await response.write(chunk)
    except (ConnectionResetError, asyncio.CancelledError):
        proc.kill()
        raise
    finally:
        if proc.returncode is None:
            proc.kill()
        await proc.wait()
    await response.write_eof()
    return response


def create_app(settings: Settings) -> web.Application:
    library = Library(settings.library_dir)
    skill = AlexaSkill(settings)

    app = web.Application()
    app[SETTINGS_KEY] = settings
    app[LIBRARY_KEY] = library

    async def health(_: web.Request) -> web.Response:
        return web.json_response({"ok": True, "tracks": len(library.scan())})

    async def api_library(_: web.Request) -> web.Response:
        base = settings.cast_origin
        tracks = []
        for t in library.scan():
            endpoint = "/stream/" if t.needs_transcode else "/media/"
            tracks.append({
                **t.to_json(),
                "url": f"{base}{endpoint}{quoted_path(t.path)}",
            })
        return web.json_response({"root": str(library.root), "tracks": tracks})

    async def media(request: web.Request) -> web.StreamResponse:
        rel = request.match_info["path"]
        path = library.resolve(rel)
        if path is None:
            raise web.HTTPNotFound()
        track = library.track_for(rel)
        if track and track.needs_transcode:
            return await _pipe_ffmpeg(request, _mp3_ffmpeg_cmd(settings, str(path), 0))
        return web.FileResponse(path, headers={**CORS_HEADERS, "Content-Type": track.mime if track else "application/octet-stream"})

    async def stream(request: web.Request) -> web.StreamResponse:
        rel = request.match_info["path"]
        path = library.resolve(rel)
        if path is None:
            raise web.HTTPNotFound()
        try:
            delay_ms = max(0, int(request.query.get("delay_ms", "0")))
        except ValueError:
            delay_ms = 0
        return await _pipe_ffmpeg(request, _mp3_ffmpeg_cmd(settings, str(path), delay_ms))

    async def yt_stream(request: web.Request) -> web.StreamResponse:
        query = request.query.get("q") or request.query.get("url")
        if not query:
            raise web.HTTPBadRequest(text="pass ?q=<YouTube/YouTube Music URL or search>")
        ytdlp = shutil.which(settings.ytdlp)
        if not ytdlp:
            raise web.HTTPInternalServerError(text="yt-dlp not installed (uv pip install 'heterocast[yt]')")
        source = query if query.startswith(("http", "ytsearch")) else f"ytsearch1:{query}"
        proc = await asyncio.create_subprocess_exec(
            ytdlp, "-f", "bestaudio/best", "-g", "--no-playlist", source,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        out, err = await proc.communicate()
        if proc.returncode != 0 or not out.strip():
            detail = (err.decode() or out.decode())[-300:].strip()
            raise web.HTTPBadGateway(text=f"yt-dlp failed: {detail}")
        media_url = out.decode().strip().splitlines()[0]
        try:
            delay_ms = max(0, int(request.query.get("delay_ms", "0")))
        except ValueError:
            delay_ms = 0
        return await _pipe_ffmpeg(request, _mp3_ffmpeg_cmd(settings, media_url, delay_ms))

    async def alexa(request: web.Request) -> web.Response:
        try:
            payload = await request.json()
        except Exception:
            raise web.HTTPBadRequest(text="invalid JSON")
        reply = skill.handle(library, payload)
        return web.json_response(reply)

    app.router.add_get("/health", health)
    app.router.add_get("/api/library", api_library)
    app.router.add_get("/media/{path:.*}", media)
    app.router.add_get("/stream/{path:.*}", stream)
    app.router.add_get("/yt", yt_stream)
    app.router.add_post("/alexa", alexa)
    async def options(_: web.Request) -> web.Response:
        return web.Response(headers=CORS_HEADERS)

    app.router.add_route("OPTIONS", "/{tail:.*}", options)
    return app
