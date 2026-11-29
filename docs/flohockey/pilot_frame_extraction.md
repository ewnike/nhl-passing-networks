# FloHockey — Pilot Frame Extraction

## Purpose

Document the original frame-extraction procedure used for the
Swiss National League Finals G01 HockeyRink pilot.

## Source Video

`local_artifacts/flohockey/swiss_nl_2026_finals/G01/periods/G01_P1.mp4`

Video properties:

- Resolution: 1920 × 1080
- Frame rate: 25 FPS
- Video codec: H.264
- Audio codec: AAC

## Original Pilot Extraction

The first 60 seconds of Period 1 were sampled at one frame
per second.

### FFmpeg Command

```bash
ffmpeg \
  -hide_banner \
  -loglevel error \
  -i local_artifacts/flohockey/swiss_nl_2026_finals/G01/periods/G01_P1.mp4 \
  -t 60 \
  -vf "fps=1" \
  -start_number 0 \
  -q:v 2 \
  local_artifacts/flohockey/swiss_nl_2026_finals/G01/frames/P1_pilot/frame_%04d.jpg