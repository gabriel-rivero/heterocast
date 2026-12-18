# heterocast

One hub, three walled gardens. Cast local audio and YouTube Music to a mixed
household for Christmas dinner:

| Device | Platform | Cast receiver? | Alexa? | How heterocast drives it |
|---|---|---|---|---|
| Google Home (1st gen, 2016) | Google Cast | ✅ audio-only receiver | — | Google Home **speaker group** (synced by Google) |
| Xiaomi Mi TV Stick | Android TV 9 + Chromecast built-in | ✅ | — | same Cast group, or cast to it individually |
| Amazon Echo Show 5 (3rd gen) | Fire OS / Alexa | ❌ | ✅ | **A2DP Bluetooth sink** (no dev account) *or* the hub's **Alexa AudioPlayer skill** (public HTTPS) |

The hub (`heterocast`) is a small HTTP server: it indexes a local music folder,
serves the files in formats Cast can decode natively, transcodes the rest
(ALAC/AIFF) to MP3 on the fly, resolves YouTube Music links with `yt-dlp` into a
live MP3 stream, and exposes a minimal Alexa AudioPlayer skill endpoint.

## Quickstart

```sh
uv venv && uv pip install -e '.[yt,dev]'
HETEROCAST_LIBRARY=~/Music .venv/bin/heterocast serve
# other terminal
.venv/bin/heterocast devices                    # list Cast devices + speaker groups
.venv/bin/heterocast play "Sala" song.flac      # cast a local file to a group
.venv/bin/heterocast yt  "Sala" "cumbia navideña"  # YouTube Music via hub → group
```

Config is all environment variables — see `heterocast/config.py` and
`docs/architecture.md`:

| Var | Purpose |
|---|---|
| `HETEROCAST_LIBRARY` | music directory (default `./music`) |
| `HETEROCAST_PORT` | hub port (default `8099`) |
| `HETEROCAST_ADVERTISE_HOST` | LAN IP that receivers fetch media from (needed for Cast) |
| `HETEROCAST_PUBLIC_URL` | public HTTPS origin for the Alexa leg (tunnel host) |
| `HETEROCAST_SKILL_DELAY_MS` | silence prepended to Alexa stream to nudge sync |
| `HETEROCAST_SKILL_QUEUE` | comma-separated track paths for the Alexa skill queue |

HTTP API: `GET /health`, `GET /api/library`, `GET /media/<path>` (Range-capable),
`GET /stream/<path>?delay_ms=N` (live MP3), `GET /yt?q=<url|search>`,
`POST /alexa` (Alexa skill endpoint).

## Status (what was actually run)

- ✅ Unit/integration tests pass on the hub: library scan, Range requests (206),
  path-traversal rejection, MP3 transcode streaming with silence delay, Alexa
  directive generation (`.venv/bin/python -m pytest`).
- ✅ `heterocast devices` runs on the dev box (no Cast hardware present on that
  LAN at research time, so device discovery itself is untested against real hardware).
- ✅ `/yt` verified end-to-end on the dev box: search string → `yt-dlp` → ffmpeg →
  147 s MP3 stream (`audio/mpeg`) served to any HTTP client.
- ⚠️ Cast playback, group sync, Echo Bluetooth pairing, and the live Alexa skill
  are implemented against the documented protocols but **must be verified on the
  dinner LAN** — checklist in `docs/probes.md`.

## Docs

- `docs/research.md` — what each device can and cannot do, with sources, and why
  the other approaches (DLNA, Snapcast, AirPlay, Chromecast-emulation) were rejected.
- `docs/architecture.md` — hub design, adapters, sync model, open risks.
- `docs/probes.md` — on-site checklist to run before the dinner (go/no-go tests).
- `docs/plan.md` — phased plan to Dec 24.

## License

MIT
