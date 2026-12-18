from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer

from heterocast.config import Settings
from heterocast.server import create_app


def _make_tone(tmp_path: Path) -> Path:
    out = tmp_path / "tone.mp3"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", str(out)],
        check=True,
    )
    return out


@pytest.mark.asyncio
async def test_health_library_media_and_range(tmp_path):
    _make_tone(tmp_path)
    (tmp_path / "notes.txt").write_text("not audio")
    settings = Settings()
    settings.library_dir = tmp_path
    settings.advertise_host = "192.0.2.10"
    settings.port = 8099

    app = create_app(settings)
    async with TestClient(TestServer(app)) as client:
        r = await client.get("/health")
        assert r.status == 200
        assert (await r.json())["tracks"] == 1

        r = await client.get("/api/library")
        data = await r.json()
        assert data["tracks"][0]["url"] == "http://192.0.2.10:8099/media/tone.mp3"

        r = await client.get("/media/tone.mp3")
        body = await r.read()
        assert r.status == 200 and len(body) > 1000
        assert r.headers["Accept-Ranges"] == "bytes"
        assert r.headers["Content-Type"] == "audio/mpeg"

        r = await client.get("/media/tone.flac")
        assert r.status == 404  # only tone.mp3 exists in this fixture

        r = await client.get("/media/tone.mp3", headers={"Range": "bytes=0-99"})
        assert r.status == 206
        assert len(await r.read()) == 100

        # traversal and non-audio are refused
        r = await client.get("/media/%2e%2e%2f%2e%2e%2fetc%2fpasswd")
        assert r.status == 404
        r = await client.get("/media/notes.txt")
        assert r.status == 404
        r = await client.get("/media/missing.mp3")
        assert r.status == 404


@pytest.mark.asyncio
async def test_stream_transcodes_to_mp3(tmp_path):
    _make_tone(tmp_path)
    settings = Settings()
    settings.library_dir = tmp_path

    app = create_app(settings)
    async with TestClient(TestServer(app)) as client:
        r = await client.get("/stream/tone.mp3?delay_ms=200")
        body = await r.read()
        assert r.status == 200
        assert r.headers["Content-Type"] == "audio/mpeg"
        # MP3 frame sync or ID3 header
        assert body.startswith(b"ID3") or body[:1] == b"\xff"
        assert len(body) > 2000


@pytest.mark.asyncio
async def test_alexa_endpoint_returns_play_directive(tmp_path):
    _make_tone(tmp_path)
    settings = Settings()
    settings.library_dir = tmp_path
    settings.public_base_url = "https://hub.example.com"

    app = create_app(settings)
    async with TestClient(TestServer(app)) as client:
        r = await client.post("/alexa", json={"request": {"type": "LaunchRequest"}})
        assert r.status == 200
        body = await r.json()
        directive = body["response"]["directives"][0]
        assert directive["audioItem"]["stream"]["url"] == "https://hub.example.com/stream/tone.mp3"
