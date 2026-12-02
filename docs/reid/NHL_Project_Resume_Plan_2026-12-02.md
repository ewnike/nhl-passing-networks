# NHL Puck Tracking & Passing Networks — December 2, 2026 Resume Plan

**Prepared:** Tuesday, December 1, 2026 (America/Chicago)
**Purpose:** Reproducible next-day handoff without repeating experiments or losing context.
**Immediate priority:** Understand what the existing frozen Re-ID model learned, and why jersey-number OCR is failing on recent G06 player boxes. Do **not** prematurely retrain or claim a fusion improvement.

## Verified state as of end of December 1

1. Frozen ResNet18 Re-ID V2: G01–G05 training, G06 validation, G07 sealed reserved test. Checkpoint `local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt` SHA-256 `e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809`. Training code `scripts/reid/reid_pk_batchhard_v2.py`: ImageNet ResNet18, 256-dimensional embedding, identity cross-entropy + 0.5 same-team batch-hard triplet margin 0.3; images resized 256x128. It does not explicitly supervise separate attributes such as jersey-number, gloves, height, equipment, or gait.
2. The original November 27 blind rollout source, scoring script, G06 seed, roles, and heldout data were preserved in `research/reid/archives/G06_blind_identity_rollout_v1`, GitHub commit `b785559`. The original 308-segment / 924-probe blind rollout's 924x1045 cosine table existed in memory and was *not* saved. Do not pretend its top-5 results were independently verified identities.
3. G06 Exp04 bounded visual comparison on reviewed HCD #21 / #36 / #96: five G06 player boxes; 72 G01–G05 ref crops; 360 individual cosines saved; top-1 agreed with reviewed labels 2/5, but only frame 3810 #96 is independently verified; four other labels are human reports, including possible #96 reacquisition frame 3861. All 3 skaters simultaneously on ice, so seed/team/line-presence priors cannot disambiguate. Visual fusion improvement **NOT TESTED**. Code `scripts/reid/g06_exp04_three_hcd_visual_v1.py`; archived outputs `research/reid/archives/G06_Exp04_three_HCD_frozen_visual_v1/`; report `docs/reid/G06_Experiment04_three_HCD_frozen_visual_results_2026-12-01.md`; preservation push in commit `272dd7f`.
4. Hockey PARSeq Koshkina/Elder: code copied in `research/jersey_parseq_preservation_2026-11-29`, with both large checkpoints kept locally in `~/Downloads/NHL-Jersey-PARSeq-v1/models/`. Use separate interpreter **`~/Downloads/NHL-Jersey-PARSeq-v1/.venv/bin/python`**; it contains torch 2.4.1, pytorch_lightning 2.4.0, Pillow 13.0, torchmetrics 1.9.0, but **no cv2**. The primary `NHL-FiftyOne-3.12` environment has cv2 but lacks pytorch_lightning. **Do not install packages in either environment as a casual workaround.** The new PARSeq pilot uses Pillow and runs in separate venv.
5. G04 human-selected 70 PARSeq samples: general pretrained 23/70 correct-best, hockey-fine-tuned 37/70; 43/70 correct in some ROI. Across 210 fixed ROI predictions, 19 returned digit 4 and none of those had confidence >= .90. The fixed-ROI max-confidence method can be confidently wrong. Avoid using predicted digits as ground truth or treating scores as calibrated probabilities.
6. New G06 PARSeq pilot `scripts/reid/g06_exp04_hockey_parseq_five_boxes_v1.py` (Pillow fix in commit `44495d3`) was **run successfully** in the dedicated environment. All 5 selected G06 reviewed boxes had **best digit '4'**, and **12 of 15 ROI predictions were '4'** (including high-confidence false readings); all 5 disagree with human report. The model loaded strictly with safe weights-only checkpoint; model not retrained, existing original scripts and outputs unchanged; G07 untouched. Its **local output folder currently exists**: `local_artifacts/reid/G06_Exp04_hockey_parseq_five_boxes_v1/` (3 CSV files and run_summary.json). **Do not rerun**, because the script requires the destination not to exist. The G06 OCR output files have *not yet been copied to a GitHub archive*.
7. Contact-sheet generator script `scripts/reid/g06_exp04_parseq_contact_sheet_v1.py`, GitHub commit `8b63cc8`, should generate source-frame/player crop/three ROI visual panels from saved results without any new model inference. As of handoff, **no successful contact-sheet run has been reported**, so check whether `local_artifacts/reid/G06_Exp04_hockey_parseq_contact_sheet_v1` exists before running. Do not overwrite.
8. Feature-dependence study protocol `docs/reid/G06_Exp04_Frozen_ReID_Feature_Dependence_Protocol_v1.md` committed to GitHub as `1a906c2` after last reported local sync. Pull with `git pull --ff-only origin main` only after checking no conflicts; avoid staging unrelated untracked local files. It is a **protocol**, not a completed experiment.
9. User insight: folded, partially tucked or twisted jerseys can change apparent digits (e.g., FRI #22 may visually resemble #66). Three ROI predictions from one frame are **correlated**, not independent observations. A jersey number may be illegible; `UNKNOWN`/abstention is essential. Camera out-of-view does NOT mean off ice.
10. An independent prior-fusion direction is available from earlier G06 human shift logs. Read-only G06 validation census around three manual events reported: HCD #90 entering video 133s: 19 nearby labeled skater crops, **0** of entrant; HCD #55 136s: 29 nearby / **2 entrant crops**; FRI #3 144s: 21 nearby / **3 entrant crops** (3-s window). These are manual oracle substitution times and not an operational shift detector; do not claim automated causal fusion accuracy. Experiment 03 rolling completion was exploratory after previous holdout inspection and cannot be treated as a fresh independent test.

## December 2 ordered work plan

**A. Review actual number visibility before new OCR.**
- Check `git status --short --branch` and whether archived script and contact-sheet output already exist; do not alter untracked files.
- If not yet run, use the dedicated PARSeq interpreter to run the **existing** contact sheet generator only; it does not rerun OCR. View `local_artifacts/reid/G06_Exp04_hockey_parseq_contact_sheet_v1/contact_sheet.png` and record, **per frame and per ROI**, whether digits are actually legible, partially hidden/folded, cropped, or absent. Interpret repeated digit '4' as suspicious *until* images reviewed; never add it as verified identity evidence.
- Version/archive four G06 PARSeq result files with SHA-256 when appropriate, without overwriting or broad staging.

**B. Audit G06 clean crop coverage and camera-view data.**
- Read-only inspect `local_artifacts/reid/triplet_baseline_v1/val.csv` (G06 validation), distinct players, timestamps, files, QC tags, view/camera metadata if available. Do not infer view IDs that are not recorded. Check training gallery G01–G05 view balance where source metadata supports it.
- Preselect a modest set of *verified, representative* G06 crops spanning teams, identities, and where verifiable multiple views; **do not pick only known misclassifications**. Record exclusions and selection before visual inference.

**C. Controlled frozen Re-ID feature-dependence diagnostic.**
- Apply `docs/reid/G06_Exp04_Frozen_ReID_Feature_Dependence_Protocol_v1.md`: A original, B **human-verified digit-area mask only when visible**, C area-matched non-number-region mask. Same gallery, same scoring across paired conditions; record per-candidate scores, correct-ID ranks/margins and group-level caveats. Do NOT call the old broad PARSeq ROIs a digit-only mask: they are not validated number localization.
- This is an *occlusion sensitivity study* and not proof which semantic attribute a model understands. Annotate source ROI hashes before scoring; avoid perturbation artifacts, lack of independence between adjacent frames, label leakage, or overinterpreting small samples.
- No retraining, no G07 access, no overwrite of historical results.

**D. Interpret and document for final report.**
- Explain model's *learning objective* versus what visual cues it *actually learned*, what masking reveals/does not reveal, differences between jersey visibility and recognition and temporal identity continuity.
- Report unchanged baseline and paired outcomes, including negatives, not just successes. A completed experiment may show dependence on jersey-region pixels, other appearance, or inconclusive results; do not force a desired answer.

**Only after A–D:** If time/capacity, compare visual-only versus predeclared causal/oracle-assisted substitution prior for HCD #55 and FRI #3 entrants with existing labeled G06 crops. Mark any manual shift input explicitly as an oracle. This secondary question is not a reason to delay core feature-dependence review.

## Working rules / resume conventions

- **One short terminal command at a time**, researcher runs and pastes output; no commands need be run tonight.
- Avoid additional environmental installation, unnecessary inference, new training, speculative identity labels, unrelated geometry work, or G07 images.
- Preserve original experiments and checkpoints; create fresh versioned outputs only; retain SHA-256 provenance. Existing results and user-reviewed labels must never be silently overwritten.
- Do not mistake an appearance model's learning objective for demonstrated equipment/number/gait feature acquisition.
- Give clear report-ready interpretations while preserving rigorous caveats. User is on a deadline; prefer small, decisive steps, not endless audits.

**First proposed action tomorrow:** verify contact sheet status and view already-saved G06 OCR crops, then audit G06 validation view coverage. Do not ask the user to run a command tonight.
