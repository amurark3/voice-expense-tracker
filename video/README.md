# Bahi Khata demo film

A 60-second film in landscape and vertical formats with English captions. The two Hindi voice commands use generated speech. The browser recorded the real app processing those commands, including the recorded weekly reply. Server wait times are shortened in the edit. The monthly view includes fictional historical entries added after the weekly recap. All sample data stays separate from the live expense database.

## Render from the recorded take

Run from the repository root with Node 22.13+ and FFmpeg on the path. The source archive includes the captured take and brand graphics. On a clean checkout, use the capture instructions below to create the ignored media first.

```sh
npm ci
npx playwright install chromium
npm run generate-demo
```

The landscape MP4, thumbnail and shared English SRT go to `output/social/2026-12-26/01-youtube-demo/`. The vertical MP4 and portrait thumbnail go to `output/social/2026-12-26/02-x-demo/`. Both videos have captions burned in.

To render a single version, append `-- demo` or `-- reel`. Use `npm run generate-demo -- portrait` for just the 9:16 cover and `-- preview` for contact frames in `video/.work/`. Rendering uses cached media and makes no Sarvam calls.

## Record another take

From the full application checkout, with its Python virtual environment and 1Password CLI configured, run the following. Both steps use Sarvam credits. Back up `video/public/` first if you need to keep your current take.

```sh
env 'SARVAM_API_KEY=op://<vault>/<item>/<field>' op run -- .venv/bin/python -m video.voice
env 'SARVAM_KEY_REF=op://<vault>/<item>/<field>' npm run capture-demo
npm run generate-demo
```

The capture script launches the app on loopback port 8937 using a fresh temporary SQLite file. It supplies prerecorded speech to the browser microphone, checks both totals, retrieves the app's spoken summary and saves frame timings and tap locations. It stops its local server when done. Review the result after recapture because model output, the calendar and processing times can change.

## Edit

- Change narration in `video/voice.py`. Generated MP3 files are cached by line.
- Adjust voice start times and captions in `video/script.mjs`.
- Edit chapter timing, zooms, tap cues and layout in `video/src/film.jsx`. The illustrations are in `video/src/art.jsx`.
- The actual app captures, spoken summary, synthetic speech and timing manifest live in `video/public/`. The render prepares voice amplitudes, mixes narration and tap sounds, then uses Remotion and FFmpeg for final output.
