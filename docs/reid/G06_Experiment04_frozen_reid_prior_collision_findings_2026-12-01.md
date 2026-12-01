# G06 Experiment 04 — Frozen Re-ID + hockey-prior integration: bounded evidence report

**Date:** 2026-12-01  
**Research status:** **Bounded collision feasibility audit complete. Quantitative multi-identity prior+Re-ID fusion NOT demonstrated.** Do not relabel this a successful accuracy experiment.  
**Scope:** G06 period 1, verified opening live-play sequence and collision around video 127.0–130.0 s. G07 reserved and untouched.

## 1. Original question and boundaries

Can human-supplied line/defense-pair context and shift-aware, rolling-change candidate priors improve identity ranking from the **existing frozen triplet-loss Re-ID model**, without assuming that a tracked box retains a single permanent identity?

Experiments 02 and 03 evaluated **incoming skater ranking conditional on a known change**. Experiment 04 explores **identity continuity during occlusion**. They are related but are **not the same prediction task**. No inference that a player left the ice from disappearing from a camera frame is permitted.

## 2. Preserved inputs and previous baseline

- Experiment 01: `docs/reid/G06_T10_0005_time_aware_identity_observations_v1.csv`; 153 original observations + 3 explicit gaps; **five verified #96 anchor observations at 126.7–127.1 s**, other identity assignments held/unassigned.
- Experiment 02: `docs/reid/G06_P1_shift_aware_prior_holdout_v1_summary.json`; split elapsed 0–89 s training vs 90–150 s held out; **12 incoming-player cases**. Nominal cyclic Recall@3 **83.33%**, mean rank **2.375**; history-only Recall@3 **33.33%**.
- Experiment 03: `docs/reid/G06_P1_rolling_change_linemate_completion_v1_summary.json`; same 12 previously examined cases. Completion + cyclic when prior unit pure: **mean rank 1.9167, tie-adjusted Recall@3 95.83%, Recall@5 100%**. **Exploratory, not independent validation**: Experiment 02 holdout errors were inspected before heuristic design. Previous lineup and exact change time are human **ORACLE** inputs. No players are hard-excluded.
- Original frozen two-reference collision probe, local: `local_artifacts/reid/G06_T10_0005_frozen_triplet_probe_v1/all_candidate_triplet_scores.csv`.

## 3. Experiment 04 evidence collected

### Frozen-score audit

- **204** candidate detection rows across **25** cached temporary track UIDs in video **127.6–130.0 s**.
- Team-color hints: **35 HCD**, **132 FRI**, **37 UNKNOWN**.
- In that score CSV, human-verified column: **204 NO**. Separately preserved #96 anchors at **126.7–127.1 s** are not invalidated.
- Scores are cosine similarities to a five-frame human #96 anchor and four FRI #77 reference crops, plus their difference. They are **not calibrated player-ID probabilities**. The #77 reference crops are self-referential relative to some probe detections, so those scores are not independently assessed #77 accuracy.

### Human reviewed candidates

See `docs/reid/G06_Exp04_96_candidate_human_review_2026-12-01.md`.

| Video | Track | Human-reported visual identity | Approx #96 minus #77 cosine contrast |
|---|---|---|---:|
| 127.0s | T10:0005 | **HCD #96**, previously verified anchor | Not in 127.6–130.0s probe |
| 127.6s | T10:0004 | HCD #21 | +0.378 |
| 128.5s | T10:0053 | HCD #36 | +0.381 |
| 128.7s | T10:0059 | **HCD #96**, candidate reacquisition | +0.403 |
| 129.7s | T10:0070 | HCD #36 | +0.414 |

The 129.7 s candidate has a **higher** #96 contrast than the human-reported #96 candidate, yet is human-reported **#36**. Therefore the two-reference frozen contrast **cannot safely distinguish #96 from same-team #36** by ranking alone. Human labels beyond the original anchor are contact-sheet visual observations; exact time-continuous identity assignment is still not validated.

### Continuous annotated-video review

See `docs/reid/G06_Exp04_dual_track_collision_video_review_2026-12-01.md`.

- Original verified yellow HCD #96 at `T10:0005`, 127.0 s.
- Yellow/blue overlap near 127.6–128.0 s; after the collision `T10:0005` follows a **blue FRI skater**, not the original yellow skater. The blue player's jersey number cannot be independently read from these videos.
- Magenta `T10:0059` follows a yellow HCD skater while cyan `T10:0005` follows blue by the late frames. **128.3 s** already contains both cached observations and both annotations; earlier perceived late magenta onset was annotation overlap, not missing data.
- Simultaneous bounding-box IoU decreases **0.266 at 128.3 s → 0.123 at 128.7 s**. This suggests separating detections, not verified identity continuity.
- **No automatic successful reacquisition or persistent-track stitch has been demonstrated.** The earlier color-conflict HOLD appropriately prevented propagating the original #96 label through the conflicting track.

### On-ice prior versus individual identity

At this collision, the manually reviewed live on-ice lineup allows **HCD #21, #36 and #96** as forwards. Thus a **correct HCD presence prior** keeps **all three** plausible; it cannot by itself distinguish the three detections. Experiment 03's incoming-player heuristic is conditional on a *known substitution*; do **not** automatically apply it as a score multiplier during this occlusion. A defensible fusion benchmark needs **per-identity frozen appearance comparisons covering the competing HCD identities** and identity-labeled evaluation observations. The existing #96-vs-#77 contrast is not that full matrix.

## 4. Side investigation — spatial geography (paused)

G06-specific HockeyRink inference produced **six provisional mathematical fits among seven sampled frames** (127.0, 127.5, 127.6, 128.3, 128.5, 128.7, 129.7 s). At **128.7 s / frame 3861**, 17 eligible 56-dictionary keypoints yielded **9 RANSAC inliers** but an independently inspected projected blue/goal-line overlay was visibly misaligned. Therefore the provisional image-to-rink positions **must not gate identities or imply physical speed**. This is recorded separately and scoped into a future research plan.

## 5. Results and formal decision

| Claim | Evidence verdict |
|---|---|
| Frozen Re-ID similarity can rank candidate boxes | **Yes**, within this limited two-reference probe |
| A top #96 cosine contrast identifies #96 | **No**, human-reviewed #36 examples contradict this |
| Color conflict appropriately triggers hold | **Yes**, observed in saved prior gate/registry |
| A temporary track UID is a persistent player ID | **No**, track-color switch observed |
| Human-reviewed #96 may have been reacquired at T10:0059 | **Supported candidate**; not automated or independently continuity-certified |
| On-ice line priors alone choose among #21, #36, #96 | **No**, all three were recorded on ice |
| Combining Experiment 03 heuristic + frozen model improved player-ID accuracy | **NOT TESTED / NOT DEMONSTRATED** with available all-identity scores and ground truth |
| Provisional G06 rink geography may reject track joins | **No**, physical accuracy not validated |

**Experiment 04 bounded phase closes as a feasibility and failure-mode audit; the original quantitative fusion hypothesis remains open.** There is no justifiable combined-model accuracy percentage from these outputs, and none should be invented.

## 6. Specific deferred fusion test (do not expand now)

A separately versioned, deliberately bounded test can later:
1. Build frozen embedding references for **all candidate HCD identities relevant to the collision** (at minimum #21, #36, #96), without retraining and without mixing evaluation crops into references.
2. Select an independently reviewed test sample and blind any choice of fusion weights to its identity outcomes; preserve the human lineup as *oracle sensitivity only*.
3. Compare appearance-only, appearance+team, appearance+causal line-presence prior, and appearance+soft abstain/hold; measure top-k, wrong-identity rate, abstentions, and candidate exclusion, with explicit provenance.
4. Use current scene motion and track-color conflicts as independent temporal consistency signals, not camera-visibility OFF-ice evidence.
5. Keep G07 unopened for this development stage. Any later reserved-test use requires an explicitly locked evaluation protocol.

## 7. Source and integrity

- The reviewed video and score CSV are local artifacts on the Mac, not assumed committed. Prior research notes, Exp01–03 results, and original scripts remain unchanged.
- This report is a documentation checkpoint, not a new model run, model training, video alteration, new identity assignment, or modification of G07.
