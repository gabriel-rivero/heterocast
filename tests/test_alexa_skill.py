from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest

from heterocast.alexa_skill import AlexaSkill
from heterocast.config import Settings
from heterocast.library import Library


@pytest.fixture
def lib(tmp_path: Path) -> Library:
    for name in ("a.mp3", "b.flac", "c.alac"):
        (tmp_path / name).write_bytes(b"0")
    return Library(tmp_path)


def settings(tmp_path: Path, *, public: bool = True) -> Settings:
    s = Settings()
    s.library_dir = tmp_path
    s.public_base_url = "https://hub.example.com" if public else ""
    return s


def test_library_scan_and_transcode_flags(lib):
    tracks = {t.path: t for t in lib.scan()}
    assert tracks["a.mp3"].needs_transcode is False
    assert tracks["b.flac"].mime == "audio/flac"
    assert tracks["c.alac"].needs_transcode is True


def test_launch_plays_first_track(lib, tmp_path):
    skill = AlexaSkill(settings(tmp_path))
    reply = skill.handle(lib, {"request": {"type": "LaunchRequest"}})
    directives = reply["response"]["directives"]
    assert len(directives) == 1
    play = directives[0]
    assert play["type"] == "AudioPlayer.Play"
    assert play["audioItem"]["stream"]["url"] == "https://hub.example.com/stream/a.mp3"


def test_nearly_finished_enqueues_next(lib, tmp_path):
    skill = AlexaSkill(settings(tmp_path))
    token = base64.urlsafe_b64encode(json.dumps({"i": 0}).encode()).decode()
    reply = skill.handle(
        lib,
        {
            "request": {"type": "AudioPlayer.PlaybackNearlyFinished"},
            "context": {"AudioPlayer": {"token": token}},
        },
    )
    play = reply["response"]["directives"][0]
    assert play["playBehavior"] == "ENQUEUE"
    assert play["audioItem"]["stream"]["url"].endswith("/stream/b.flac")


def test_last_track_nearly_finished_no_directive(lib, tmp_path):
    skill = AlexaSkill(settings(tmp_path))
    token = base64.urlsafe_b64encode(json.dumps({"i": 2}).encode()).decode()
    reply = skill.handle(
        lib,
        {
            "request": {"type": "AudioPlayer.PlaybackNearlyFinished"},
            "context": {"AudioPlayer": {"token": token}},
        },
    )
    assert "directives" not in reply["response"]


def test_delay_ms_appended(lib, tmp_path):
    s = settings(tmp_path)
    s.skill_delay_ms = 400
    skill = AlexaSkill(s)
    reply = skill.handle(lib, {"request": {"type": "LaunchRequest"}})
    assert reply["response"]["directives"][0]["audioItem"]["stream"]["url"].endswith("?delay_ms=400")


def test_no_public_url_refuses_to_stream(lib, tmp_path):
    skill = AlexaSkill(settings(tmp_path, public=False))
    reply = skill.handle(lib, {"request": {"type": "LaunchRequest"}})
    assert "directives" not in reply["response"]
    assert "public HTTPS" in reply["response"]["outputSpeech"]["text"]
