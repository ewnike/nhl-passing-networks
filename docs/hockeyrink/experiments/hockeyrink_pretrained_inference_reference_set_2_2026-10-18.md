# HockeyRink pretrained inference — SHL Reference Set 2

**Experiment date:** 2026-10-18  
**Status:** Observational inference review; numerical prediction-coordinate comparison pending  
**Project:** NHL Puck Tracking & Passing Networks  
**Source frame:** `00be33b8-21ba-42f8-af6a-b47016027da6`  
**Data policy:** Preserve original HockeyRink image, `.txt` annotations, existing homography outputs, and canonical geometry dictionary unchanged.

## 1. Research question

When the HockeyRink researchers' pretrained pose model is applied to a previously selected SHL reference image, does it identify the expected rink landmarks—especially the western goal-crease KP-04, KP-05, KP-08, and KP-09—and how can we distinguish model predictions from human annotations and our own homography projections?

This exercise is **not** a test of transfer to Swiss NL, and the selected SHL image's membership in the authors' original train/validation/test split is unknown.

## 2. Primary published reference

Houshmand Sarkhoosh, M., Gautam, S., Midoglu, C., Shafiee Sabet, S., Kupka, T., & Halvorsen, P. (2025). *HockeyRink: A Dataset for Precise Ice Hockey Rink Keypoint Mapping and Analytics*. In *Proceedings of the ACM Multimedia Systems Conference 2025 (MMSys '25)*, Stellenbosch, South Africa, March 31–April 4, 2025. ACM. **DOI:** https://doi.org/10.1145/3712676.3718338

- **Paper:** Author-provided PDF examined in this research conversation (`3712676.37183381.pdf`); copy into a repository bibliography/reference location only after checking redistribution rights. The ACM notice on page 1 limits certain redistribution; prefer linking to the DOI.
- **Hugging Face model/project page:** https://huggingface.co/SimulaMet-HOST/HockeyRink
- **Interactive inference Space:** https://huggingface.co/spaces/SimulaMet-HOST/HockeyRink
- **Original Figure 2:** Numbered 56-keypoint schematic, paper page 3 (printed p. 251). Its caption does not explicitly credit a separate illustration source. **Figure 1**, unlike Figure 2, explicitly cites IIHF reference [17]. This does not establish who originally drew Figure 2.
- **Figure 5:** Paper page 4 (printed p. 252), identified by the authors as a visualization of predictions on a test-set sample. Do not confuse the Figure 5 example with the newly uploaded Reference Set 2 frame.

### Recommended repository citation (BibTeX)

```bibtex
@inproceedings{houshmandsarkhoosh2025hockeyrink,
  author    = {Houshmand Sarkhoosh, Mehdi and Gautam, Sushant and Midoglu, Cise and Shafiee Sabet, Saeed and Kupka, Tomas and Halvorsen, Pål},
  title     = {HockeyRink: A Dataset for Precise Ice Hockey Rink Keypoint Mapping and Analytics},
  booktitle = {Proceedings of the ACM Multimedia Systems Conference 2025},
  year      = {2025},
  publisher = {ACM},
  doi       = {10.1145/3712676.3718338},
  url       = {https://doi.org/10.1145/3712676.3718338}
}
```

**Repository action:** Add the entry above to the project's existing `.bib` bibliography, or create `docs/references/hockeyrink_references.bib` if no bibliography exists. Link to it from the project's research documentation. Do not assume this Markdown document has already been committed.

## 3. Source and experiment provenance

| Item | Location / value | Provenance |
|---|---|---|
| SHL source archive | `local_artifacts/datasets/hockeyrink/Dataset.zip` | Local archive inspected; 661 matched SHL JPEG/annotation pairs reported |
| Reference image | `local_artifacts/hockeyrink_test/reference_set_2/00be33b8-21ba-42f8-af6a-b47016027da6/00be33b8-21ba-42f8-af6a-b47016027da6.jpg` | Extracted unchanged from archive |
| Source YOLO-pose annotation | Same directory, `.txt` with matching stem | Original 173-field source annotation |
| Original annotation overlay | Same directory, `source_kp_overlay.jpg` | Locally generated visualization; not model inference |
| Historical fit for this frame | Same directory, `spatial_residuals_circle_center_v1/` | Local OpenCV RANSAC fit using project dictionary |
| Pretrained inference | Researchers' interactive Hugging Face Space (URL above) | User uploaded original, unannotated JPEG and shared the resulting labeled image on 2026-10-18 |
| Inference screenshot | Image supplied in project conversation, dated 2026-10-18 | Visual evidence only; numerical keypoint export not supplied |
| Geometry reference | `docs/hockeyrink/hockeyrink_keypoints.md` | Project physical coordinate dictionary, **not** supplied by the pretrained network |

**Availability note:** The user did not find a separate downloadable prediction-coordinate file in the Space. The available result for this exercise is the displayed inference image. The paper describes a public dataset and trained model, but the current contents or availability of remote repositories were not independently audited for this record. Do not claim that a particular file is absent from every remote host.

## 4. What the model returned

The displayed inference image contains 15 labeled landmark detections, matching the set of IDs visible in the source annotation file:

`00, 02, 03, 04, 05, 08, 09, 10, 11, 12, 14, 15, 16, 17, 18`.

**Confidence values transcribed from the displayed screenshot** (rounded by the interface; not a measure of geometric correctness):

| KP | Displayed score | Initial visual interpretation |
|---:|---:|---|
| 00 | 0.96 | Western trapezoid/boards region |
| 02 | 1.00 | Northern goal-line/boards intersection region |
| 03 | 1.00 | Northern trapezoid/goal-line region |
| **04** | **1.00** | Near northern crease/goal-line region; exact goalpost-versus-boundary target unresolved |
| **05** | **0.82** | Near southern crease/goal-line region; lowest displayed score among four crease KPs |
| **08** | **0.99** | Near northern forward crease boundary |
| **09** | **0.98** | Near southern forward crease boundary |
| 10 | 1.00 | Northern faceoff-circle region |
| 11 | 1.00 | Northern faceoff-circle region |
| 12 | 1.00 | Southern faceoff-circle region |
| 14 | 1.00 | Northern faceoff dot |
| 15 | 0.99 | Southern faceoff dot |
| 16 | 1.00 | Northern faceoff-circle region |
| 17 | 1.00 | Northern faceoff-circle region |
| 18 | 1.00 | Southern faceoff-circle region |

**Interpretation:** The pretrained model produces plausible landmarks on this SHL image. We cannot calculate precise model-to-source pixel errors from rounded confidence labels or by treating the rendered marker centers as a numerical prediction export. Model weights, exact version/commit, and inference settings were not captured in the provided screenshot.

## 5. Three different sources of points — do not conflate

1. **Source annotations:** Human-labeled normalized `(x, y, visibility)` triplets in the original YOLO `.txt`; these are input evidence for the local homography experiment.
2. **Pretrained model predictions:** The green labeled detections in the Hugging Face inference screenshot; these are neural-network outputs. Their exact numerical pixel coordinates were **not exported** in this exercise.
3. **Homography projections:** The red crosses in our local OpenCV reprojection overlay, obtained by applying a fitted 3×3 matrix to project-defined physical rink coordinates. These are **not neural-network predictions**.

Agreement between (1) and (2) does not independently verify the physical identity of a landmark. Disagreement with (3) does not by itself establish an annotation or model error: the dictionary, model fit, RANSAC support, and occlusion can all matter.

## 6. Relevant existing geometric findings (same frame)

The 15-correspondence local OpenCV experiment used a 5-pixel RANSAC threshold and reported **7 inliers, 8 outliers**, all-point mean residual **12.542 px**, and inlier mean residual **1.514 px**. For the four western crease landmarks:

| KP | Historical reprojection residual | RANSAC classification | Fixed-H proposal residual |
|---:|---:|---|---:|
| 04 | 1.927 px | Inlier | 1.615 px |
| 05 | 20.688 px | Outlier | 21.055 px |
| 08 | 13.465 px | Outlier | 27.836 px |
| 09 | 21.518 px | Outlier | 37.021 px |

The fixed-H proposal tested `Y=±1.225 m` for all four crease landmarks and `X=-24.78 m` for KP-08/09, versus the existing `X=-24.63 m`. These comparisons hold the original fitted homography constant; they **do not** validate a coordinate revision. They should not be reported as pretrained-model prediction errors.

## 7. Landmark-definition evidence and unresolved questions

- **IIHF Official Rule Book 2024/25, Appendix VI, p. 218** and the Swedish rulebook diagram shared in the research conversation show a 183 cm goal opening, 245 cm outer crease width, 122 cm straight-side measurement, and 183 cm arc radius. The precise painted-line reference convention remains to be reconciled.
- **HockeyRink Figure 2** depicts KP-04/05 and KP-50/51 at the goal-line-side crease region and KP-08/09 and KP-46/47 farther toward center ice; it is schematic rather than a metric coordinate specification.
- **Hypothesis under review:** Some individual source annotations or predictions may coincide with goalposts rather than the intended painted crease/goal-line intersections. The displayed inference image does not settle this at pixel-level precision.
- The original paper says its 56 landmarks include goalposts, but does not give a complete per-KP physical-coordinate table in the examined text. Ask the authors for their keypoint annotation guidelines and the exact landmark-target conventions.
- The 2025 paper reports an **80/10/10 split** for model development. The split membership of this particular frame has not been verified; do not call this an independent generalization evaluation.

## 8. Follow-up validation protocol

1. Preserve the uploaded **unannotated** source JPEG and the inference screenshot, recording their hashes and model/Space revision if obtainable.
2. Obtain numerical predictions from the Space or run the same identified pretrained weights locally; capture inference parameters and model revision.
3. Compare predictions with the original source annotations at full resolution, using separate colored layers and per-KP Euclidean pixel distances.
4. Independently inspect the painted goal-line/crease intersections and goalposts for KP-04, 05, 08, 09 (and eastern 46, 47, 50, 51 in another frame), documenting occlusion and uncertainty.
5. Seek the authors' definition of Figure 2 keypoints and annotation instructions. Seek IIHF clarification separately for official physical stripe-edge/center conventions.
6. Only after semantic verification, test candidate geometry dictionaries in new, uniquely named output directories. Evaluate held-out visually verified points and retain the original dictionary and annotations.
7. Create a separate FiftyOne audit sample/layer for **model predictions**; never store them under `historical_projections` or silently overwrite `source_annotations`.

## 9. Decision and limitations

**Decision as of 2026-10-18:** Preserve this inference result as qualitative evidence. **Do not modify** the canonical keypoint dictionary, original YOLO annotations, or pretrained weights. Exact model-prediction coordinates, model revision, the source image's original split membership, and definitive goalpost-versus-crease semantics remain unresolved.

**Next milestone:** A reproducible three-way comparison of source annotation, pretrained-model prediction, and homography projection for KP-04/05/08/09, with separate source provenance and an independently reviewed physical target for each.
