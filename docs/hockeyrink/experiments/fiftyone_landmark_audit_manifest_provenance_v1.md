# How We Assembled the FiftyOne HockeyRink Landmark Audit Manifest

**Project:** NHL Puck Tracking & Passing Networks  
**Document type:** Research methods, data provenance, and reproducibility  
**Prepared:** October 16, 2026  
**Status:** Documentation of the completed two-frame pilot; proposed improvements are explicitly identified  
**Manifest being documented:** `docs/hockeyrink/experiments/results/fiftyone_landmark_audit_v1.json`  
**Importer:** `scripts/hockeyrink/create_fiftyone_landmark_audit_v1.py`  
**Suggested location for this document:** `docs/hockeyrink/experiments/fiftyone_landmark_audit_manifest_provenance_v1.md`

## 1. Purpose: “This is what we need, and how we get what we need”

A visual dataset-audit application is only as defensible as the evidence used to select and describe its review cases. This document explains **how the initial JSON manifest was assembled**, which experiments supplied its numerical context, where the original observations came from, what humans inferred by viewing the images, and what was *not* established.

The objective was **not** to produce a corrected HockeyRink training dataset automatically. It was to construct a small, reproducible set of inspection cases for Voxel51 **FiftyOne**, while keeping source annotations and historical experimental results intact.

The process has five distinct kinds of information:

1. **Source observation:** Original `.jpg` image and YOLO-pose `.txt` annotation for each frame.
2. **Geometric interpretation:** Physical landmark definitions in our 56-keypoint rink dictionary, with a declared geometry version.
3. **Computed diagnostic:** Saved homography projection, reprojection residual, and RANSAC inlier flag for each annotated landmark.
4. **Human observation or hypothesis:** Visual inspection indicating a possible identity shift, obstruction, clipped overlay label, or apparently correct landmark.
5. **Review record:** A structured JSON issue linking the frame and source KP slot to an issue category, note, provisional status, and optional proposed KP identity.

**Crucial provenance statement:** The initial v1 manifest was authored by the assistant based on the researcher's previous visual observations and jointly examined experiment outputs. It was **not** emitted by the residual-analysis script or discovered automatically by FiftyOne. The wording of individual notes is authored interpretation; the original files and saved numerical diagnostics remain separate sources of evidence. The manifest does not yet record a reviewer name, review timestamp, or independently approved decision.

## 2. The data lineage

```text
HockeyRink source frame (.jpg) -------+--------------------+
                                      |                    |
HockeyRink source annotation (.txt) --+--> coordinate/ID  | visual inspection
                                            consistency     | (human notes)
56-KP physical rink dictionary -------+        |           |
                                      v        v           v
                        Historical homography residual CSV  |
                            (one declared geometry version)|
                                      |                     |
                                      +------ evidence ------+
                                                |
                                                v
                   fiftyone_landmark_audit_v1.json
                   (curated review hypotheses + source paths)
                                                |
                                                v
                   create_fiftyone_landmark_audit_v1.py
                   --check: verify image/source/CSV agreement
                   --create: construct a FiftyOne dataset
                                                |
                                                v
                   nhl_hockeyrink_landmark_audit_v1
                     source_annotations
                     historical_projections
                     review_flags
                     proposed_relabels
                                                |
                                                v
                   Human inspection; independent adjudication
                   and export of decisions NOT implemented in v1
```

**Never confuse these layers:** The saved projections were calculated by `cv2.findHomography` from source annotations and physical dictionary coordinates; they are **not predictions from the HockeyRink CNN at inference time**. Also, `source_visibility = 2` means the source annotation labels a landmark as visible, **not** that a neural network assigns it confidence 2.

## 3. Exactly which experimental runs were used

| Frame / audit case | Original image and annotation | Saved numerical evidence referenced by the JSON | Coordinate convention of saved projection | Purpose |
|---|---|---|---|---|
| Western frame `8d4fe67c-6528-4fbb-a8e5-860c2b650cfc` | `local_artifacts/hockeyrink_test/experiment_3_samples/<frame_id>.jpg` and `.txt` | `local_artifacts/hockeyrink_test/experiment_3_results_circle_center/<frame_id>/landmark_residuals.csv` | **Post-revision**, using the project's corrected 16 hash-mark coordinates | Examine suspected source KP-02–KP-05 → physical KP-03–KP-06 shift and absent source KP-06 |
| Eastern frame `0016cbde-770d-4d43-88ea-676d2f5f5f48` | `local_artifacts/hockeyrink_test/training_sample/<frame_id>.jpg` and `.txt` | `local_artifacts/hockeyrink_test/spatial_residuals/landmark_residuals.csv` | **Historical pre-revision** dictionary | Review KP-48/KP-49 occlusion or placement concerns, KP-44 overlay clipping, and KP-43 plausibility |

These are **two different saved residual runs**. The importer reads their existing CSVs; it does not refit a homography, run RANSAC, train a model, or update the keypoint dictionary.

### Experiment A: Original single-frame spatial-residual analysis — `0016cbde...`

- Analysis program: `scripts/hockeyrink/analyze_spatial_residuals.py`.
- Original working evidence: the image, the 173-field YOLO annotation, and the saved `spatial_residuals/landmark_residuals.csv`.
- Nine source landmarks were present: **KP-36, KP-37, KP-38, KP-40, KP-42, KP-43, KP-44, KP-48, KP-49**; all nine source visibility flags were `2`.
- RANSAC selected **5 of 9** as inliers in the historical run. Mean reprojection error across all points was approximately **31.760 px**, although the mean among selected inliers was approximately **0.891 px**. These measure *fit agreement with the saved correspondence set*, not independently established calibration accuracy.
- Examples motivating review: **KP-48 ≈154.831 px**, **KP-49 ≈50.035 px**, and **KP-43 ≈22.750 px** saved reprojection residuals. The visual judgment that KP-48 overlaps a helmet and that KP-49 might be occluded came from looking at the image, *not* from these residual values alone.
- The historical residual CSV was produced **before** the 16 hash-mark coordinate changes. The manifest sets `projection_basis` to `original_pre_16_hashmark_circle_center_revision` so that these projections are not mistaken for outputs of our modified dictionary.

Related but **not direct generators of the manifest**: the leave-one-out homography stability analysis and controlled fitting/perturbation Tests A, B, and C explored how different correspondence selections affected KP-44 predictions. Those experiments inform our caution about residuals and RANSAC stability; the pilot manifest does **not** import their per-test values as issue records. In particular, the October 15 B/C CSV files are **not** the residual CSV referenced by either frame record.

### Experiment B: Experiment 3, corrected geometry — `8d4fe67c...`

- Original sample and annotations: the western image in `experiment_3_samples/`.
- Original Experiment 3 outputs exist separately from the corrected-geometry rerun. The manifest deliberately uses `experiment_3_results_circle_center/`, not the older `experiment_3_results/` directory.
- Our dictionary revision changed **16 hash-mark coordinate entries**: KP-10–13, KP-16–19, KP-36–39, and KP-42–45. The adopted project convention places the center of the 5 cm hash-mark stripe on a nominal **4.50 m** faceoff circle at a **0.875 m** horizontal offset. This is a **project-derived geometric convention**, not an authoritative correction certified by the original dataset creators.
- On this western frame, the corrected-geometry run used **25 source correspondences** and selected **11 RANSAC inliers**. Its mean all-point reprojection error was approximately **46.254 px**.
- Human examination of the frame suggested a consecutive identity displacement: annotated **source KP-02 → physical KP-03**, **KP-03 → KP-04**, **KP-04 → KP-05**, and **KP-05 → KP-06**. Source KP-06 was absent. These are **research hypotheses**, not verified ground truth.
- A **separate temporary in-memory experiment** applied the proposed slot relabels without editing the `.txt` source, then **refit** the homography. The mean all-point residual decreased from approximately **46.254 px to 20.795 px** and the RANSAC inlier count changed **11 → 12**. That supports investigating the hypothesis but is **not independent held-out validation**. The saved `experiment_3_results_circle_center/.../landmark_residuals.csv` remains the original un-relabelled corrected-geometry run; the importer does not use the refit as the projection layer.

This distinction matters: the initial audit manifest *describes* what the in-memory experiment suggested; it does not replace the historical residual CSV with its refitted predictions.

## 4. How we selected the two frames and nine issue records

Selection was **purposeful and researcher-guided**. We chose two frames already studied closely, with original source files and archived numerical diagnostics. We did **not** run a universal error threshold or claim to have audited every image in HockeyRink.

### Western frame: five review entries

| Source annotation slot | Recorded issue type | Proposed identity | Source of the concern | What remains unverified |
|---|---|---|---|---|
| KP-02 | `suspected_id_shift` | KP-03 | Visual comparison of the annotation against physical goal-line/trapezoid features; very large saved reprojection residual (**351.084 px**) | Whether the visible image feature is independently confirmed as physical KP-03 |
| KP-03 | `suspected_id_shift` | KP-04 | Human inspection of consecutive features in same region | Independent landmark identity and pixel-location review |
| KP-04 | `suspected_id_shift` | KP-05 | Same visual sequence | Independent landmark identity and pixel-location review |
| KP-05 | `suspected_id_shift` | KP-06 | Same visual sequence | Independent landmark identity and pixel-location review |
| KP-06 | `visibility_discrepancy` | None | Source slot absent while its expected physical feature may be represented under source KP-05 | No new pixel position is asserted or invented |

All five western findings have `review_status = "human_flagged_provisional"`. Four have `proposed_kp_id`; KP-06 does not.

### Eastern frame: four review entries

| Source annotation slot | Recorded issue type | Manifest status | Source of the concern and important limitation |
|---|---|---|---|
| KP-48 | `possible_occlusion_or_misplacement` | `human_flagged_incorrect` | Visually overlaps a player's helmet near the eastern goal-line/board region; source says visible. The status is stronger than the evidence fully establishes: exact intended position and independent adjudication are unresolved. |
| KP-49 | `possible_occlusion` | `needs_further_visual_verification` | Player's leg/knee may obscure the physical feature; annotation correctness unresolved. |
| KP-44 | `overlay_label_clipped` | `visually_plausible` | Drawn text is clipped near the frame edge, but the annotation slot and marked point can be read from the source/CSV. Clipped *display text* is not by itself a source annotation error. |
| KP-43 | `reviewed_landmark` | `visually_plausible` | Human inspection considered the landmark properly numbered and placed. Residual disagreement alone does not imply an incorrect ID. |

**Important improvement for a future manifest:** Replace or qualify the potentially overconfident `human_flagged_incorrect` label for KP-48 until a second reviewer or independent geometric check decides what is wrong. We are documenting the *existing v1 field*, not retroactively rewriting history.

## 5. How the JSON itself was authored

The initial manifest was composed as a **manually curated configuration and evidence index**:

1. **Name the audit and its rules.** Add `schema_version`, `audit_name`, and a top-level `note` stating that findings are hypotheses and source annotations must be preserved.
2. **Declare the physical dictionary convention.** Add `dictionary_geometry`, including the 16 affected IDs and the provisional/project-derived 0.875 m hash-mark construction. This records the **current project dictionary** but does not alter the historical basis of older residual CSVs.
3. **Register the source frames.** Add one `frames[]` entry for each image with exact repo-relative `image`, `annotation`, and `residual_csv` paths, plus `frame_id`, `projection_basis`, and a human-authored `review_summary`.
4. **Transcribe observed concerns into separate issues.** Add one `issues[]` entry per source KP slot reviewed, recording its `frame_id`, `kp_id`, `issue_type`, `review_status`, `proposed_kp_id` (integer or `null`), and explanatory `note`.
5. **Do not duplicate the source pixel coordinates in JSON.** The original normalized `(x, y, visibility)` triples remain in the `.txt`, and the importer looks them up by `frame_id` and `kp_id`. Saved projection and error values remain in the residual CSV. This reduces contradictory copies of primary evidence.
6. **Mark all identity changes as provisional.** A suggested physical KP number is a candidate interpretation, never an in-place edit of the source ID.
7. **Validate against the actual saved artifacts** using the importer `--check` before creating the FiftyOne dataset.

The manifest's actual top-level sections are `schema_version`, `audit_name`, `note`, `dictionary_geometry`, `frames`, and `issues`. There are **2 frame records and 9 issue records** in v1.

### Exact example: original KP-02 to proposed physical KP-03

```json
{
  "frame_id": "8d4fe67c-6528-4fbb-a8e5-860c2b650cfc",
  "kp_id": 2,
  "issue_type": "suspected_id_shift",
  "review_status": "human_flagged_provisional",
  "proposed_kp_id": 3,
  "note": "Source slot KP-02 is labeled visible but appears to mark physical KP-03; intended KP-02 may be out of view."
}
```

Notice that **the manifest does not contain** `x: 0.223110` or `y: 0.078811`. Those are read from the original `.txt` annotation by the Python importer. The **351.084 px** diagnostic was read from the saved CSV and displayed as an attribute on the original keypoint. Neither the point nor the projection was invented by the manifest.

### Manifest field dictionary

| Field | How the author obtains it | Nature of evidence |
|---|---|---|
| `frame_id` | Exact image/annotation stem | Source identifier |
| `image`, `annotation` | Repo-relative paths of original preserved files | Source evidence |
| `residual_csv` | Archived output of the specific residual run | Computed diagnostic |
| `projection_basis` | Which dictionary geometry the residual run actually used | Experimental provenance |
| `review_summary`, `note` | Authored from observations and experiment interpretation | Human explanation; not raw data |
| `kp_id` | **Original annotation slot**, zero-based within 56 landmarks | Source index |
| `issue_type` | Researcher-assigned category | Review triage |
| `review_status` | Preliminary research judgment | Workflow status; not independently approved |
| `proposed_kp_id` | Candidate **physical** landmark identity or `null` | Hypothesis |
| `dictionary_geometry` | Documented convention in the project dictionary | Rink reference profile, not image observation |

## 6. What the importer supplies at runtime (not authored into JSON)

The companion script `create_fiftyone_landmark_audit_v1.py` combines the manifest with its referenced files:

- `load_annotations()` parses **one 173-field YOLO-pose record**: first 5 fields plus 56 triples `(normalized_x, normalized_y, visibility)`. Visibility `0` means no annotated point; `1` or `2` is included. Source slot IDs are 0 through 55.
- `load_residuals()` reads each `landmark_residuals.csv`, keyed by `landmark_id`, and retrieves fields including `annotated_x`, `annotated_y`, `projected_x`, `projected_y`, `reprojection_error_px`, and `ransac_inlier`.
- `audit_inputs()` confirms required files exist, each image is readable, the nonzero-visibility source KP set equals the residual CSV KP set, and the recorded annotation positions match within **0.05 image pixels**. It does not independently confirm correct physical landmark identity.
- `build_dataset()` writes four separate FiftyOne keypoint collections: `source_annotations`, `historical_projections`, `review_flags`, and `proposed_relabels`. It stores `projection_basis`, notes, and tags on each sample. The images/source annotation files remain unchanged.
- If an issue's source visibility is `0` (our source KP-06 case), no point can be placed on the image. The note is retained as sample-level `review_notes`. Projections outside the image bounds are also not displayed as points by this pilot; this is a display limitation, not evidence that those projections did not occur.

The manifest tells the importer **which reviewed findings to render**; the source annotations and CSVs supply **where points are and what the fitted geometry calculated**.

## 7. Validation we actually performed: FIFTYONE-QA-001

After the importer created the persistent local dataset `nhl_hockeyrink_landmark_audit_v1`, we inspected original, review, and proposed layers in the FiftyOne App. We then separately queried the stored dataset and compared original `KP-02` against `PROPOSED KP-03` sourced from slot `2`.

| Stored quantity | Original KP-02 | Proposed KP-03 |
|---|---:|---:|
| Normalized image X | 0.223110 | 0.223110 |
| Normalized image Y | 0.078811 | 0.078811 |
| Pixel X (1920-wide image) | 428.3712 | 428.3712 |
| Pixel Y (1080-high image) | 85.11588 | 85.11588 |
| Separation | — | **0.000000000 px** |

**Result: PASS — exact stored-coordinate equality.** We demonstrated that the hypothesis changes a **landmark identity label**, not the pixel position. We **did not** demonstrate that KP-03 was the correct physical identity. We also did not change the original `.txt` or approve a new ground-truth annotation.

The completed pilot contained **two 1920 × 1080 images, 34 original annotated KPs (25 + 9), and nine issue records (5 + 4)**. FiftyOne v1.8.1 ran successfully despite a warning that the locally installed MongoDB major version was the oldest supported.

## 8. Reproducing the assembly and checking the result

From the project repository root, with the local experiment artifacts available:

```bash
# Validate that the review manifest is syntactically valid JSON
python -m json.tool \
  docs/hockeyrink/experiments/results/fiftyone_landmark_audit_v1.json \
  > /dev/null

# Verify the manifest's source files, annotation slots and saved CSV coordinates
python scripts/hockeyrink/create_fiftyone_landmark_audit_v1.py --check
```

The `--check` mode is read-only with respect to the source files and FiftyOne database. **Do not rerun `--create` against the already existing named dataset.** It deliberately refuses to overwrite `nhl_hockeyrink_landmark_audit_v1`. To inspect the existing dataset:

```bash
fiftyone app launch nhl_hockeyrink_landmark_audit_v1
```

For a *new* audit, first choose a new manifest/dataset version and preserve the previous JSON, importer, input files, and outputs. The v1 script currently has a fixed dataset name, so versioned creation would require a reviewed code change rather than simply repeating the command.

A teammate replicating this project needs more than the JSON: the original source images, annotations, residual CSVs, declared dictionary geometry, importer version, and necessary environment. Some local artifacts are not yet shared through GitHub; their availability and permissions must be handled before claiming remote reproducibility.

## 9. A repeatable protocol for adding the next review case

1. **Choose the experiment and freeze its output.** Record frame ID, experiment run, script revision, dictionary geometry version, parameters, and the path to the exact saved residual CSV. Do not silently regenerate a historical CSV against a newer dictionary.
2. **Inspect original evidence.** Review the original frame and `.txt` annotation, check the landmark ID against `docs/hockeyrink/hockeyrink_keypoints.md`, and identify visual landmarks or possible occluders. Confirm the source visibility flag.
3. **Examine numerical diagnostics.** Read the residual and inlier classification, verify that the annotated pixel coordinate corresponds to the source `.txt`, and assess other points' consistency. A large residual is a **review trigger**, not proof of a source labeling error.
4. **State a falsifiable hypothesis.** For example, "source slot KP-02 may correspond to physical KP-03" rather than "KP-02 is definitely wrong." Include an explicit `null` proposed identity when unresolved.
5. **Record the issue and provenance.** Add a `frames[]` record if the frame is new; add one `issues[]` record per reviewed KP, with original slot, issue category, status, explanatory note, and optional proposed identity.
6. **Run JSON syntax and input consistency checks.** Fix path/index/coordinate inconsistencies rather than bypassing validation.
7. **Present separate evidence layers in FiftyOne.** Verify the source point, saved homography projection, review flag, and proposed relabel. Do not alter source annotations in place.
8. **Get independent review before correction.** Reviewer should accept, reject, or request more evidence; record who decided, when, why, and using which physical rink references or withheld checkpoints.
9. **Export the decision.** Preserve a version-controlled decision record and any vetted corrected annotation file **separately from the original dataset**. The export/approval mechanism is not implemented in this pilot.

## 10. Limitations and engineering improvements for Version 2

**Existing limitations:** No automatic discovery or numerical threshold created the nine v1 issues; review status has no independent sign-off; duplicated issue keys are not rejected; the loader's residual-dictionary comprehension would silently overwrite a repeated CSV landmark ID; out-of-frame projected keypoints are not fully retained as plotted points; the local FiftyOne database is not itself a Git-tracked team artifact; and saved residuals are fitted on the same annotations they diagnose.

**Recommended additions:** Structured `reviewer_id`, `reviewed_at`, `decision`, `evidence_refs`, `original_annotation_sha256`, `residual_csv_sha256`, `dictionary_version`, `homography_run_id`, and explicit coordinate/rink metadata. A future *candidate generator* may flag high residuals, unstable projections, or visibility contradictions automatically, but **candidate generation must remain distinct from identity adjudication**.

**Beyond landmark QA:** The same review model can later inspect HockeyAI detections, BoT-SORT identity switches, and candidate passing events. FiftyOne is the visual QA/review layer; it is **not** the event-schema converter or the NetworkX graph engine. Only independently reviewed, appropriately marked event records should flow into the common passing-event representation.

## 11. Done-When criteria for the team

- A teammate can name the **exact original image, annotation, dictionary convention, and experiment CSV** behind any flagged KP.
- They can distinguish **source observation**, **computed residual**, **human hypothesis**, and **independent approval**.
- The manifest passes JSON validation and the importer's `--check` with the necessary local artifacts.
- They can open the persistent FiftyOne dataset, toggle the four layers, and explain the KP-02 → proposed KP-03 case **without claiming the identity hypothesis is proven**.
- They can reproduce FIFTYONE-QA-001's **zero-pixel displacement** and explain what that test does—and does not—validate.
- A reviewer can propose an additional case following the documented evidence and versioning protocol.

---

### Files and experiments to consult

- **Audit manifest:** `docs/hockeyrink/experiments/results/fiftyone_landmark_audit_v1.json`
- **FiftyOne importer:** `scripts/hockeyrink/create_fiftyone_landmark_audit_v1.py`
- **Existing workflow guide:** `docs/hockeyrink/experiments/fiftyone_landmark_audit_workflow_v1.md`
- **Physical landmark dictionary:** `docs/hockeyrink/hockeyrink_keypoints.md`
- **Residual-analysis script:** `scripts/hockeyrink/analyze_spatial_residuals.py`
- **Original nine-landmark results:** `local_artifacts/hockeyrink_test/spatial_residuals/`
- **Corrected-geometry Experiment 3 results:** `local_artifacts/hockeyrink_test/experiment_3_results_circle_center/`
- **Original Experiment 3 results (historical comparison):** `local_artifacts/hockeyrink_test/experiment_3_results/`
- **In-memory relabeling test:** Researcher's recorded terminal results discussed in the working research chat; **not** an exported correction in the original source annotations.
- **Additional sensitivity experiments:** `docs/hockeyrink/experiments/results/homography_perturbation_summary_2026-10-15.csv` and `homography_perturbation_tests_B_C_2026-10-15.csv`; background numerical context, **not sources of the nine review issues**.

**Provenance note:** Paths and experiment findings above were reconciled against the provided v1 manifest, its importer, its workflow guide, and the recorded research results. Source image files and the raw `landmark_residuals.csv` files live in the user's local repository and were not re-executed or independently recomputed while preparing this documentation.
