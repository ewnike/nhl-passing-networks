## Experiment 1 — Spatial Reprojection Analysis

### Dataset
HockeyRink SHL training image:
0016cbde-770d-4d43-88ea-676d2f5f5f48

### Findings
- 9 annotated landmarks available.
- RANSAC threshold: 5 pixels.
- 5 inliers and 4 outliers.
- Mean inlier error: 0.89 pixels.
- Mean overall error: 31.76 pixels.
- Outlier errors ranged from 22.75 to 154.83 pixels.
- Errors did not increase consistently with distance
  from the image center.
- Adding two landmarks changed the RANSAC consensus
  compared with the previous seven-landmark experiment.

### Interpretation
The current evidence suggests sensitivity to landmark
selection. The cause of the discrepancies remains
unresolved.

### Next Experiment
Evaluate homography stability using leave-one-out
cross-validation.
