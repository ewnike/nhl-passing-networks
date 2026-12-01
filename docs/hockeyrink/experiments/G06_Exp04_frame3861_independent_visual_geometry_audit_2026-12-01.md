# G06 Experiment 04 — 128.7s independent visual rink-projection audit (2026-12-01)

**Status:** **FAIL for physical-coordinate identity gating; provisional homography retained for research only.** This is a qualitative single-frame review, not a measured metric.

## Source and scope
- User-supplied image: `local_artifacts/reid/G06_Exp04_56_landmark_geometry_pilot_v1/frame_003861_geographic_overlay_UNVALIDATED.jpg` (also uploaded in the project conversation).
- Source video: G06 period 1, **128.7s**, frame **3861**, 1920×1080 at 30 FPS.
- Script: `scripts/hockeyrink/g06_exp04_56landmark_spatial_pilot_v1.py` (runs pretrained `HockeyRink.pt`).
- Dictionary: `data/reference/hockeyrink_56_landmarks_iihf.json`, 56 IIHF coordinate landmarks.
- Recorded inference: **17 eligible keypoints, nine RANSAC inliers**; script status `PROVISIONAL_NEEDS_INDEPENDENT_PAINTED_LINE_VALIDATION`.
- Script overlay conventions: colored projected horizontal-at-rink-X lines include rink **GOAL_W x=-26m**, **BLUE_W x=-7.65m**, **CENTER x=0**, **BLUE_E x=+7.65m**, **GOAL_E x=+26m**; green dots depict the high-confidence predicted landmarks; cyan/magenta rectangles are **previously cached** skater detections, not new identity assignments.

## Independent visual observations

1. **Projected blue line visibly displaced from painted blue marking** in the lower-left frame region. Both generally run diagonally, but do not coincide.
2. **Projected eastern goal line (red) visibly disagrees with painted ice/goal geometry**, cutting diagonally across the area of the players and goalmouth rather than convincingly tracking the painted goal line.
3. Multiple predicted green points are distributed across rink graphics and ice; **RANSAC consensus is not an independent landmark-position accuracy metric**.
4. Both `T10:0005` and `T10:0059` boxes remain visible near the upper-left boards. Their box-bottom footpoint proxies may also be biased by occlusion and perspective; visual geometry does not independently verify #96 through the collision.

**Interpretation:** The 128.7s fit is mathematically viable but **not validated for physical accuracy**. Even with nine inliers, it is presently unsafe to calculate or gate identities using reported rink coordinates, speeds or distances. **No measured residuals to manually annotated painted lines were computed**, so do not invent pixel or meter error magnitudes.

## Decision

- **HOLD** any downstream G06 geography-based hard identity/track rejection gates.
- Retain the seven-frame pilot outputs, point predictions, original tracking data and raw images. Do not discard skater boxes or modify the time-aware identity registry.
- Use existing team-color, frame-synchronous overlap, and short-term pixel continuity as **review signals**, not as proof of permanent identity.
- Next read-only diagnostic: inspect `01_per_frame_calibration_diagnostics.csv`; then evaluate independent manually selected painted-line control points and whether semantic landmark mappings / view changes explain misalignment. Review other 6 overlays without assuming one failure applies to every frame.
- Do not use G01 homography matrices as substitutes. No G07 access, retraining or new player detector is needed.

**Scientific distinction:** The human-reviewed HCD #96 anchor at 127.0s remains valid; `T10:0059` at 128.7s is a human-identified #96 reacquisition *candidate*. This calibration finding neither proves nor disproves that identity link.
