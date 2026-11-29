# G06 P1 puck-possession input experiment — v1

**Status:** Package tested with `py_compile` and offline source-frame mapping self-test. **Not yet run on the user's Mac.**

## Purpose

Generate synchronized HockeyAI puck, skater, goalie, and referee detections for the reconstructed **G06 Period 1 video between 02:02.000 inclusive and 02:34.000 exclusive**. This creates inputs for *future* puck continuity, possession, and pass-candidate inference. It does **not** automatically find possession or passes.

## Important timeline qualification

The old 1-FPS `player_review_1fps` screenshots were not visually identical to an FFmpeg frame extracted at nominal 122.000 seconds. This experiment deliberately uses **only** the authoritative `G06_P1_normalized_v1.mp4` for extraction and reports **reconstructed-video timestamps**. It makes no claim that these equal the **game clock**, or that older 1-FPS records are exactly aligned.

Before execution, **view the reconstructed source video around 02:02–02:34** and confirm it contains the intended live-play interval. If not, change the time window in a new version of the script *before any run*, rather than assuming prior labels align.

To view directly on macOS: `open -a QuickTime\ Player local_artifacts/flohockey/swiss_nl_2026_finals/G06/reconstructed_periods/G06_P1_normalized_v1.mp4` and seek to 02:02.

## Inputs (never modified)

- `local_artifacts/flohockey/swiss_nl_2026_finals/G06/reconstructed_periods/G06_P1_normalized_v1.mp4`
- `local_artifacts/models/hockeyai/HockeyAI_model_weight.pt`
- Installed `ffmpeg`, `ffprobe`, `ultralytics` and its runtime requirements.

The preflight verifies video existence, 30 FPS, 1920×1080, duration covering the target, model existence and required class names, and whether the output directory is unused. Source pixel/frame coordinates are indexed at 30 FPS.

## Installation

From `~/Documents/github/nhl-passing-networks`, after downloading `G06_P1_Puck_Probe_v1.zip` to `~/Downloads`:

```bash
unzip -n ~/Downloads/G06_P1_Puck_Probe_v1.zip -d .
python scripts/possession/g06_p1_puck_probe_v1.py selftest
python scripts/possession/g06_p1_puck_probe_v1.py preflight
```

The `selftest` and `preflight` write **no experiment output**.

## Separate execution command

**Only after confirming the video around 02:02–02:34 is the intended clip:**

```bash
python -u scripts/possession/g06_p1_puck_probe_v1.py run --confirm-source-window
```

Default device is CPU; no GPU required. For supported alternate devices, pass `--device ...`. Inference uses `HockeyAI_model_weight.pt` at `imgsz=1280`, `conf=0.15`, and dynamically resolves the model's class names for `puck`, `player`, `goalie`, and `referee`. All candidate boxes above threshold are saved; the program does not select one puck per frame, deduplicate detections, or interpolate missing boxes. Inference does not run BoT-SORT; player track IDs are not produced by this detector-only pass.

## Output location (no-overwrite)

`local_artifacts/possession_probe_G06_P1_puck_10fps_v1/`

- `frames/`: 320 decoded JPEG frames at source indices 3660, 3663, ..., 4617
- `detections.csv`: all predicted boxes for selected classes, with class, confidence and pixel coordinates
- `puck_detections.csv`: all puck candidates only (may contain multiple per frame)
- `frame_inventory.csv`: one row **for every sampled frame**, including frames with zero puck detections
- `audit_summary.json`: source/model provenance, class counts, source frame and timestamp mapping
- `COMPLETE.marker`: present **only if all frame processing and exports finished successfully**

The script refuses to overwrite the output directory; failed runs leave partial data in place for inspection. Do not delete a failed run without preserving evidence. Use a new version/output directory for retries.

### Temporal mapping

- Source: reconstructed 30-FPS P1 video, not the older 1-FPS review images.
- Frame `i` maps to 30-FPS **source frame index** `3660 + 3*i`.
- Reported video time is source frame index / 30 (122.000, 122.100, ... 153.900 seconds).
- The FFmpeg filter selects by decoded frame index, avoiding ambiguous 1-FPS screenshot naming.
- No game-clock value is assigned by inference. Camera cuts/replays require separate review before puck trajectory continuity can be inferred.

## Evaluation boundaries

The initial 1-FPS diagnostic found 19 puck candidates across 14 of 32 timestamps; **not** 19 verified puck objects. The new 10-FPS experiment should be evaluated for true puck precision, frame coverage, duplicate candidates, temporal gaps, camera transitions, and plausible movement relative to players. A puck next to a skater box does not prove possession; a detected transition does not prove a completed pass.

## Implementation checks done before distribution

- Python syntax compilation
- Offline source-frame mapping selftest: 320 unique sampled indices from 3660 to 4617 inclusive, every 3 frames
- Preflight and output no-overwrite logic reviewed statically

Live Ultralytics inference, source extraction, visual alignment and CSV contents **not verified on your Mac**.
