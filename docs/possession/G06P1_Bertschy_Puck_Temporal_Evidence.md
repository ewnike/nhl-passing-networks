# G06 P1 — Bertschy Puck Temporal Evidence

**Date:** December 4, 2026
**Game:** G06, Period 1
**Player:** Christoph Bertschy, FRI #22
**SIHF Player ID:** 150352
**Verified Track:** `S000:6`
**Status:** Preliminary temporal evidence; human review ongoing

## 1. Finding

We identified three consecutive HockeyAI puck detections at source-video timestamps **7.1, 7.2, and 7.3 seconds**, spatially aligned with Christoph Bertschy's independently human-verified player track.

This is our first documented example of combining player identity, puck detections, temporal observations, and human film review within FiftyOne.

## 2. Observed Evidence

| Video time | Source frame | Puck center (pixels) | Confidence | Distance to Bertschy box |
|---|---|---|---|---|
| 7.1 s | 213 | (952.2, 479.6) | 0.337 | 1.3 px |
| 7.2 s | 216 | (975.0, 480.1) | 0.377 | 0.0 px |
| 7.3 s | 219 | (995.7, 480.5) | 0.555 | 0.0 px |

The three candidates exhibit consistent image-space displacement and occur immediately adjacent to or inside Bertschy's verified bounding box.

At 7.3 seconds, HockeyAI also generated a separate puck candidate at `(1621.2, 695.4)`, demonstrating that multiple detections may occur in a single frame.

## 3. Human Film Review

The reviewer identified a candidate passing sequence:

**FRI #3 → FRI #27 → FRI #22 Bertschy**

Bertschy was observed skating along the far side of the ice and briefly interacting with the puck.

The reviewer estimated his possession interval near **game clock 19:56–19:55**.

The exact reception and release frames have not yet been independently established.

## 4. Methodology

The study combines:

- Human-verified Bertschy identity observations at 30 FPS.
- Frozen HockeyAI puck detection at 10 FPS.
- Exact source-frame and video-timestamp alignment.
- Visual inspection using FiftyOne 1.8.1.
- Separate annotation layers for verified identity and model-generated puck candidates.

**Dataset:** `swiss_nl_g06_p1_bertschy_puck_visual_review_v1`

**Detection artifacts:** `local_artifacts/possession_probe_G06_P1_Bertschy_opening_10fps_v1/`

**Verified identity evidence:** `local_artifacts/capstone/G06_P1_FRI22_activity_evidence_v1/`

The FiftyOne dataset contains 100 synchronized image samples, 100 verified Bertschy bounding boxes, and 69 puck candidates across 53 frames.

## 5. Interpretation and Limitations

The three detections provide **temporal and spatial evidence consistent with a puck interaction involving Bertschy**.

They do not independently prove puck possession or establish a completed pass.

The detector operates on individual frames and does not incorporate previous puck positions, player possession, or passing context. Camera movement and false-positive detections remain possible.

No passing-network edge is certified by this finding alone.

## 6. Next Steps

1. Visually verify the physical puck at source frames 213, 216, and 219.
2. Identify Bertschy's reception and release frames.
3. Review preceding and subsequent puck detections for temporal continuity.
4. Record verified possession and passing events separately from model predictions.
5. Preserve the resulting evidence for the December 7 capstone demonstration.

## Research Significance

**This finding demonstrates that independently generated player-identity and puck-detection evidence can be synchronized and examined together in FiftyOne.**

It establishes a reproducible foundation for human-reviewed puck-possession analysis and eventual construction of evidence-supported passing networks.

**Original video, frozen model, existing annotations, and G07 holdout remain unchanged.**