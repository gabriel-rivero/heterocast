from __future__ import annotations

import asyncio
import base64
import json
from typing import Any

from .config import Settings
from .library import Library, quoted_path


def _resp(directives: list[dict] | None = None, speech: str | None = None, end_session: bool = True) -> dict:
    response: dict[str, Any] = {"shouldEndSession": end_session}
    if directives:
        response["directives"] = directives
    if speech:
        response["outputSpeech"] = {"type": "PlainText", "text": speech}
    return {"version": "1.0", "response": response}


def _stop_directive() -> dict:
    return {"type": "AudioPlayer.Stop"}


class AlexaSkill:
    """Minimal Alexa AudioPlayer skill endpoint.

    Works with a *development* skill pointed at this hub over public HTTPS.
    Amazon's cloud fetches every stream URL, so ``settings.public_base_url`` is
    mandatory for this leg of the mesh. The playlist is the library sorted by
    path; the token encodes only the track index so the skill stays stateless
    between PlaybackNearlyFinished callbacks.
    """

    def __init__(self, settings: Settings):
        self.settings = settings

    def _queue(self, library: Library) -> list[str]:
        if self.settings.skill_queue:
            return self.settings.skill_queue
        return [t.path for t in library.scan()]

    def _stream_url(self, rel: str) -> str:
        base = self.settings.public_base_url
        url = f"{base}/stream/{quoted_path(rel)}"
        if self.settings.skill_delay_ms > 0:
            url += f"?delay_ms={self.settings.skill_delay_ms}"
        return url

    def _audio_item(self, library: Library, index: int) -> dict | None:
        queue = self._queue(library)
        if not queue:
            return None
        index = max(0, min(index, len(queue) - 1))
        rel = queue[index]
        track = library.track_for(rel)
        title = track.title if track else rel
        return {
            "stream": {
                "token": base64.urlsafe_b64encode(json.dumps({"i": index}).encode()).decode(),
                "url": self._stream_url(rel),
                "offsetInMilliseconds": 0,
            },
            "metadata": {"title": title, "subtitle": "heterocast"},
        }

    def _play_directive(self, library: Library, index: int, behavior: str) -> dict | None:
        item = self._audio_item(library, index)
        if item is None:
            return None
        return {"type": "AudioPlayer.Play", "playBehavior": behavior, "audioItem": item}

    def _token_index(self, request: dict) -> int:
        token = request.get("context", {}).get("AudioPlayer", {}).get("token")
        if not token:
            return 0
        try:
            return int(json.loads(base64.urlsafe_b64decode(token).decode())["i"])
        except Exception:
            return 0

    def handle(self, library: Library, request: dict) -> dict:
        rtype = request.get("request", {}).get("type", "")
        if not self.settings.public_base_url:
            if rtype in ("LaunchRequest", "IntentRequest"):
                return _resp(speech="HeteroCast needs a public HTTPS URL before Alexa can stream.")
            return _resp()

        if rtype == "LaunchRequest":
            directive = self._play_directive(library, 0, "REPLACE_ALL")
            return _resp([directive]) if directive else _resp(speech="The library is empty.")

        if rtype == "IntentRequest":
            intent = request["request"].get("intent", {}).get("name", "")
            if intent in ("AMAZON.StopIntent", "AMAZON.CancelIntent", "AMAZON.PauseIntent"):
                return _resp([_stop_directive()])
            if intent in ("PlayAudioIntent", "AMAZON.ResumeIntent", "PlayIntent"):
                directive = self._play_directive(library, 0, "REPLACE_ALL")
                return _resp([directive]) if directive else _resp(speech="The library is empty.")

        if rtype == "AudioPlayer.PlaybackNearlyFinished":
            current = self._token_index(request)
            next_index = current + 1
            if next_index < len(self._queue(library)):
                directive = self._play_directive(library, next_index, "ENQUEUE")
                if directive:
                    return _resp([directive])

        if rtype == "AudioPlayer.PlaybackFailed":
            return _resp()

        return _resp()
