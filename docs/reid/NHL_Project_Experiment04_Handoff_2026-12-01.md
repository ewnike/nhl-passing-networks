# NHL Puck Tracking & Passing Networks — Experiment 04 handoff

**Updated:** 2026-12-01  
**Project:** Swiss National League Finals G06 period 1  
**Purpose:** Start a new Project chat without repeating work or falsely promoting unverified identity predictions to ground truth.  
**Git branch:** `main`, GitHub repository `ewnike/nhl-passing-networks`.

## Current objective

Obtain **persistent identity for one player through a period**, with a controlled, measurable integration of **frozen triplet-loss Re-ID scores** and **hockey-aware soft candidate priors** (nominal line/defense-pair roles and rolling-change context). Re-ID is currently imperfect. Distinguish permanent SIHF identity, transient track UID, camera visibility and on-ice status. **Disappearance from the camera is not an OFF-ICE event.**

**G07 is reserved/withheld for final evaluation: do not inspect its footage or detections during development.**

## Completed experiments and verified checkpoints

| Phase | Outcome | Research artifact | Git milestone |
|---|---|---|---|
| Experiment 01 | Time-aware `T10:0005` identity registry; 153 track observations plus 3 gaps; only 5 human-verified HCD #96 anchor frames (video 126.7–127.1 s); held/unassigned after collision, no fraudulent continuity | `docs/reid/G06_T10_0005_time_aware_identity_observations_v1.csv` | `5d08f33` |
| Experiment 02 | Causal **incoming-player candidate** rankings, 0–89 s history vs 90–150 s G06 evaluated; 12 held-out incoming-player cases; nominal rotation tie-aware Recall@3 = **83.3%**, history-only = **33.3%** | `docs/reid/G06_P1_shift_aware_prior_holdout_v1_summary.json` | `9bb97c8` |
| Experiment 03 | Rolling linemate/pair completion + cyclic only when previous group is pure: mean rank **1.9167**, tie-aware Recall@3 **95.8%**, Recall@5 **100%**, 12 cases. **Exploratory**: Exp02 errors were inspected before designing this rule. Previous on-ice group/change time are **human oracle** inputs, not automatic shift predictions | `docs/reid/G06_P1_rolling_change_linemate_completion_v1_summary.json` | `f3f1651` |
| Experiment 04 collision *bounded audit* | Evidence of track/identity switch around HCD #96 vs FRI blue player; #96 reacquisition on `T10:0059` is human-reported candidate; **quantitative prior+Re-ID accuracy improvement NOT YET TESTED** | `docs/reid/G06_Experiment04_frozen_reid_prior_collision_findings_2026-12-01.md` | `1cd01e8` |

G06 first live play has valid game-clock/video synchronization for elapsed game **0–151 s** (starting MP4 time 3.0 s, first whistle MP4 time 154.0 s). The manual shift log covers first 180 elapsed seconds, but postwhistle video-time mapping is not trivially `video time - 3`. Earlier analysis excluded one incomplete interval 77–78 s, scoring 150 of the 151 first-live seconds.

**Do not equate an oracle-based incoming-player ranker with an automatic identity tracker.** Heuristics are uncalibrated, and small G06 segments are correlated samples.

## HCD #96 / FRI #77 collision — established evidence

- Previously **human verified HCD #96**, SIHF player ID `154648`, at `T10:0005` at 126.7, 126.8, 126.9, 127.0 and 127.1 seconds (source frames 3801, 3804, 3807, 3810, 3813).
- Visual review of annotated existing boxes suggests `T10:0005` becomes associated with a **blue FRI skater** during/after occlusion ~127.6–128.5 s. That skater's #77 jersey was suspected earlier but **is not independently legible/certified** from the two reviewed MP4 clips.
- **Human-reported candidate** `T10:0059` at **128.7 s / frame 3861** is HCD #96; its time-continuous physical linkage to the verified 127.0-s identity anchor has not been independently established or automatically achieved.
- Human contact-sheet identification at 127.6 `T10:0004` = HCD #21; 128.5 `T10:0053` = HCD #36; 129.7 `T10:0070` = HCD #36. The reviewer corrected an initial mistyped #94 to **#96** at the 127.0-s anchor; the original registry anchor is valid.
- At 128.3–128.7 s the two cached boxes co-occur (IoU from **0.266** to **0.123**). Their annotations were already present at **128.3 s**; the perceived late onset of magenta was label/box overlap, not missing data.
- Frozen two-reference collision probe: **204 rows**, 25 transient tracks, 127.6–130.0 s; 35 HCD, 132 FRI, 37 UNKNOWN color hints; **0 independently verified boxes within this score CSV**. A high #96-versus-#77 similarity contrast also picked human-reported **#36**, so high cosine contrast is *not* a verified #96 identification.
- Existing color-conflict **HOLD** correctly protected against assigning a permanent #96 identity along a now-blue continuation.
- Evidence records: `docs/reid/G06_Exp04_96_candidate_human_review_2026-12-01.md` and `docs/reid/G06_Exp04_dual_track_collision_video_review_2026-12-01.md`. Human-review image and two annotated videos live under local `local_artifacts/reid/G06_Exp04_96_candidate_visual_review_v1/` and `local_artifacts/reid/G06_Exp04_spatial_track_overlap_review_v1/` and are not assumed committed.

## Existing frozen-model resources; today's inventory

**Checkpoint exact SHA-256 match:** `local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt` = `e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809`, identical to the 2026-11-27 saved blind-rollout audit. The older `triplet_baseline_v1/best_model.pt` differs (SHA-256 `3bf51ef1a3f69a9e920b90b26a59cc9ec5ba1e592782187d89b9a45fd4de8c47`).

Saved blind rollout:
- `local_artifacts/reid/G06_blind_identity_rollout_v1/audit_summary.json`
- `local_artifacts/reid/G06_blind_identity_rollout_v1/blind_tracklet_candidate_rankings.csv`
- `local_artifacts/reid/G06_blind_identity_rollout_v1/within_track_identity_warning_cues.csv`
- Recorded **308 ranked tracklet-seconds**, **122 tracklets**, **924 crop embeddings**, **1,540 candidate ranking rows**, **134 within-track rank-change alerts**. Five rows per tracklet-second means **top five are retained**, not a complete frozen visual similarity matrix.
- E.g., `T10:0005` at 127 s top contextual candidate HCD #74 despite verified #96 anchor; at 130 s top FRI #77 unverified. `T10:0059` 128–130 s top ranks vary, with HCD #96 only fifth in the 130-s top five. Ranking instability is not itself confirmed wrong-identity count.
- Other local folders `G06_blind_candidate_scoring_v1` and `g06_track_reconciliation_triplet_v1` contained CSVs/JSONs but **no saved full embeddings or complete player-vs-player similarity arrays** at maxdepth 3. The older `g06_track_reconciliation_triplet_v1` uses a **different S000 namespace**: do not conflate with T10.
- A search for `blind_tracklet_candidate_rankings|proposal_rank|n_unverified_candidate_rank_rows` in `scripts/reid` returned **nothing**; a GitHub code search for related terms returned none. A **filename-based find** under `scripts local_artifacts docs` for `*blind*identity*`, `*blind*tracklet*`, `*candidate*ranking*`, `*gallery*embedding*` returned **only the CSV**. **These searches do not establish that source code is lost**: it may have been run interactively, given a generic name, stored in chat history, or outside the searched roots.
- User plans to **ask the original Nov 27 project chat for the exact Python/Terminal code and gallery construction**. Do not rerun all 924 crops or blindly reconstruct methods before that recovery attempt.

## Geometry side-workstream — paused to respect scope and time

The 56-landmark IIHF dictionary is `data/reference/hockeyrink_56_landmarks_iihf.json`. Pretrained `HockeyRink.pt` was used on seven G06 frames (3810, 3825, 3828, 3849, 3855, 3861, 3891). Six mathematical homographies were provisional; frame 3861 at 128.7 s had 17 eligible landmarks, 9 RANSAC inliers, but an **independent visual overlay showed the projected blue and goal lines misaligned**. **Do not use these provisional rink coordinates to gate player identities or infer physical speeds**. The side-workstream is separately planned and frozen:
- `docs/hockeyrink/experiments/G06_Geography_Validation_Experiment_Plan_2026-12-01.md`
- `docs/hockeyrink/experiments/G06_Exp04_frame3861_independent_visual_geometry_audit_2026-12-01.md`
- Local noncommitted results: `local_artifacts/reid/G06_Exp04_56_landmark_geometry_pilot_v1/`.

No further calibration work is needed to continue the original Re-ID integration hypothesis.

## Immediate next action in a new chat

1. **Recover the original Nov 27 blind-rollout scoring code and reference-gallery provenance from the chat where it was executed**. Check whether full per-identity similarity arrays or crop embeddings still exist under generic filenames/other roots, not merely the naming patterns already searched.
2. If recovered, verify hashes, dataset/split provenance, gallery members, and whether candidate crop embeddings can be reused. **Do not repeat the 924-crop rollout**.
3. If full scores are not preserved, design the **smallest frozen-checkpoint inference** needed for **HCD #21, #36, #96** on **independently reviewed G06 boxes**, with reference vs evaluation crops disjoint. Use `reid_pk_batchhard_v2/best_model.pt`, no training.
4. Compare **visual only**, **visual + team**, **visual + causal on-ice/linemate soft prior**, and **hold/abstention**; report actual valid top-k, false assignments, abstentions and evidence provenance. The Experiment 03 prior predicts entrants conditional on *known changes* and **must not** be treated as automatically valid during occlusion. The manually reviewed lineup is an **oracle diagnostic only** unless a genuinely causal on-ice estimator exists. Never leak future evaluated identity labels into priors.
5. Preserve new independent files and a formal result in GitHub before moving to any broader period rollout. **No G07**.

**Operational preferences:** One short, safe Mac Terminal command at a time; prefer read-only audits and versioned `run` outputs; do not overwrite source data or repeat training; distinguish a player detector box, temporary track, human-verified identity, oracle on-ice lineup and camera visibility. Aim for experimentally defensible incremental progress and a deadline-conscious workflow.

## GitHub synchronization and continuity

The user last successfully synchronized the repository to **`7175b9f`** before this handoff (docs on Exp04 collision audit + separate geometry plan). This handoff creates a newer GitHub commit, so on the Mac next run **`git pull --ff-only origin main`** once before proceeding. Before branching the ChatGPT conversation, use the new chat within the same Project and point to **this file** as the resumption record. A branch should retain conversation history, but the **GitHub checkpoint is the durable research source**. No claim of guaranteed indefinite automatic chat memory.

**Methodological boundary:** Experiment 04's bounded *collision audit is complete*, but **a quantitative improvement from prior+Re-ID fusion remains untested**. Do not claim Experiment 04 fully validated.
