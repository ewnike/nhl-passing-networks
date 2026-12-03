# Project Goal — Evaluate NHL Computer-Vision Models Through AWS FiftyOne

**Recorded:** December 2, 2026  
**Status:** Added research/workstation goal; **not yet delivered as a fully integrated implementation**.  
**User request:** Preserve a goal to evaluate existing models inside the Voxel51 FiftyOne research workflow. This applies to the present Re-ID investigation and the future February 2027 FiftyOne demonstration.

## Goal

Use the existing AWS EC2/Voxel51 FiftyOne installation as a **human-auditable model-evaluation workstation**, not merely an image-annotation app. Review prediction failures and successes against source footage, measured scores and verified labels, with explicit evidence provenance and uncertainty.

### Evaluations we want to support

- **Frozen player Re-ID:** Inspect original cropped images, 256D embedding rankings, per-candidate cosine scores, false identity switches and uncertain/abstained identity assignments.
- **Jersey-number visibility and OCR:** Review front/back digits, number folds/tucks, camera angle, legibility and raw PARSeq predictions separately from SIHF identity labels. Treat multiple overlapping ROIs from the same frame as correlated.
- **Controlled image-region experiments:** Compare original crop, tightly masked visible jersey digits, and a size/area-matched non-number control on the same frozen model/unchanged gallery. Track paired score and correct-ID rank changes.
- **Detection/track audits:** Compare HockeyAI player-vs-goalie-vs-referee classes, BoT-SORT track UIDs, known collisions and source frame/time alignments; distinguish out-of-camera from off-ice and don't silently merge tracks.
- **Future passing-event review:** Inspect pass attempts, passer/receiver uncertainty and links to source frames; produce human-reviewed event CSVs for downstream NetworkX regardless of whether permanent player Re-ID is solved.

## Proposed separation of responsibilities

```text
Source video / verified crops / original metadata in versioned S3
       ↓
Frozen inference and metric computation (Python on Mac or AWS)
       ↓
Versioned model predictions + scores + masks + frame/track provenance
       ↓
EC2 FiftyOne: filter, compare, validate, correct, and abstain
       ↓
Versioned review exports with reviewer/status/SIHF ID + source SHA-256
       ↓
Report figures / evaluation tables / passing-event CSV / networks
```

FiftyOne provides visualization, dataset filters and human quality review; our Python scripts compute embeddings and metrics and we must verify actual FiftyOne plugin/schema features before claiming model evaluation is integrated.

### Acceptance test, when we implement the workflow

On a **new and explicitly versioned G06 review dataset**:
1. Import at least one verified Berra G06 correct/incorrect image pair with source-frame and original bounding-box provenance, frozen Re-ID scores, prediction and human-review label.
2. Show original image and digit/control mask variants; enable explicit legibility and number-region verification and UNKNOWN status.
3. Demonstrate per-candidate score/rank and 45-vs-two goalies comparison without confusing candidate filtering with improved learned embeddings.
4. Export and re-import a human-review result, verifying stable source detection ID, reviewer, status and checksums.
5. Preserve historical source datasets and original V2/PARSeq outputs. In particular do not bypass restrictions on dedicated FiftyOne plugins or use EC2-restored research datasets as a writable teammate annotation dataset.
6. Preserve G07 as protected final test; G06 remains development/validation.

### Near-term experiment

**Berra frames 068 and 075:** both correctly identified by frozen V2; researcher reports front jersey number visibly present. Prepare precise human-reviewed number and matched-area control rectangles, freeze them **before scoring**, and evaluate original-vs-number-mask-vs-control-mask with the same frozen checkpoint and original centroid gallery. Preserve results. This is a small, selected **sensitivity diagnostic**, not evidence that number recognition explains general model accuracy.

### Project scheduling

- Current G06 frozen tests: continue without retraining, keep source integrity.
- Separate infrastructure phase: read-only inventory of AWS FiftyOne datasets, plugin restrictions, EC2 media and S3 paths before integration.
- February 2027 presentation: use verified results and demonstrate dataset diversity/curation and evaluation workflows. The February effort is not an excuse to delay the capstone passing-data handoff.
- Related docs: `docs/reid/G06_Exp04_Frozen_ReID_Feature_Dependence_Protocol_v1.md`, `docs/reid/G06_Exp04_Two_Goalie_Frozen_Pool_Findings_2026-12-02.md`, `docs/capstone/FiftyOne_February_2027_Player_Training_Dataset_Plan.md`, and `docs/capstone/HOCKEY_RESEARCH_WORKSTATION_DESIGN.md`.

**Scientific safeguards:** No silent relabeling, no data leakage, no unchecked shifts, no G07 image access, no improvement claims before paired test output. Existing Azure/AWS? This project uses AWS and S3; do not infer other deployment assets.
