# G06 geometry-first track reconciliation — V1

**Date:** 2026-11-26 (America/Chicago)
**Status:** Evaluator created and tested on synthetic examples; **NOT yet run on the real G06 Mac output**.
**Objective:** Decide whether spatial/temporal plausibility can improve the usefulness of frozen V2 triplet-loss track-pair proposals. No new model training.

## What it reads

- `local_artifacts/possession_probe_G06_P1_v2/runs/run_20261127T022325Z_a3deec/tracking/track_observations.csv`
- `.../tracking/tracking_metadata.json` in the same run
- `local_artifacts/reid/g06_track_reconciliation_triplet_v1/track_link_candidates_review.csv`

The original tracking file provides frame indices and bounding boxes. The old candidate file provides embedding cosine similarity, on-screen-color suggestions, and candidate pairs. The program does **not** need to reload the neural network, run HockeyAI again, or open G07.

## Output

It creates a **new**, non-overwriting folder: `local_artifacts/reid/g06_track_geometry_rerank_v1/`

- `geometry_reranked_track_pairs.csv`: one row per original candidate pair. Original fields are preserved, with geometry, review-tier, and human-reference columns added.
- `audit_summary.json`: input SHA256 values, tier counts, and limitations.

**No SIHF IDs are assigned or merged.** No data in the original V1 experiment are modified. The known `S000:7 → S000:74` human-verified same-person link is carried as a reference label, not used to *compute* the ranking. `S000:49 → S000:79` is flagged as a possible referee-related non-skater candidate based on the researcher's review; it is **not** independently verified that both tracks belong to the same official.

## Why the new diagnostic differs from the previous one

The V1 list ranked pair candidates mostly by the frozen appearance cosine score, allowing visually similar officials or spatially impossible pairings to rank very high. This V1 *geometry* extension:

1. Keeps the no-overlap requirement from the prior experiment.
2. Calculates bottom-center displacement in original **image pixels**, elapsed time between endpoint observations, displacement normalized by bounding-box diagonal, area/scale ratio, and short-window linear-motion extrapolation residuals.
3. Flags **severe apparent jumps in a very short interval** rather than accepting a high cosine score as a reason to merge.
4. Treats disagreements about team color and possible officials as review issues, not as absolute proofs.
5. Ranks by **review priority tier first**, then cosine similarity within the tier, leaving all pairs and raw scores available to audit.

**Scientific limitation:** Image-pixel displacement includes camera panning and zoom. The motion thresholds (900 and 550 image pixels per second for short gaps) are exploratory screening settings, **not measured skate speeds or calibrated acceptance thresholds**. Linear extrapolations are diagnostics only. The script does not claim physically impossible movement, probability of sameness, tracking identity accuracy, precision/recall, or puck-possession accuracy. A camera cut would require explicit separation and/or rink calibration.

## Run on Mac (one command at a time)

After downloading the package:

```bash
cd ~/Documents/github/nhl-passing-networks && unzip -n ~/Downloads/G06_Geometry_Reconciliation_v1.zip -d . && python scripts/reid/g06_geometry_rerank_v1.py preflight
```

Inspect printed candidate priorities. When ready, **separately** run `python scripts/reid/g06_geometry_rerank_v1.py run` to create a new output folder. The script refuses to overwrite any existing result directory.

## Evaluation plan

- Researcher-verified same-player pair: **`S000:7 → S000:74`**. Team-color suggestion HCD; jersey #6 **tentative**; no confirmed SIHF ID for this pair.
- Negative-control/risk case: **`S000:7 → S000:55`**, prior cosine 0.597279, displacement 674.2 pixels in an approximately 0.167-second *empty* gap. Check whether candidate is correctly flagged as high motion risk. Do not assert they are definitely different physical players until video review.
- Official issue: **`S000:49 → S000:79`**, highest V1 cosine 0.725930, at least one track suspected/observed as a referee. Validate both before treating as a non-player exclusion.
- Stable reference: `S000:6 = FRI #22 Christoph Bertschy, SIHF 150352`, 298/300 observations, reviewer verified no identity switches in reviewed video. This **stable** track is not itself a fragmented-track reconnection example.
- Collect several **confirmed different-player** negative pairs before computing pairwise precision, false-merge rate, recall, or threshold performance. Do not tune and score on the same examples without reporting the limitation.

## File safety and testing

- Implemented with Python standard library only; run under `NHL-FiftyOne-3.12` or another Python 3.12 environment.
- `self-test` passed for near/far motion, reviewer-official flag, and review tiering.
- An end-to-end **synthetic** 300-frame input test passed, including output CSV generation and expected review flags.
- On actual Mac G06 source: **not yet executed**. It has not opened or modified Mac research artifacts, FiftyOne, S3, or G07 in this environment.
