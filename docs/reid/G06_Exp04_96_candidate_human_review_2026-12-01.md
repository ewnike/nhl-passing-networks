# G06 Experiment 04 — Human Visual Candidate Review (2026-12-01)

**Scope:** G06, period 1; video time 127.0–129.7 seconds; frozen Re-ID candidate review following the HCD #96 / FRI #77 collision.

**Evidence origin:** User examined the five-panel contact sheet generated from the original `G06_P1_normalized_v1.mp4` (1920×1080, 30 fps) using original tracking boxes and then explicitly corrected an initial typing error: **127.0 seconds is HCD #96, NOT #94**. Do not treat #94 as an observation.

## Human-reported review of annotated boxes

| Label | Video time | Source frame | Track UID | Reported identity | Scene-position notes | Evidence status |
|---|---:|---:|---|---|---|---|
| ANCHOR | 127.0 s | 3810 | T10:0005 | **HCD #96** | Green detection box | **Previously human-verified anchor; reconfirmed/corrected by reviewer** |
| A | 127.6 s | 3828 | T10:0004 | HCD #21 | Opposite/south side of ice at eastern blue line | Human visual identification of isolated frame; original model box not individually reverified through motion |
| B | 128.5 s | 3855 | T10:0053 | HCD #36 | Near goal line, north of east end-zone net | Human visual identification of isolated frame; motion review pending |
| C | 128.7 s | 3861 | T10:0059 | **HCD #96** | Northeast mid-half boards | **Human-reported candidate reacquisition of #96; continuity from verified anchor not yet demonstrated** |
| D | 129.7 s | 3891 | T10:0070 | HCD #36 | Below goal line, south of net | Human visual identification of isolated frame; motion review pending |

## Source artifacts and evidence

- Original period video (local, not committed): `local_artifacts/flohockey/swiss_nl_2026_finals/G06/reconstructed_periods/G06_P1_normalized_v1.mp4`
- Cached track observations: `local_artifacts/reid/G06_P1_cached_player_tracklets_v1/track_observations.csv`
- Contact sheet (local, not committed): `local_artifacts/reid/G06_Exp04_96_candidate_visual_review_v1/00_contact_sheet_ANCHOR_then_candidates_A_to_D.jpg`
- Contact-sheet generating script on reviewer's Mac: `scripts/reid/g06_exp04_candidate_visual_review_v1.py` (repository inclusion to be checked separately)
- Previously preserved anchor registry: `docs/reid/G06_T10_0005_time_aware_identity_observations_v1.csv`
- Cached frozen-triplet scores (local, not committed): `local_artifacts/reid/G06_T10_0005_frozen_triplet_probe_v1/all_candidate_triplet_scores.csv`
- Candidate #96-vs-#77 contrasts: A **+0.37788**, B approx **+0.381**, C approx **+0.403**, D approx **+0.414**; scores are cosine contrasts, **not** calibrated probabilities or verified identities.

## Interpretation, restrictions, and next review

1. The **127.0 s HCD #96 anchor remains valid**. The reviewer's earlier phrase “HCD #94” was explicitly corrected to **HCD #96**; no registry correction is needed.
2. Track **T10:0059 at 128.7 s** is the most important **human-identified #96 reacquisition candidate**, not yet an independently established time-continuous identity link.
3. At least two high-contrast #96 candidates (B and D) were visually identified as **HCD #36**. Therefore high contrast alone is insufficient for #96 assignment.
4. The 204-row frozen-score audit included **zero human-verified boxes** *within that score file*. This does not negate the separately documented 127.0 s anchor.
5. Keep original tracker associations, color-hold decisions, source data, and registry intact. Do not infer leaving the ice from disappearance on camera; manually reviewed on-ice intervals are oracle ground truth, not online detections.
6. **Next experiment:** examine continuous 30-fps video motion 127.0–128.7 s around occlusion, with emphasis on #96 vs #36 and FRI #77. Do not certify automated track stitching or triplet-loss recovery solely from isolated frames. Do not access G07.

**Recording status:** This file preserves the user's observations and the corrected anchor. It is a human-review record, not a claim that an automatic Re-ID system successfully reacquired #96.
