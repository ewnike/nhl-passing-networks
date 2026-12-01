# G06 HockeyRink Geometry Validation — Separate Experiment Plan

**Created:** 2026-12-01  
**Status:** Written plan, **not** approved physical-coordinate calibration; no additional inference requested by this plan.  
**Purpose:** Separate calibration-reliability research from Experiment 04 frozen Re-ID/shift-prior integration so the primary identity research stays on schedule.

## Context and starting evidence

- IIHF physical dictionary: `data/reference/hockeyrink_56_landmarks_iihf.json` (56 landmarks; 60 m × 30 m; center-ice origin; east-positive X, north-positive Y).
- Existing G01 methods: `scripts/hockeyrink/evaluate_g01_dense_homographies.py` and earlier documented G01 experiments. G01 homography **matrices are not transferable** to G06.
- G06 seven-frame pilot already completed, saved *locally* at `local_artifacts/reid/G06_Exp04_56_landmark_geometry_pilot_v1/` with raw predictions, provisional homography matrices, frame statistics, candidate footpoints and seven overlays.
- G06 selected source frames: **3810, 3825, 3828, 3849, 3855, 3861, 3891**; only frame 3810 lacked the pilot's provisional inlier threshold. No automatic player identities assigned.
- Source evaluation result for frame **3861 / 128.7 s**: **17 eligible keypoints**, **9 RANSAC inliers**, 8 outliers, mean fitting residual 1.3332 pixels, leave-one-out maximum 8.2327 pixels, inlier world hull area 93.563 m². **Qualitative visual inspection found projected blue and goal lines misaligned** with painted ice. Fit residuals are *not* independent geometric accuracy.
- Complete frame 3861 correspondence audit:

| ID | RANSAC | Model reference landmark | Predicted x,y (pixels) |
|---:|---|---|---|
| 36 | inlier | eastern_end_zone_north_o_fo_hash_mark_north | 630.7,427.6 |
| 37 | inlier | eastern_end_zone_north_o_fo_hash_mark_south | 935.1,561.9 |
| 38 | inlier | eastern_end_zone_south_o_fo_hash_mark_north | 1165.5,659.0 |
| 39 | outlier | eastern_end_zone_south_o_fo_hash_mark_south | 1780.2,941.6 |
| 40 | inlier | eastern_end_zone_fo_dot_north | 821.4,483.1 |
| 41 | outlier | eastern_end_zone_fo_dot_south | 1496.1,767.3 |
| 42 | outlier | eastern_end_zone_north_d_fo_hash_mark_north | 724.2,418.6 |
| 43 | inlier | eastern_end_zone_north_d_fo_hash_mark_south | 1042.7,543.4 |
| 44 | inlier | eastern_end_zone_south_d_fo_hash_mark_north | 1277.3,638.5 |
| 46 | inlier | east_top_of_goalie_crease_north | 1310.4,530.6 |
| 47 | outlier | east_top_of_goalie_crease_south | 1431.3,576.5 |
| 48 | outlier | east_goal_line_north_board_intersection | 919.5,366.7 |
| 49 | outlier | east_trapezoid_line_north_goal_line_intersection | 1283.9,488.4 |
| 50 | outlier | east_goalie_crease_line_north_goal_line_intersection | 1397.7,523.4 |
| 51 | inlier | east_goalie_crease_line_south_goal_line_intersection | 1502.0,555.5 |
| 52 | outlier | east_trapezoid_line_south_goal_line_intersection | 1641.5,599.3 |
| 54 | inlier | east_trapezoid_line_north_board_intersection | 1449.0,441.8 |

Note: `inlier` means agreement with a RANSAC-fitted transformation, **not** that the correspondence is independently verified. The user's observation that a projected blue line appears to 'float above the ice' is a qualitative description of misregistration, not measured physical height.

## Experiment G-00 — Freeze and inventory (no new neural inference)

**Goal:** Reconcile all 7 diagnostic records with their source frames, 56-point reference mapping and generated overlays. Preserve source SHA-256 and outputs. Confirm frame/time, FPS, physical axes, goal/blue-line coordinate identities, transform direction, keypoint semantics, and saved warning flags.

**Pass criteria:** Provenance complete, no unseen overwrites, all seven original frames and corresponding predictions accounted for. **No identity gating**.

## Experiment G-01 — Independent landmark-and-painted-line truth

**Goal:** On frame 3861 and 2 neighboring frames, manually mark actual painted blue-line and goal-line endpoints/intersections **on the ice**, not raised boards or glass; preserve reviewed pixel coordinates. Include several faceoff/crease landmarks. Maintain separate landmarks for fitting versus independently held-out painted features.

**Metric:** Independent pixel distance of projected points/line samples to annotated painted ice; display systematic offset, variance by region and annotation uncertainty. Do not fabricate a 'pixel error' from RANSAC inlier residuals.

**Controls:** At least two reviewers or repeat annotation on a subset if feasible; ambiguous points explicitly marked unknown. Distinguish boards-base projection from points above ice.

## Experiment G-02 — Correspondence and homography fault isolation

**Goal:** Test 56-keypoint index/semantic mapping, units, east/west and north/south orientation, camera frame orientation, physical rink specification, fit conditioning, and spatial distribution. Fit alternate valid subsets and leave-out controls. Reject any model-only coordinate agreement that worsens independently labeled painted-line alignment.

**Pass criteria:** Better **held-out painted-line** residuals than baseline, physically plausible overlay throughout visible ice; explicit uncertainty. Failure remains valid outcome. Do **not** manually shift projected lines as a substitute for fixing the mapping.

## Experiment G-03 — Temporal camera-motion robustness

**Goal:** Apply corrected approach to independently checked neighboring G06 frames and a camera-pan sequence. Detect cuts/replays where applicable. Test stability of known static rink markings through image sequence, accounting for camera zoom/pan.

**Metrics:** Held-out painting residual versus time, camera-change stability, landmark coverage, failure/abstention rate. Calibration should be frame-aware; carry a transform only through validated view-continuity assumptions.

## Experiment G-04 — Player footpoint and geographic uncertainty

**Goal:** Using *already existing* G06 cached detection boxes, compare bottom-center footpoint proxy with human-visible skate contact points (especially occluded/partly cropped players); propagate pixel and homography uncertainty into physical coordinate intervals.

**Metrics:** Held-out skate-contact/footpoint errors where annotated, uncertainty coverage; no inferred physical 'speed' when calibration is failed or view discontinuous.

## Experiment G-05 — Geometry-based identity association gate (after validation only)

**Goal:** On independently reviewed collision and non-collision examples, compare un-gated association candidates, pixel-only motion review, and rink-coordinate+uncertainty soft/hold gates. Do not score on the examples used for tuning thresholds without labeling them exploratory. Handle overlapping boxes, partial occlusion, camera cut, and ambiguous shoe contact.

**Metrics:** Wrong identity joins, true joins retained, abstention/review count, false-rejection rate, coverage and error by camera view; preserve valid detections even when identity association is held. **G07 remains untouched** until any reserved evaluation is separately authorized under a locked protocol.

## Stop/go rules and integration

- **STOP** geographic identity gating if independent painted-line checks fail, projected positions leave plausible ice due to calibration, camera view changes without recalibration, or model correspondence semantics remain uncertain.
- **GO** only after independent geographic accuracy measurements, uncertainty estimates, and temporal stability checks are explicitly recorded.
- All scores are evidence, not calibrated probabilities unless separately validated.
- Never equate camera visibility with on-ice status.
- Never rewrite previously preserved raw observations or frozen Re-ID outputs; version new experiment artifacts.
- Coordinate any future deployment with the separate G06 Experiment 04 frozen-Re-ID fusion benchmark, rather than silently changing that experiment's methods.

## Companion records

- `docs/reid/G06_Experiment04_frozen_reid_prior_collision_findings_2026-12-01.md`
- `docs/hockeyrink/experiments/G06_Exp04_frame3861_independent_visual_geometry_audit_2026-12-01.md`
- `docs/reid/G06_Exp04_dual_track_collision_video_review_2026-12-01.md`

**Scientific status:** The geography workstream is planned, not validated and not a substitute for identity experiments.
