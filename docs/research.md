# Research: can a 2016 Google Home, an Echo Show 5 (3rd gen) and a Xiaomi TV Stick play the same music?

Researched 2026-12-17. Sources linked inline. "Verified" below means checked
against primary documentation or code; empirical device tests are listed in
`probes.md` because none of the three devices were reachable on the dev LAN
(`avahi-browse -art` on 192.168.100.0/24 found no `_googlecast._tcp` services).

## TL;DR

There is no single protocol all three speak. They fall into two families:

1. **Google Cast**: Google Home (2016) + Xiaomi TV Stick (Chromecast built-in).
   One Google Home **speaker group** covers both, sample-synced by Google, and the
   YouTube Music app can cast straight to it.
2. **Alexa**: Echo Show 5 (3rd gen). Cannot join Cast. Reachable two ways:
   - **Bluetooth A2DP sink** — Echo Shows accept audio from a paired phone
     ("Alexa, pair"); a hub host with a Bluetooth adapter can be that phone.
     Zero developer accounts.
   - **Custom Alexa skill** (AudioPlayer interface) served by the hub over a
     public HTTPS URL, so Alexa's cloud can fetch the stream. Needs an Amazon
     developer account and a tunnel; this is what Music Assistant's unofficial
     Alexa provider does.

The hub (`heterocast`) builds one media path (local files → HTTP, YouTube Music →
`yt-dlp` → MP3 stream) and exposes it to both families.

## Device capability matrix

| | Google Home (1st gen, 2016) | Xiaomi Mi TV Stick | Echo Show 5 (3rd gen) |
|---|---|---|---|
| Voice assistant | Google Assistant | Google Assistant | Alexa |
| Cast receiver | ✅ Google Cast audio (not Bluetooth speaker) | ✅ Chromecast built-in | ❌ |
| Joins Google speaker group | ✅ (with Chromecast Audio / 2nd-gen+ Chromecast / Cast speakers) | ⚠️ Supported since 2020 Chromecast built-in update; widely reported flaky on Android TV | ❌ |
| Bluetooth | ❌ no audio-in (Cast only) | ❌ (remote is BLE) | ✅ A2DP **both directions** (phone → Show works) |
| Analog audio out | ❌ | ❌ | ❌ (no 3.5 mm since Show 5 2nd gen) |
| Native YouTube Music | ✅ via Cast from YT Music app | ✅ (app or cast) | ❌ YT Music not on Alexa |
| Multi-room music services | Cast apps (YT Music, Spotify…) | same | Alexa MRM: Amazon Music, Apple Music, Spotify, Pandora, Tidal, SiriusXM, TuneIn, iHeartRadio — **not YouTube Music** |

Sources:
- Google Home 2016 = Cast-only, not a Bluetooth speaker:
  <https://arstechnica.com/gadgets/2016/11/google-home-review-a-step-forward-for-hotwords-a-step-backward-in-capability/>
- Google Home codecs (Chromecast Audio / Google Home / Home Mini: FLAC up to
  96 kHz/24-bit, HE-AAC, LC-AAC, MP3, Opus, Vorbis, WAV; ALAC & AIFF absent):
  <https://developers.google.com/cast/docs/media>
- Cast discovery is mDNS `_googlecast._tcp`, same Wi-Fi network, no pairing;
  receivers fetch the media themselves over HTTP(S) and need Range support for
  seeking: <https://developers.google.com/cast/docs/discovery>,
  <https://getdigr.app/blog/how-google-cast-works>
- Speaker groups and group-delay correction:
  <https://support.google.com/googlenest/answer/7174267>
- Mi TV Stick specs (Android TV 9, Chromecast built-in):
  <https://www.mi.com/global/product/mi-tv-stick>
- Android TV speaker-group support & flakiness:
  <https://piunikaweb.com/2022/01/07/android-tv-with-chromecast-speaker-group-compatibility-issue>
- Echo Show 5 2nd gen A2DP in both directions (Amazon staff, supersedes the 1st
  gen 3.5 mm jack): <https://www.amazonforum.com/s/question/0D56Q00009FOuE9SAL/echo-show-5-does-not-have-an-aux-out->
- Pairing a phone to an Echo/Echo Show as a Bluetooth speaker:
  <https://www.aboutamazon.com/news/devices/connect-alexa-bluetooth>
- Echo Show 5 3rd gen: no analog audio I/O, mono speaker, multi-room yes:
  <https://pressroom.consumerreports.org/electronics-computers/smart-speakers/amazon-echo-show-5-3rd-gen/m410246>
- Alexa Multi-Room Music service list and the Bluetooth-output caveat:
  <https://on.theverge.com/23609260/amazon-echo-multiroom-music-playback-how-to>,
  <https://www.pocket-lint.com/how-to-set-up-and-play-music-on-multiple-amazon-echo-devices>

## How the Echo Show can be reached

### Option E1 — Bluetooth A2DP sink (no Amazon account gymnastics)

Amazon documents A2DP streaming from phone to Echo Show; the Show exposes itself
as a Bluetooth speaker when you say "Alexa, pair". A hub host with a Bluetooth
adapter (the `server` box has `hci0`) can pair with the Show and play any audio
via BlueZ/`bluealsa` or PipeWire. This is the lowest-friction path.

Caveats:
- Range ~10 m indoors; the hub must sit near the Show (or use a Raspberry Pi as
  a remote Bluetooth endpoint fed by a network stream).
- Bluetooth adds ~100–300 ms latency — audible flam only if the Echo sits in the
  same room as a Cast speaker. In another room it is invisible.
- One paired device at a time; the Show cannot be in an Alexa speaker group while
  acting as a Bluetooth sink (documented community workaround: remove it from
  "always" speaker groups).
- A custom-firmware project (`techo5`) reports the Show's stock BT chip drops
  modern P-256 pairing keys on modified kernels — not relevant to stock Amazon
  firmware, but if stock pairing fails, try a phone first to confirm the radio
  works: <https://github.com/HuskerMinion/techo5/issues/105>

### Option E2 — custom Alexa AudioPlayer skill (official API, public HTTPS)

Alexa has no "cast" API, but a custom skill with the **AudioPlayer** interface
may return an `AudioPlayer.Play` directive containing any HTTPS stream URL.
Amazon's cloud fetches the stream, so the URL must be internet-reachable with a
valid TLS certificate (Cloudflare Tunnel / Tailscale Funnel → hub). Amazon
requires an Amazon Developer account and a development-mode skill (no store
review needed). `heterocast`'s `POST /alexa` implements this: stateless queue
token, `PlaybackNearlyFinished` → `ENQUEUE` next track, stop/pause intents.

Prior art and notes:
- Music Assistant's experimental Alexa player provider (same pattern):
  <https://www.music-assistant.io/player-support/alexa>
- A more complete Music Skill (native queue/art/metadata, Subsonic backend):
  <https://github.com/312-dev/ma-alexa-music-skill>
- **Mexico / Alexa+ caveat**: on `amazon.com.mx` accounts with Alexa+ enabled, the
  "ask `<skill>` …" launch path can be rejected with "No se admite la
  reproducción de música del proveedor …"; the fix is to invoke the skill by ID
  (`run_skill("amzn1.ask.skill.…")`) instead of by utterance, see
  <https://github.com/alams154/music-assistant-alexa-skill-prototype/issues/94>.
  An Alexa skill is personal and can be tested in dev mode on the same account.

## YouTube Music paths

1. **Official app casting** (best, zero code): YT Music app → Cast button → any
   Cast device or Google Home speaker group. Works on Google Home and Mi TV Stick
   (and covers Chromecast-group sync). Free accounts can cast; Premium improves
   quality/no-ads.
2. **Hub resolution via `yt-dlp`**: `heterocast yt "Group" "query or URL"` runs
   `yt-dlp -f bestaudio -g` on the hub and pipes the audio through ffmpeg to an
   MP3 live stream the hub serves (`/yt`). Needed for the Echo leg and for
   scripted/automated playback. Stream URLs expire (hours); the hub resolves at
   request time. Personal use only — bypassing ads/ToS is on you; YouTube
   changes break yt-dlp periodically.
3. **Alexa skill for YT Music**: no official support. An AudioPlayer skill can
   stream a hub `/yt` URL (YouTube Music → MP3 → Alexa), or Music Assistant can
   stream it from its own providers.

## Approaches rejected (and why)

- **DLNA / UPnP "mesh"**: none of the three devices act as a generic UPnP media
  renderer out of the box (Google Home is Cast-only; Echo Show has no DMR; the
  Mi TV Stick would need a sideloaded app). Apple AirPlay: none supports it.
- **Snapcast**: excellent sample-accurate multiroom (server + Snapdroid clients),
  but there is no client for Google Home, Echo Show, or Mi TV Stick without
  sideloading on the Android TV only. Would only solve 1 of 3 devices.
- **Make the Linux hub look like a Chromecast**: no maintained project implements
  Cast receiver certification for arbitrary Cast apps (`plaincast`, `PiCAST`,
  `shanocast` — see prior note in `speaker-connect`); YouTube Music specifically
  requires a certified receiver.
- **Alexa Multi-Room Music group**: cannot carry YouTube Music, and cannot carry
  arbitrary local streams/skills ("Multi-room music does not work with non-music
  content, skills or other things"). Also incompatible with the Echo Show's
  Bluetooth-output mode.

## Related prior work on this machine

- `speaker-connect`: makes the `server` box a Spotify Connect target via
  raspotify — useful as a *fallback* if the dinner ends up needing Spotify
  (Spotify casts to Cast groups natively and plays on Echo natively, so the same
  playlist reaches all three ecosystems without custom code).
- `music-hub`: the owner's existing local music tooling (beets, navidrome-ish
  stack). heterocast's library server is intentionally standalone and can point
  `HETEROCAST_LIBRARY` at the same folder.
