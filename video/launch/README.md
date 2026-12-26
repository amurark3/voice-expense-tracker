# Bahi Khata launch update

From the project root, run `node video/launch/render.mjs` with the original demo's Node dependencies, FFmpeg, FFprobe and Chromium.

- `output/social/2026-12-26/04-youtube-chai-short/` receives the narrated 23-second Short with burned-in English captions, the SRT and the vertical cover.
- `output/social/2026-12-26/05-x-live-launch/` receives the X launch graphic.

The title, description, post copy and alt text are maintained manually in the corresponding folders.

To refresh the source assets in `video/public/launch/` from this checkout, run `node video/launch/capture.mjs`. The sample December ledger uses a temporary local store with fixed dates and no network calls to Sarvam. The capture exercises the app's month, category and day filters. Narration uses six Sarvam requests if the cached files are absent. To generate it, run `env 'SARVAM_API_KEY=op://<vault>/<item>/<field>' op run -- .venv/bin/python -m video.launch.speech`.
