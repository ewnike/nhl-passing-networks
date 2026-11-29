# FiftyOne Landmark Audit Pilot — NHL Passing Networks

## Goal

Give the CV and network-analysis teammates a reproducible visual QA example using **two real HockeyRink frames** and the saved homography residual data. The first task is **inspection and recording uncertainty**, not automatic correction or classifier training.

## Source of truth

- Original HockeyRink `.jpg` and YOLO-pose `.txt`: left untouched, source of image landmarks (normalized x, y, visibility=0/1/2).
- Saved `landmark_residuals.csv`: historical projected positions, pixel errors and returned RANSAC inlier masks. The `0016...` CSV uses **pre-correction hash-mark geometry**; the `8d4fe...` CSV uses **post-correction** geometry. Neither is a CNN prediction file.
- `docs/hockeyrink/hockeyrink_keypoints.md`: project's 56-ID physical coordinate dictionary. The 16 hash-mark rows use the adopted 0.875 m stripe-center / circle intersection convention; that does not independently validate all image correspondences.
- `fiftyone_landmark_audit_v1.json`: review hypotheses and provenance. Edit this file (with a reviewed change) rather than editing source annotations.

## Fields in the FiftyOne pilot

| Field | Contents |
| --- | --- |
| `source_annotations` | Original keypoints, with ID, visibility, saved residual and inlier status |
| `historical_projections` | Saved homography projections; not CNN predictions |
| `review_flags` | Source-point positions requiring special human review (or explicitly examined) |
| `proposed_relabels` | In-memory **hypotheses** about changed landmark identities; source `.txt` unchanged |
| `projection_basis` | Whether this frame's saved residuals used the original or corrected hash-mark dictionary |
| `review_notes` | Human-readable notes, including the KP-06 absent-slot issue |

FiftyOne stores references to the JPEGs and labels in its own database, rather than moving the original media. The dataset is explicitly made persistent. Local FiftyOne database state does **not** automatically become a GitHub commit.

## Issues loaded

- `8d4fe...`: provisional visual hypothesis that source slots KP-02 through KP-05 correspond to physical KP-03 through KP-06; source KP-06 slot is absent. The earlier in-memory refit improved the all-point mean error from 46.2537 to 20.7953 pixels, but this is **same-image diagnosis, not independent validation**.
- `0016...`: KP-48 flagged because its annotation overlaps a player helmet; KP-49 needs review for possible knee/leg occlusion; KP-44's drawn label is clipped but its source ID is known and the marker looks plausible; KP-43 looks correctly labeled.
- The 16 revised hash-mark coordinates are recorded as a **global project convention**, not as source annotation mistakes.

## Steps

1. Place the Python script at `scripts/hockeyrink/create_fiftyone_landmark_audit_v1.py` and the JSON at `docs/hockeyrink/experiments/results/fiftyone_landmark_audit_v1.json`.
2. Activate `NHL-FiftyOne-3.12` and check `python -c 'import fiftyone as fo; print(fo.__version__)'`.
3. From repo root, run `python scripts/hockeyrink/create_fiftyone_landmark_audit_v1.py --check` to verify all local files and their IDs/coordinates (read-only).
4. Run `python scripts/hockeyrink/create_fiftyone_landmark_audit_v1.py --create` **once**. This creates a new persistent dataset named `nhl_hockeyrink_landmark_audit_v1` and opens the FiftyOne App.
5. In the App, toggle the four label fields on/off and inspect the two frames. Compare the source point, saved projection, and issue/label hypotheses.
6. Later launch the existing dataset with `fiftyone app launch nhl_hockeyrink_landmark_audit_v1`. Do not rerun the `--create` mode against an existing named dataset.
7. Record new observations in the JSON manifest (with reviewer, date, rationale, and original-versus-proposed status) before adding additional samples.

## Done When — prototype (suggested by Oct. 26, 2026)

Both frames load in FiftyOne; the team can independently toggle original annotations, saved projections, and review flags; the suspected shifted-label block is visibly documented without editing HockeyRink source files; metadata discloses which dictionary version generated each saved projection; one teammate can explain the review-to-evaluation workflow.

## Next team-facing deliverable

Extend the same import rules to the remaining two Experiment 3 samples, then define the review status values and event-data contract shared with the Stathletes/NetworkX workstream. Do not merge identities across unrelated games.
