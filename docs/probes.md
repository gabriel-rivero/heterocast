# On-site probes (run on the dinner LAN before building anything else)

These decide which Echo path is used. Allow ~45 minutes with all three devices
powered and on the same Wi-Fi SSID as the hub host.

## 1. Is everything visible to mDNS?

```sh
avahi-browse -art | grep -A4 _googlecast._tcp     # expect Google Home + Mi TV Stick (+ existing groups)
.venv/bin/heterocast devices                      # must list both, plus any speaker group
```

- ✅ found → continue.
- ❌ nothing → router has AP isolation / devices on different VLANs or bands;
  fix networking first (Cast discovery is mDNS-only, same L2 network).

## 2. Speaker group in the Google Home app

1. Google Home app → **+** → *Create speaker group*.
2. Add **Google Home** and **Mi TV Stick**. If the Mi TV Stick isn't listed,
   update *Chromecast built-in* on the stick (Play Store) and reboot; if it
   still refuses, note it — the plan falls back to casting individually.
3. Name it `Sala`. Re-run `heterocast devices` — a `group` entry named `Sala`
   must appear.

## 3. Local file cast to the group

```sh
HETEROCAST_LIBRARY=/path/to/music HETEROCAST_ADVERTISE_HOST=<server LAN IP> \
  .venv/bin/heterocast serve &
.venv/bin/heterocast play Sala "some track.flac" --advertise-host <server LAN IP>
```

- Listen for both devices playing: same track, no echo/flam.
- If the Mi TV Stick shows a Cast screen instead of playing audio, the group join
  failed → fall back to per-device casting.

## 4. YouTube Music

- Phone: YT Music → Cast icon → `Sala`. Confirm it plays on both.
- Hub: `.venv/bin/heterocast yt Sala "<a song>"` (needs `yt-dlp` installed).

## 5. Echo Show leg — pick one

### E1 Bluetooth sink (preferred if it works)

```sh
bluetoothctl
> power on
> scan on           # find "Echo Show 5" / "Echo-XXXX"
> pair <MAC>        # confirm on the Show's screen if asked
> trust <MAC>
> connect <MAC>
```

On the Show: say "Alexa, pair" first so it enters pairing mode.

Then route audio from the hub host to the Bluetooth sink (PipeWire or
`bluealsa`), e.g. `aplay -D bluealsa:DEV=<MAC>,PROFILE=a2dp track.wav`.

- ✅ Show plays hub audio → done, no Amazon account needed.
- ❌ PAIR fails or drops → capture the Show's Bluetooth MAC error and move to E2.

### E2 Alexa skill (public HTTPS)

1. Tunnel: `cloudflared tunnel --url http://localhost:8099` (or Tailscale Funnel).
2. Start hub with `HETEROCAST_PUBLIC_URL=https://<tunnel-host>` and
   `HETEROCAST_ADVERTISE_HOST=<LAN IP>`.
3. Alexa Developer Console → Create Skill → **Music & Audio** → **Custom** →
   **Provision your own** → endpoint = `https://<tunnel-host>/alexa`; enable
   **Audio Player** interface; add intent `PlayAudio`; build; Test tab →
   **Development**.
4. On the Show: "Alexa, open <invocation name>" → should start the first library
   track. Verify:
   - `curl https://<tunnel-host>/health` works from a phone on mobile data;
   - the skill response code in the Alexa console has no "session ended early".
5. If the Show answers "No se admite la reproducción de música del proveedor …"
   (es-MX / Alexa+) → launch the skill by ID (`run_skill("amzn1.ask.skill.…")`),
   see docs/research.md.

## 6. Sync check (only if Echo and a Cast speaker share a room)

Play white noise or a percussive track on the group and on the Echo leg; if the
Echo trails, restart the skill/Echo stream with
`HETEROCAST_SKILL_DELAY_MS=0` and increase in 100 ms steps via the URL
(`?delay_ms=`) until the flam is gone. Bluetooth typically wants 200–300 ms of
pre-delay on the *other* leg — i.e. delay the Cast side, not the Bluetooth side.
(If both legs start from the same hub, the URL prefix applies only to the leg
served by `/stream`.) Simplest acceptable answer: separate rooms → skip.
