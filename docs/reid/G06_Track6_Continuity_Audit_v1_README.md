# G06 P1 — Track S000:6 Identity Continuity Audit (v1)

**Project:** NHL Puck Tracking & Passing Networks
**Goal:** Determine whether temporary BoT-SORT track `S000:6` consistently represents the player identified by the researcher as **FRI #22 Christoph Bertschy**, SIHF `150352`, across the previously processed G06 P1 MP4 00:03–00:13 window.

## Context

- Existing tracking report: **298 detections across 300 frames** (99.3% numerical coverage). This does **not** prove physical identity continuity.
- Original visual anchor: The researcher identifies `S000:6` as FRI #22 at the opening faceoff.
- Do **not** treat the anchor as blanket confirmation of every frame; review for jumps, swaps, and ambiguities.
- The 10-second saved tracking run used a provisional single camera segment; camera-cut handling is not separately verified in this interval.

## Input

Only existing saved G06 run artifacts are used:

```text
local_artifacts/possession_probe_G06_P1_v2/runs/run_20261127T022325Z_a3deec/tracking/track_observations.csv
local_artifacts/possession_probe_G06_P1_v2/runs/run_20261127T022325Z_a3deec/tracking/tracking_metadata.json
local_artifacts/possession_probe_G06_P1_v2/runs/run_20261127T022325Z_a3deec/tracking_source_frames/frame_XXXX.jpg
```

The script verifies that the metadata identifies **3–13 seconds at 30 FPS**, that frame names are well-formed, that tracked bounding boxes are valid, and that there are no duplicate target observations per frame.

## Run

From the repo root with the established `NHL-FiftyOne-3.12` environment active:

```bash
python -u scripts/reid/audit_g06_track6_continuity_v1.py
```

### New artifacts, written only if output directory does not already exist

```text
local_artifacts/reid/g06_track6_continuity_audit_v1/
    track6_full_300frames_review.mp4
    track6_continuity_contact_sheet.jpg
    track6_frame_audit.csv
    track6_identity_review_queue.csv
    audit_summary.json
    README_REVIEW_FIRST.md
```

- **MP4**: full 300-frame review video with green rectangle on `S000:6`; orange on other overlapping track boxes; red banner when target track is absent. Uses local OpenCV MP4V writer (if unavailable, the script still produces the other outputs and reports that video was skipped).
- **Contact sheet**: chronological checkpoints plus high-overlap, missing-frame-boundary, and movement/scale-change review cases.
- **Frame audit**: every frame, target visibility, box coordinates and motion/IoU flags. These flags identify frames requiring review, not proven identity switches.
- **Identity review queue**: unverified per-frame review rows with explicit `same_physical_player` and `observed_jersey` fields for human adjudication.
- **Summary**: coverage metrics and remaining uncertainty.

## Review instructions

1. Open the MP4 in QuickTime and watch whether the **green rectangle** stays on one physical player from start to finish. The original opening-faceoff player is thought to be FRI #22.
2. Consult the contact sheet, particularly missing-frame neighbors and sudden movements or overlaps. The two frames absent in the earlier summary are expected to be flagged, but the exact indices will be taken from saved output.
3. Record **yes / no / uncertain** in the review queue for inspected frames. A missing box is **not** a player leaving the ice.
4. Report the **first frame or MP4 timestamp** where identity appears to switch, if any. Do not convert tracking IDs to permanent player identities unless independently verified.

## Preservation

- No model loads, model inference, training, image archive processing, network calls, or G07 access.
- The input tracking CSV and JPEGs are never written or altered.
- The previously generated registry remains untouched; no permanent track-to-identity mapping is created automatically.
- Source code package is additive. Output dir creation is exclusive and fails safely on rerun rather than overwriting.

## Test status

Generated and inspected with a synthetic **300-frame** fixture, including two missing target observations; resulting MP4 validated at 30 FPS and 300 frames. Real G06 visual identity continuity is **not yet evaluated**. The synthetic frames are not included in this distribution.
