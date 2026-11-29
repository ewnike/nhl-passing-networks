# HockeyRink — Proposed Goalie-Crease Landmark Coordinates

**Research status:** Proposed geometry revision; **not applied to the canonical landmark dictionary**  
**Prepared:** 2026-10-17  
**Primary source:** *IIHF Official Rule Book 2024/25*, Appendix VI, p. 218, “Goal Crease and Goalkeeper’s Restricted Area” (Rules 1.7 and 1.8), using the dimensioned figure supplied during the research review.  
**Additional comparison:** Swedish rulebook goal-crease diagram shared by the project researcher; HockeyRink paper, Figure 2 (numbered landmark schematic).

## Purpose

Record a reproducible, source-based **proposal** for eight HockeyRink goalie-crease landmark coordinates. This document preserves the existing dictionary coordinates and candidate replacements separately so that subsequent homography sensitivity experiments do not silently change historical results.

## Coordinate convention

- Rink profile: project IIHF-style **60 m × 30 m** rectangle with rounded corners.
- Origin: center-ice faceoff spot, `(X, Y) = (0, 0)`.
- Longitudinal **X** increases from west (`−30 m`) to east (`+30 m`).
- Lateral **Y** increases from south (`−15 m`) to north (`+15 m`).
- Western goal line: `X = −26.00 m`; eastern goal line: `X = +26.00 m`.
- All coordinates in the table below are in **meters**.

## Proposed revisions — eight landmarks

| KP | Physical landmark interpretation | Current X (m) | Current Y (m) | **Proposed X (m)** | **Proposed Y (m)** |
|---|---|---:|---:|---:|---:|
| **04** | West goal line — northern crease-boundary intersection | −26.000 | +1.220 | **−26.000** | **+1.225** |
| **05** | West goal line — southern crease-boundary intersection | −26.000 | −1.220 | **−26.000** | **−1.225** |
| **08** | West crease — northern straight-side / curved-boundary transition | −24.630 | +1.220 | **−24.780** | **+1.225** |
| **09** | West crease — southern straight-side / curved-boundary transition | −24.630 | −1.220 | **−24.780** | **−1.225** |
| **46** | East crease — northern straight-side / curved-boundary transition | +24.630 | +1.220 | **+24.780** | **+1.225** |
| **47** | East crease — southern straight-side / curved-boundary transition | +24.630 | −1.220 | **+24.780** | **−1.225** |
| **50** | East goal line — northern crease-boundary intersection | +26.000 | +1.220 | **+26.000** | **+1.225** |
| **51** | East goal line — southern crease-boundary intersection | +26.000 | −1.220 | **+26.000** | **−1.225** |

## Source dimensions and proposed derivation

The supplied IIHF 2024/25 Appendix VI figure labels:

- **245 cm** outer crease width at the goal line.
- **122 cm** nominal straight-side depth from the goal line to the illustrated transition/hash-mark level.
- **183 cm** nominal curved crease radius.
- **183 cm** goal opening width, with goalposts approximately **91.5 cm** to either side of the centerline.
- **5 cm** painted red line width.

**Lateral half-width**, assuming the 245 cm dimension refers to the chosen coordinate target at the crease boundary:

\[
Y_{\text{north/south}}=\pm \frac{2.45}{2}=\pm 1.225\ \text{m}.
\]

**Western straight-side transition**, interpreting the marked 122 cm dimension as the goal-line-to-target longitudinal distance:

\[
X_{\text{west transition}}=-26.00+1.22=-24.78\ \text{m}.
\]

**Eastern straight-side transition** by reflection about center ice:

\[
X_{\text{east transition}}=+26.00-1.22=+24.78\ \text{m}.
\]

These yield the proposed coordinates in the table. **They are not an applied change or an independently validated interpretation of the HockeyRink training labels.**

## Important interpretation and validation limits

1. **Goalposts are not the target in this proposal.** Goalpost lateral offsets (approximately `±0.915 m`) differ from the outer crease-boundary offsets (`±1.225 m`). HockeyRink's numbered Figure 2 must govern which feature each KP denotes.
2. **The 122 cm dimension requires target confirmation.** The proposal interprets it as the straight-side extent to the specific KP-08/KP-09/KP-46/KP-47 transition point. A separate idealized circle calculation using a 1.83 m radius and `|Y| = 1.225 m` gives a longitudinal offset of approximately `1.36 m`, not `1.22 m`. This discrepancy should **not** be resolved by silently changing the geometry; it may involve the detailed crease shape, line widths, or exactly which point is dimensioned.
3. **Painted-line reference is unresolved.** Verify whether the source dimensions and annotations target stripe centers, inner edges, outer edges, or visible paint intersections before accepting millimeter-level coordinates.
4. **Do not conflate geometry with annotation correctness.** A lower reprojection residual after a coordinate adjustment is sensitivity evidence, not independent proof that a keypoint definition or source annotation is correct.
5. **Historical analyses must stay historical.** Do not overwrite prior results, source YOLO `.txt` files, or the current `docs/hockeyrink/hockeyrink_keypoints.md` during exploratory tests.

## Proposed controlled validation

1. Verify the eight keypoint targets against HockeyRink Figure 2 and enlarged original SHL frames, especially the potential goalpost-versus-crease ambiguity.
2. Compare three geometry configurations on the **same frames**: current dictionary, revised lateral Y only, and revised lateral Y plus proposed longitudinal X for the four transition KPs.
3. Keep each configuration's homography fit, RANSAC mask, reprojection CSV, overlay, and experiment summary in its **own output directory**.
4. Compare fitting residuals, inlier membership, spatial support, and **independently visually verified held-out landmarks**. Do not select a convention solely because it minimizes training/fitting error.
5. Record reviewer decisions and a separate geometry-version identifier. Only after evidence review should an explicit dictionary change be proposed for Git.

**Done when:** Each KP's intended feature and measurement convention are confirmed, results for competing coordinate hypotheses are reproducible, and the acceptance/rejection decision is documented with its source and limitations.

## Related project evidence

- `docs/hockeyrink/hockeyrink_keypoints.md` — current canonical 56-landmark project dictionary.
- `docs/hockeyrink/experiments/hockeyrink_goal_crease_coordinate_audit_plan_2026-10-17.md` — source comparison and crease review plan.
- `docs/hockeyrink/experiments/hockeyrink_kp48_corner_geometry_evidence_2026-10-17.md` — separate rounded-board / goal-line intersection sensitivity investigation; **not** a crease-coordinate validation.

