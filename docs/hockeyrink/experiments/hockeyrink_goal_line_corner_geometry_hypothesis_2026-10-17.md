# HockeyRink goal-line / rounded-corner discrepancy — research checkpoint

**Recorded:** 2026-10-17  
**Project:** NHL Puck Tracking & Passing Networks  
**Status:** Investigative hypothesis; **no source annotations, project dictionary coordinates, or historical homographies were changed by these tests**.

## Research question

Could a systematic **physical rink-coordinate assumption** (placing goal-line / board intersections at the full rink half-width, `Y = ±15 m`) account for some large reprojection residuals previously attributed to possible **occlusion, misplacement, or incorrect landmark identity**?

The user recalled that in an earlier **eastern-end** overlay, the yellow residual connector near **KP-48** appeared to touch a player's red helmet and extend toward the boards. That visual recollection is important evidence to revisit, **not a verified geometric diagnosis**. In our OpenCV overlay, the yellow segment joins an original annotation (green circle) to a calculated projection (red cross); it does not depict a physical goal line or a puck path.

## Evidence sources — keep experiments distinct

| Evidence | Frame / location | Recorded observation or result | Interpretation limits |
|---|---|---|---|
| Earlier **eastern** spatial-residual experiment | `0016cbde-770d-4d43-88ea-676d2f5f5f48`; `local_artifacts/hockeyrink_test/spatial_residuals/` | KP-48 original reprojection residual **154.831 px** under **historical pre-hash-mark-revision dictionary**. Human review noted its source marker over/near a player's helmet at the east goal-line / north-board intersection. User now recalls the yellow connector extending toward the boards. | Occlusion, physical coordinate mismatch, and extrapolation/model instability could coexist. No eastern rounded-corner perturbation has yet been run. Source KP-48 image location has not been independently approved. |
| **Western** SHL Reference Exercise 2 — original fit | `00be33b8-21ba-42f8-af6a-b47016027da6`; `local_artifacts/hockeyrink_test/reference_set_2/<frame_id>/spatial_residuals_circle_center_v1/` | Original source KP-02 at **(880.46594238, 540.0) px** appears visually plausible at the west goal-line / north-board junction. RANSAC fit to 15 annotated correspondences: **7 inliers, 8 outliers**, threshold **5 px**, mean all **12.541964 px**, mean inliers **1.513946 px**; KP-02 original residual **65.946 px** and marked outlier. | Reprojection residuals describe agreement with a fitted H, not proof of annotation quality or model generalization. |
| Western inlier-hull diagnostic | Same western frame and saved CSV | KP-02's source image position lies **84.725 px outside** the convex hull of the seven accepted annotated image points (negative signed distance). | Shows poor spatial support / extrapolation; does not independently establish cause of its residual. |
| Western **fixed-homography** corner-radius test | Same western frame; existing fitted H held fixed, KP-02 physical point changed only in memory | Reprojection errors decrease from **65.946 px** (Y=15) to **9.390 px** (candidate R=8.5 m). Full table below. | Sensitivity test, **not** a new fit, an independent calibration test, or evidence that the venue's true corner radius is 8.5 m. |

## Proposed physical geometry — conditional model

For an idealized **60 m × 30 m rink**, a goal line **4 m from the end boards**, and an end-board corner represented by a circular quarter-arc of radius `R`, the northern goal-line / curved-board intersection has lateral coordinate

\[
Y(R) = 15 - R + \sqrt{R^2 - (R-4)^2}.
\]

The corresponding southern intersection is `-Y(R)`. Both goal lines remain at `X = ±26 m` under our project convention.

The **current** project dictionary assigns `Y = +15 m` to KP-02 and KP-48 and `Y = -15 m` to KP-07 and KP-53. These values intersect an **imaginary continuation of straight sideboards** rather than the curved boards if the rink obeys the assumed quarter-circle geometry. Actual SHL venue dimensions, corner radii, the treatment of painted-line centers, and the source dataset's landmark semantic definitions still require confirmation. **Do not modify the canonical dictionary yet.**

## Western KP-02 fixed-H experimental record

**Method:** Read saved `homography_matrix.json` for Reference Exercise 2; for each candidate `R` compute `P=[-26, Y(R), 1]`, project with *the same fixed homography*, divide by homogeneous scale, and compare with original annotated location `(880.46594238, 540.0)` pixels. The deltas are **predicted minus annotated** image coordinates: positive `Δu` means rightward on the image, negative `Δv` means upward.

| Physical assumption | KP-02 physical Y (m) | Δu (px) | Δv (px) | Total reprojection error (px) |
|---|---:|---:|---:|---:|
| Original dictionary | +15.000000 | +61.193 | −24.582 | **65.946** |
| Quarter-circle R = 7.00 m | +14.324555 | +33.193 | −14.888 | **36.379** |
| Quarter-circle R = 7.75 m | +14.032330 | +20.911 | −10.635 | **23.460** |
| Quarter-circle R = 8.50 m | +13.711103 | +7.289 | −5.919 | **9.390** |

Relative improvement at R=8.50 m: **56.556 px**, about **85.8%** of the original 65.946 px. The remaining 9.390 px is **above** the 5 px RANSAC threshold, which is itself a model-consensus threshold, not a guarantee of accuracy. Because `H` was fitted using the original dictionary and RANSAC inliers, these results show local sensitivity to assumed KP-02 geometry, not a reliable estimate of the arena's true R.

**Signed components matter:** correcting Y in these candidate projections moves the red cross **left and downward** relative to its original predicted position, approaching the original green annotated marker. This is a precise description of the western image experiment, not of the eastern KP-48 image.

## Competing explanations to retain

1. **Physical dictionary mismatch:** KP-02 / KP-48 may use incorrect lateral coordinates because goal-line / board intersections are on curved boards.
2. **Source annotation ambiguity or occlusion:** An annotation may land on an obstructing player or otherwise be difficult to place; particularly salient for the earlier eastern KP-48 helmet observation.
3. **Homography instability / extrapolation:** The accepted correspondences may not adequately constrain predictions near board intersections; western KP-02 was 84.725 px outside their image convex hull.
4. **Landmark semantics:** The researchers' numbered keypoints may target different painted-feature conventions from the project dictionary. This must be checked against original HockeyRink reference figures, not inferred solely from smaller residuals.

These explanations are **not mutually exclusive**. A visually plausible annotation may disagree with an H that uses imperfect physical geometry; a suspicious annotation may coincide with a genuine physical-coordinate mismatch.

## Next controlled checks (not yet performed)

- **Eastern KP-48 retrospective test:** Inspect the original `0016cbde...` source annotation and overlay at sufficient zoom. Record original green pixel position and projected red cross separately, including whether the yellow connector crosses the helmet. Hold the **historical eastern H** fixed, vary only KP-48's *physical* `Y` using the same corner-radius hypotheses, and tabulate signed `(Δu, Δv)` and total residual. Preserve original image annotation and 154.831-px historical result.
- **Cross-frame geometric replication:** Independently inspect the true goal-line/board intersection in additional SHL frames; compare candidate R sensitivity without changing source annotations.
- **Venue/dataset definition audit:** Verify actual rink size and corner radius or a documented standard applicable to each frame; consult HockeyRink's original numbered landmark definitions. Distinguish IIHF rulebook geometry from author-provided landmark semantics.
- **Model refits:** If warranted, perform *separately saved* alternative fits with each candidate geometry, logging RANSAC mask switches, full residual distribution, and independently reviewed held-out correspondences. **Do not estimate an arena radius solely by minimizing an in-sample residual.**
- **FiftyOne QA:** Add a *new, provisional* issue type such as `physical_coordinate_convention_under_review` and link experiment IDs. Do not overwrite historical audit snapshots or replace an annotation on the basis of these tests.

## Preservation and reproducibility notes

This document records **user-reported terminal outputs**, earlier preserved experimental summaries, and an explicit inference about their relationship. The new rounded-corner test so far was **read-only** and its results were not automatically saved as an experiment CSV by the test command. To reproduce, preserve the western source `.jpg`/`.txt`, the specific saved `homography_matrix.json`, `landmark_residuals.csv`, the revised physical dictionary (with version/commit), and the test code or equivalent procedure. The earlier eastern experiment used **pre-correction dictionary geometry** and must not be silently relabeled as post-correction.

**Decision at this checkpoint:** Retain both the original helmet/annotation concern and the new geometry hypothesis. Neither is presently established as the sole cause of the eastern KP-48 discrepancy. No correction to the source annotation or canonical rink dictionary is approved.
