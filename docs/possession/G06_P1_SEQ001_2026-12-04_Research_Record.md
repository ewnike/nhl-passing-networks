# G06 P1 — SEQ001 Opening possession and puck-verification record

**Review date:** 2026-12-04  
**Status:** Human-reported review observations recorded; not an independent re-review of source video.  
**Source:** G06 P1 normalized broadcast video, 30 FPS, 1920 × 1080; HockeyAI frozen detector pilot at 10 FPS.  
**Scope:** Film seconds 4.0–11.7, FRI #3 Kapla → FRI #27 → FRI #22 Christoph Bertschy → FRI #3 Kapla → dump-in from center red line.

## Timebase and evidence conventions

Opening live-play synchronization: **game elapsed seconds = film seconds − 3.0**; game clock remaining = 20:00 − elapsed. This mapping is verified for the opening segment, **not** assumed valid after cuts/replays. Source frame index = film seconds × 30 at the reviewed 0.1-second samples. `frame_000041.jpg` corresponds to film 7.1s / source frame 213 in the 10 FPS pilot.

- **Human-verified puck box:** Reviewer says detector bounding box contains physical puck.
- **Human-rejected puck box:** Reviewer says detector bounding box does not contain puck.
- **Uncertain:** Candidate or event cannot be established from current review.
- **Human-observed action:** Reviewer reports seeing a possession, release, reception, carry, or dump-in. This does not independently establish every player identity.
- **No detection:** Detector produced no puck candidate at that sampled instant; does **not** imply puck absent.

## Reviewed event chronology

| Film s | Game clock | Observation and evidence |
|---:|:---:|---|
| 4.0 | 19:59.0 | Reviewer: FRI #3 Kapla gains control, turns toward FRI #27. |
| 5.1 | 19:57.9 | Reviewer: Kapla passes to #27; detector no puck candidate. |
| 5.3 | 19:57.7 | **Verified puck box in transit**; (1364.5, 558.2), conf .612, frame 159. |
| 5.4 | 19:57.6 | **Verified puck boxed in transit**; (1411.4, 557.3), conf .601; near-duplicate (1411.8, 557.6), conf .322, requires individual candidate adjudication; frame 162. |
| 5.5 | 19:57.5 | **Verified puck box in transit**; (1451.8, 554.0), conf .396, frame 165. |
| 5.6 | 19:57.4 | Reviewer: #27 receives puck; **no detector puck candidate**. |
| 6.1–6.2 | 19:56.9–19:56.8 | Detector low-confidence candidates (.174, .175), **not reviewed**. |
| 6.4 | 19:56.6 | Detector candidate (1367.4, 603.5), conf .405, **not reviewed**. |
| 6.9 | 19:56.1 | Reviewer: #27 appears to release pass toward Bertschy; candidate (923.1, 478.1), conf .174, appears already on Bertschy's stick; **uncertain timing/association**. |
| 7.0 | 19:56.0 | No puck candidate. |
| 7.1 | 19:55.9 | **Verified puck box on Bertschy's stick**; (952.2, 479.6), conf .337; frame 213; screenshot reviewed. |
| 7.2 | 19:55.8 | **Verified puck box on Bertschy's stick**; (975.0, 480.1), conf .377; frame 216. |
| 7.3 | 19:55.7 | **Verified puck box on Bertschy's stick**; (995.7, 480.5), conf .555; frame 219. **Separate candidate** at (1621.2, 695.4), conf .263, not adjudicated in this review. |
| 7.8 | 19:55.2 | **False puck detection**, (901.4, 528.4), conf .277; frame 234. |
| 7.9 | 19:55.1 | **False puck detection**, (919.6, 528.5), conf .212; frame 237. |
| 8.0 | 19:55.0 | **Verified puck detection** moving toward offscreen Kapla; (1278.3, 569.2), conf .365; frame 240. |
| 8.1 | 19:54.9 | Reviewer: **false puck detection** on HCD #93's stick. Candidate coordinates not yet extracted. |
| 8.2 | 19:54.8 | Reviewer: **correct puck detection**. Candidate coordinates not yet extracted. |
| 8.3–8.5 | 19:54.7–19:54.5 | Reviewer: correct puck detection **and** second false candidate at HCD #93's stick in each frame. Correct candidates have higher confidence in these frames; coordinates and candidate IDs pending. |
| 9.0 | 19:54.0 | Reviewer: puck highlighted near lower-right edge of screen. |
| 9.1 | 19:53.9 | Kapla's stick enters camera frame. |
| 9.2 | 19:53.8 | Kapla re-enters camera frame. |
| 9.3 | 19:53.7 | Reviewer: puck correctly boxed on Kapla's stick. |
| 9.4 | 19:53.6 | Reviewer: three puck candidates, two on/near Kapla's stick and one false candidate near HCD #93's stick; **highest confidence on Kapla's stick**. Exact candidate-level decisions pending. |
| 9.4–11.7 | 19:53.6–19:51.3 | Reviewer: Kapla carries puck up **southern boards**; occasional false puck candidates. Not all sampled detections individually verified. |
| 11.7 | 19:51.3 | Reviewer: Kapla **dumps puck from the center red line** into offensive zone. **Not a pass**; earlier opposing-blue-line location was corrected. |

## Passing-event assessment

| Candidate event | Current interpretation | Limitation |
|---|---|---|
| FRI #3 Kapla → FRI #27 | Human-observed completed pass; three verified in-transit puck boxes (5.3–5.5s) | Independently confirm #27 identity; no detector box at reception 5.6s. |
| FRI #27 → FRI #22 Bertschy | Human-observed completed pass with verified puck on Bertschy's stick at 7.1–7.3s | #27 identity pending; 6.9 candidate and exact release/reception transition uncertain. |
| FRI #22 Bertschy → FRI #3 Kapla | **Inferred completed pass**, supported by puck trajectory and Kapla's later reappearance with puck | Kapla's actual reception is offscreen; intervening touches cannot be ruled out. |
| FRI #3 Kapla → offensive zone | **Dump-in**, not a player-to-player passing-network edge | From center red line at ~11.7s. |

## Findings and cautions

1. HockeyAI can detect a puck in transit away from players (5.3–5.5s), and on a stick (7.1–7.3s).
2. False puck candidates repeatedly occur near HCD #93's stick (8.1, 8.3–8.5, 9.4); **nearest-stick association is not a reliable possession rule**.
3. Some frames contain simultaneous correct and incorrect puck candidates; **retain every candidate and its own review status**. High confidence favored the true puck in the reviewed 8.3–8.5 and 9.4 cases, but this is not a general rule.
4. No detection at 5.6 and 7.0 does not invalidate human-observed reception or pass continuity.
5. Camera panning means image-space motion is not automatically rink-space puck motion.
6. Player leaving frame is **not** a shift end. Bertschy's first-period shift reconstruction remains the next primary project task.
7. Puck candidate verification is not equivalent to automatic pass or possession verification.

## Preservation and next actions

- Preserve this record alongside the **original unmodified** `puck_detections.csv` and original video; don't overwrite frozen model outputs.
- Create a per-detection verification ledger by joining this review to existing candidate rows, preserving multiple candidates per timestamp; resolve candidate IDs for 8.1–9.4 before assigning per-box truth labels.
- Confirm #27's identity from independent video/lineup evidence.
- Continue **Bertschy's G06 P1 appearance/shift reconstruction**: visible intervals, offscreen gaps, confirmed substitution boundaries, TOI constraints. Do not equate camera visibility with on-ice status.
- Only then expand puck-event review to other Bertschy shifts; build qualified passing-network edges and a FiftyOne review demonstration.

## Existing project assets (Mac repository)

- `scripts/possession/g06_p1_bertschy_puck_pilot_v1.py` — reproducible isolated pilot (committed/pushed in `d9941c1`).
- `docs/possession/G06P1_Bertschy_Puck_Temporal_Evidence.md` — earlier 7.1–7.3 findings (committed/pushed in `d9941c1`).
- `local_artifacts/possession_probe_G06_P1_Bertschy_opening_10fps_v1/puck_detections.csv` — original candidate observations; 100 frames, 69 puck candidates over film 3.0–12.9s.
- `local_artifacts/capstone/G06_P1_FRI22_activity_evidence_v1/bertschy_300_verified_clip_frame_records.csv` — human-reviewed Bertschy opening track.
- FiftyOne local dataset `swiss_nl_g06_p1_bertschy_puck_visual_review_v1` — 100 image samples, human-verified Bertschy boxes and unverified model candidates; **tonight's review labels are not yet written into the dataset**.

**Provenance:** All event observations and detection adjudications in this document are the researcher's statements during the 2026-12-04 session, not a new independent image-by-image inspection by the assistant. Numeric detector coordinates/confidences are copied from the user's printed CSV output. Preserve uncertainties rather than upgrading them to verified events without further evidence.
