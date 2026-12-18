# Plan to Dec 24

Today: 2026-12-17 (Thu). ~7 days. Phases are ordered so a partial finish still
gives a working dinner.

## P0 — On-site probes (day 0, 45 min)

- [ ] All three devices on the same Wi-Fi SSID, same subnet as hub host.
- [ ] `heterocast devices` lists Google Home + Mi TV Stick; create `Sala` group
      in Google Home app and confirm the group appears.
- [ ] Local file play to `Sala` works and is synced.
- [ ] Echo: test A2DP pair from `server` (hci0) with `bluetoothctl`.
- [ ] Record results in `docs/probes.md` table (append a Results section).
- **Stop**: if the Mi TV Stick cannot join the group, decide fallback
  (individual casts vs. SmartTube/Mi TV Stick's own YT Music app).

## P1 — Hub at home (day 1 evening)

- [ ] `uv venv && uv pip install -e '.[yt,dev]'` on the host that will live
      near the speakers (needs a stable LAN IP).
- [ ] Point `HETEROCAST_LIBRARY` at the Christmas playlist folder.
- [ ] `pytest` green; `heterocast serve` running under systemd user unit or tmux.
- [ ] Confirm `/media` Range works from another LAN device (`curl -r 0-99`).
- [ ] Firewall allows TCP 8099 inbound from LAN.

## P2 — Echo leg (day 2 evening)

- [ ] If E1 (Bluetooth) works: write a tiny `bt-sink` helper/systemd unit on the
      host to route a given stream/file to the paired Show; test pause/resume.
- [ ] Else E2: cloudflared tunnel + hub `HETEROCAST_PUBLIC_URL`, register Alexa
      dev skill per `docs/probes.md` §5, verify LaunchRequest and next-track
      enqueue, and test on the actual Show.
- [ ] Decide Echo volume/preset (mono speaker, keep it modest in the mix).

## P3 — YouTube Music (day 3 evening)

- [ ] Phone YT Music app → Cast to `Sala` (works natively; no hub involvement).
- [ ] `heterocast yt` works from hub for the same song (needed if the Echo leg
      should also carry YT Music or for automation).
- [ ] Save a "dinner mix" as a local folder or a YT Music playlist; add a
      `heterocast play-all` wrapper (loop over tracks with `stream_type=BUFFERED`
      — Queen Mary: queueing requires re-cast per track since Cast Default Media
      Receiver shows no queue unless sender enqueues; TODO: implement enqueue loop
      in cast_adapter).

## P4 — Rehearsal (day before, 30 min)

- [ ] Dry run: start hub, start `Sala` playback, join Echo, run 2–3 tracks.
- [ ] Measure same-room latency by ear; tune `--delay-ms` / `HETEROCAST_SKILL_DELAY_MS`.
- [ ] Have fallback ready: Spotify Premium (existing `speaker-connect` on server)
      → Cast group + Echo natively, no custom skill.
- [ ] Power plan: keep hub host from sleeping; disable Wi-Fi roaming / power save.

## Stretch (only if everything else is done)

- [ ] Alexa request-signature verification in `POST /alexa`.
- [ ] Queue support in `cast_adapter` (enqueue subsequent tracks via
      `MediaController.enqueue` / `play_media(..., enqueue=True)`).
- [ ] Phone-mic sync measurement tool (record both outputs, cross-correlate to
      estimate offset in ms; then apply delay).
- [ ] `heterocast yt` fallback to official app cast instructions when yt-dlp breaks.

## Known unknowns (track here)

- Mi TV Stick speaker-group reliability (Android TV update dependent).
- Echo Show A2DP sink on stock firmware for this unit.
- `amazon.com.mx` + Alexa+ skill launch-by-utterance rejection → use skill ID.
