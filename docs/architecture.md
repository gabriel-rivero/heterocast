# Architecture

```
                phone (YT Music app) ──cast──┐
                                               ▼
   ┌──────────────────────────────┐   Google Home speaker group   ┌──────────────────┐
   │  heterocast hub (server)     │──► Google Home (2016)         │   Xiaomi Mi TV   │
   │  aiohttp: :8099              │    + Mi TV Stick (Cast)       │   Stick (Cast)   │
   │  /media  /stream  /yt  /alexa│                               └──────────────────┘
   └──────────┬───────────────────┘
              │ A2DP (local BT adapter, hci0 on `server`)  ──► Echo Show 5 (3rd gen)
              │ or POST /alexa via public HTTPS tunnel      ──► Echo Show 5 (3rd gen)
              ▼
         music folder (mp3/flac/m4a/aac/ogg/opus/wav + alac/aiff/wma transcoded)
```

## Components

| File | Role |
|---|---|
| `heterocast/config.py` | env-driven `Settings` (library, host/port, advertise host, public URL, skill queue/delay) |
| `heterocast/library.py` | scans folder, MIME map, `needs_transcode` for ALAC/AIFF/WMA, path-traversal guard |
| `heterocast/server.py` | aiohttp app: `/health`, `/api/library`, `/media/<path>` (FileResponse, Range), `/stream/<path>?delay_ms=` (ffmpeg → MP3 pipe), `/yt?q=`, `POST /alexa` |
| `heterocast/cast_adapter.py` | pychromecast 14: `discover()` lists devices + groups; `play()` casts to a device or Google Home group and waits for `PLAYING/BUFFERING` |
| `heterocast/alexa_skill.py` | stateless AudioPlayer skill: LaunchRequest → Play; PlaybackNearlyFinished → ENQUEUE next; stop/pause intents |
| `heterocast/cli.py` | `serve`, `devices`, `play`, `yt` |

## Media path

- **Local files**: receivers fetch directly from `/media/...` with HTTP Range
  (aiohttp `FileResponse` → `Accept-Ranges: bytes`, tested 206). Cast-supported
  codecs are served untouched; ALAC/AIFF/WMA are piped through `ffmpeg` to MP3.
- **Live/transcoded stream**: `/stream/<path>` pipes ffmpeg to MP3 128k
  (`audio/mpeg`, chunked). `?delay_ms=N` prepends N ms of digital silence
  (`anullsrc` + `concat`) to nudge a laggy leg into sync. Used by the Alexa skill
  and useful for any non-Cast consumer.
- **YouTube Music**: `/yt?q=<URL or search>` resolves with `yt-dlp -f bestaudio -g`
  at request time and pipes the result through ffmpeg to MP3. Cast receivers get
  an `audio/mpeg` URL (`heterocast yt ...`), so YT Music can reach the Cast group
  even without the phone; the Echo leg uses `/stream`/`/yt` through the skill.
  For plain convenience the YT Music app's own Cast button is still the best
  Cast-group path (native, no hub in the middle).

## Sync model (honest version)

- **Within a Google speaker group** Google syncs members itself (ms-level).
  Devices that drift can get per-device "group delay correction" in the Home app.
- **Across ecosystems there is no shared clock.** Realistic strategies:
  1. Put the Echo Show in another room (no acoustic comparison) — recommended.
  2. If same room: use `HETEROCAST_SKILL_DELAY_MS` (or `--delay-ms`) to align the
     Echo leg by ear; Bluetooth adds ~150–300 ms, so start at 0 for skill-over-WiFi
     and 200–300 for BT.
  3. A measurement rig (phone mic recording of both speakers → cross-correlation)
     is a stretch goal, not required for the dinner.
- Google Home's own **Bluetooth output** cannot be used simultaneously with
  speaker-group playback for arbitrary sources; keep the old Home on the group.

## Security / exposure

- `/media`, `/stream`, `/yt` are unauthenticated by design (LAN trust). If the
  hub is exposed via a tunnel for Alexa, expose only what is needed and consider
  putting a long random path prefix in front of `/stream` (Alexa only fetches
  the exact URL the skill returns). `POST /alexa` should be restricted to
  Amazon's Alexa request signature (verify `SignatureCertChainUrl`/`Signature`
  headers) before going beyond dev-mode testing — TODO in the plan.
- Library endpoint refuses `..` traversal and non-audio extensions (tested).

## Open risks

- Mi TV Stick joining the speaker group may silently fail (Android TV/Cast
  built-in updates vary). Fallback: cast to Google Home group and cast to Mi TV
  Stick separately — offsets then differ by buffering (±buffer), acceptable in a
  large room, or use its own app.
- Echo Show A2DP sink on stock firmware not yet verified on this specific unit.
- `amazon.com.mx` + Alexa+ accounts may reject skill launch-by-utterance; use
  `run_skill(skill_id)` (see research.md).
- yt-dlp URL expiry / YouTube changes — resolve at request time; fallback is the
  official YT Music app Cast.
