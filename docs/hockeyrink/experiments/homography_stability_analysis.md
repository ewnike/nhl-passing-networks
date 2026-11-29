# Experiment 2 — Homography Stability Analysis

## Objective

Evaluate the sensitivity of homography estimation to
individual landmark correspondences using leave-one-out
cross-validation.

## Method

For each of nine annotated landmarks:

1. Exclude the landmark.
2. Estimate a homography from the remaining eight.
3. Use RANSAC with a 5-pixel threshold.
4. Project the excluded landmark.
5. Calculate its held-out reprojection error.

## Results

Total landmarks: 9
Successful iterations: 9
Failed iterations: 0

Mean held-out error: 57.46 pixels
Median held-out error: 65.03 pixels
Maximum held-out error: 179.64 pixels

Largest error:
Landmark 44 — 179.64 pixels

Smallest error:
Landmark 40 — 4.18 pixels

## Interpretation

The homography estimates demonstrate substantial
sensitivity to landmark selection.

Low fitting errors from Experiment 1 did not
translate into consistently low held-out errors.

The current evidence does not establish whether
the instability results from annotation discrepancies,
landmark-definition mismatches, inadequate spatial
coverage, or other geometric effects.

## Limitations

Only nine annotated landmarks were available.

RANSAC retained four or five training inliers
per iteration.

The experiment used one training image.

## Conclusion

The current calibration is not sufficiently validated
for reliable rink-coordinate reconstruction.

## Next Experiment

Evaluate landmark correspondence consistency across
multiple HockeyRink training images.