# HockeyRink KP-48 — Rounded-Corner Geometry Hypothesis and Evidence

**Research note date:** 2026-10-17  
**Status:** Completed fixed-homography sensitivity test; **no accepted landmark correction**  
**Scope:** Eastern goal-line/northern curved-board intersection (KP-48)  
**Project:** NHL Puck Tracking & Passing Networks

## Question and original observation

Does the project dictionary's physical coordinate `KP-48 = (+26.00, +15.00) m` inaccurately represent the intersection of the **eastern goal line and curved northern boards**, thereby contributing to the large historical homography residual?

The originally annotated KP-48 source image point appears to overlap a player's red helmet in the HockeyRink training frame. This is a **provisional visual observation**: it does not establish the annotation's true physical identity or correct pixel position. The historical residual connector pointed from that annotation toward the old homography projection; the yellow connector is **not the painted goal line**.

- **Source frame ID:** `0016cbde-770d-4d43-88ea-676d2f5f5f48`
- **Original JPG and YOLO annotation:** `local_artifacts/hockeyrink_test/training_sample/<frame_id>.jpg` / `<frame_id>.txt`
- **Historical homography:** `local_artifacts/hockeyrink_test/spatial_residuals/homography_matrix.json`
- **Historical correspondence CSV:** `local_artifacts/hockeyrink_test/spatial_residuals/landmark_residuals.csv`
- **Historical overlay:** `local_artifacts/hockeyrink_test/spatial_residuals/reprojection_overlay.jpg`
- **Historical coordinate basis:** original **pre-16-hashmark-revision** physical dictionary; original fit had 9 correspondences and 5 RANSAC-selected inliers. It is distinct from the post-revision Experiment 3 fits.
- **FiftyOne audit manifest:** `docs/hockeyrink/experiments/results/fiftyone_landmark_audit_v1.json`. KP-48 status revised to `human_flagged_provisional` after review; existing FiftyOne v1 and its S3 snapshot retain the earlier `human_flagged_incorrect` status, while local FiftyOne v1.1 retains `human_flagged_provisional`.

## Rounded-board geometric hypothesis

**Assumptions for sensitivity testing only:** symmetric 60 m × 30 m rink, end boards at `X=+30 m`, goal line at `X=+26 m`, rounded corner as a circular quadrant of radius `R` tangent to the straight side and end boards. The applicable arena radius remains **unknown**.

The northern corner intersection's proposed lateral coordinate is

\[
Y(R) = 15-R+\sqrt{R^2-(R-4)^2}.
\]

Our original `Y=+15 m` is the extended straight-side boundary coordinate and does not model the rounded-board intersection at the goal line. The IIHF rules permit a range of corner radii; this geometric model must not be conflated with an author-confirmed HockeyRink ground-truth coordinate.

### Fixed-homography numerical test (actual Mac terminal output)

Test method: hold the **historical eastern homography H unchanged**; hold the originally annotated image location unchanged; vary *only* the candidate physical Y coordinate of KP-48; project `[26.0, Y(R), 1]` with `H`, divide homogeneous coordinates by `w`, and calculate the Euclidean distance in pixels.

**Original source annotation:** `(u, v) = (1328.37121582, 507.90670776) px`.

| Input case | Physical X (m) | Physical Y (m) | Delta u = prediction - annotation (px) | Delta v (px) | Total reprojection error (px) |
|---|---:|---:|---:|---:|---:|
| Original straight-side assumption | +26.000000 | +15.000000 | -151.139 | -33.609 | 154.830 |
| R = 7.00 m | +26.000000 | +14.324555 | -121.298 | -26.203 | 124.096 |
| R = 7.75 m | +26.000000 | +14.032330 | -108.031 | -22.911 | 110.434 |
| R = 8.50 m | +26.000000 | +13.711103 | -93.190 | -19.228 | **95.153** |

At R = 8.50 m, the residual decreases by **59.677 px (~38.5%)** relative to the original fixed-H projection, but remains far above the original RANSAC 5 px threshold. The predicted image position is approximately `(1235.181, 488.679) px` compared with the source annotation `(1328.371, 507.907) px`.

**Interpretation:** Changing the assumed physical intersection location changes the predicted pixel position in the direction of the original annotation. This demonstrates **sensitivity to geometry** under a held-fixed historical homography; it does **not** show that 8.50 m is the true arena radius, nor does it validate the source image label or guarantee a refitted homography will improve.

## Comparison: western reference KP-02

A **separate** SHL frame `00be33b8-21ba-42f8-af6a-b47016027da6` was used for the western KP-02 fixed-homography test, which held its own (different) fitted H and original annotation fixed.

| Candidate radius | Western KP-02 residual (px) | Eastern KP-48 residual (px) |
|---|---:|---:|
| Original physical Y=15 | 65.946 | 154.830 |
| R=7.00 m | 36.379 | 124.096 |
| R=7.75 m | 23.460 | 110.434 |
| R=8.50 m | 9.390 | 95.153 |

**Caution:** These two fits use different frames and different landmark support, so numerical agreement in direction does not establish a common arena radius or a common cause for all remaining errors. The western KP-02 was measured **84.725 px outside** the convex hull of seven RANSAC inliers, so extrapolation is a possible contributor there.

## Competing explanations still open

1. Physical dictionary uses `Y=+15` for an intersection that in fact lies on curved boards (geometry-definition mismatch).
2. The original KP-48 annotation may be occluded, misplaced, or not at the intended feature (visual/semantic label issue).
3. The historical eastern homography is unstable or extrapolates beyond the reliably supported region (estimator/coverage issue).
4. Actual arena width, corner radius, or painted-line reference convention may differ from our generic assumptions.

These are **not mutually exclusive**. The RANSAC residual cannot identify the correct explanation on its own.

## Evidence quality and preservation boundaries

- Numerical results above are from a **read-only Python calculation on saved H and residual CSV**; no original image, source annotation, original H, or dictionary was edited.
- Earlier AI-generated KP-48 illustrations are **not pixel-exact scientific overlays** and must **not** be used as positional evidence in the report. A pixel-exact OpenCV overlay computed on the original JPG remains a recommended next artifact.
- **No physical coordinate correction has been approved** for KP-48 or the other goal-line/board keypoints KP-02, KP-07, KP-53.
- Any proposal to revise the official dictionary requires venue-specific dimensions or a declared fixed-profile convention, original authors' KP semantics, independent visual verification, and sensitivity/held-out testing.

## Follow-up experiments (not yet completed)

1. Make a pixel-exact OpenCV overlay marking **source annotation**, **original fixed-H prediction**, and **R=8.50 m fixed-H prediction** with precise pixel coordinates; save to a **new** output path.
2. Measure whether original KP-48 is inside or outside the convex hull of the accepted historical correspondences.
3. Record a source-specific IIHF rink profile and identify actual arena corner radius if possible.
4. Using separate result directories, refit homographies under candidate corner radii without changing original labels. Evaluate all correspondences and independently reviewed held-out landmarks; do not infer the radius solely by minimizing fit error.
5. After identity and geometry review, decide explicitly whether to retain the existing dictionary, add radius-dependent profiles, or propose a verified coordinate revision.

## References

- User-provided experiment console output from 2026-10-17; original SHL source JPG/YOLO annotation and saved historical CSV and H paths above.
- **IIHF Official Rule Book 2024/25, Appendix VI**, goal-crease and goalkeeper-restricted-area diagram, p. 218 (user-shared screenshot): https://blob.iihf.com/iihf-media/iihfmvc/media/contentimages/4_sport/officiating/rule_book/24_25/2024_iihf_rulebook_24052024_v1.pdf
- `docs/hockeyrink/hockeyrink_keypoints.md` (project physical dictionary; geometry is **project-derived**, not confirmed author-intended targets).
- `docs/hockeyrink/experiments/hockeyrink_goal_line_corner_geometry_hypothesis_2026-10-17.md` (related prior hypothesis note, if present locally).
