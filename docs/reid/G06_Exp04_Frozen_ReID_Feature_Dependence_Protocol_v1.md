# G06 Experiment 04 — Frozen Re-ID Feature Dependence: Controlled Diagnostic Protocol v1

**Created:** December 1, 2026  
**Status:** Protocol only; **NO masked-image inference has been performed.**  
**Question:** Is our trained player Re-ID model relying on jersey-number pixels, other player appearance, background, or a combination of these when it ranks hockey players?

## Motivation: What the existing code actually trains

The preserved `scripts/reid/reid_pk_batchhard_v2.py` uses a pretrained ResNet18 backbone, a learned 256-dimensional embedding and a 45-player identity classifier. Its G01–G05 training uses identity cross-entropy and a same-team batch-hard triplet objective: positives are two crops with the same SIHF identity; hard negatives are *different players on the same team*. Training input is resized to **256 × 128**, preserving jersey orientation (no random horizontal flip) with small affine and color adjustments.

This objective encourages *individual discrimination*, but does **not** supervise separate concepts such as jersey digits, helmet, gloves, skates, physique, or gait. The network is allowed to use whichever pixels aid its objective. A fixed-image model does **not** explicitly model the player's skating motion or the temporal persistence of folded jersey digits.

Existing frozen G06 Exp04 five-box results (archived in `research/reid/archives/G06_Exp04_three_HCD_frozen_visual_v1`) have **2/5 descriptive top-1 agreement** within a human-selected three-HCD shortlist. Only one of these is an independently verified identity anchor; this is *not* a general deployment accuracy estimate. The separate G06 frozen hockey PARSeq five-box pilot predicted the digit **4** as its best result on all five; this untrusted OCR signal must **not** be treated as a valid identity observation. First audit the saved contact sheet and jersey-number visibility.

## Hypotheses: to be TESTED, not asserted

- **H1 (number reliance):** Obscuring visible jersey digits decreases the correct identity's ranking/margin more than a carefully matched control occlusion.
- **H2 (non-number cues):** Some valid G06 probes remain identifiable when the jersey digits are obscured, indicating contribution from other visible characteristics.
- **H3 (view sensitivity):** The occlusion effect varies by actual jersey-number visibility, camera view, skating pose, distance, and folds. Repeated images from one track/camera are correlated.
- **Alternative explanations:** The masking rectangle occludes other body/jersey details; the edit introduces an unnatural visual artifact; the image resolution is too low; backgrounds or game-specific cues dominate; training/reference images are insufficiently diverse.

A decrease after masking is an **occlusion-sensitivity observation**, not proof that the model internally recognizes numerals or of which features a neuron encodes.

## Immutable inputs and study separation

- **Freeze** model `local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt` at SHA-256 `e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809`.
- **Gallery only:** G01–G05 images from the checksum-verified training archive. Keep its selected reference images and aggregation/scoring method **unchanged across conditions**; explicitly record whether using the V2 24-image centroid baseline or November 27 top-three reference-image rule. **Never conflate those distinct metrics.**
- **Evaluation only:** G06 human-labeled `local_artifacts/reid/triplet_baseline_v1/val.csv` (nominally 1,045 reviewed clean crop metadata rows). Verify file count, labels, image existence, camera/view/timing coverage *before* selecting probes. The five collision boxes may be included as a separate, descriptive *debug subset*, not pooled with the ordinary G06 crop evaluation or treated as independent ground truth.
- **G07 reserved:** no G07 image access, model fitting, threshold selection, hyperparameter tuning, or previewing test results.
- **No retraining, no model/legacy output overwrite, no dependence on jersey OCR, shift oracle, or future events.** All new outputs use a versioned, exclusive directory and source SHA-256 provenance.

## Controlled image conditions

| Condition | Pixels changed | Why |
|---|---|---|
| **A. Original** | None | Frozen visual-only baseline |
| **B. Number-region mask** | Cover an *actually visible* number region in the G06 player crop | Measure sensitivity to pixels containing the number |
| **C. Matched-area control** | Occlude a different verified non-number part of the same player crop with comparable area/shape/appearance treatment | Distinguish a number-specific effect from generic occlusion |
| **D. Optional equipment mask** | Separately mask a bounded, visible helmet/gloves/skates region if annotation supports it | Explore sensitivity to a different hypothesized feature; not necessary for initial protocol |

**Crucial:** Do **not** substitute the original PARSeq `upper_back`/ `broad_torso` regions for verified digit boundaries and then call the experiment "number masking". The G06 PARSeq pilot did not validate number visibility or precise localization. First label a modest *pre-selected* set of G06 crops: visible legible digits, folded/partially visible, or invisible; view/distance; human-marked digit ROI and comparable control ROI where possible. When digits are not visible, report that stratum separately; do not pretend to have masked digits. Human ROI marking should be frozen **without consulting the masked model's results**. Record annotator uncertainty and save ROI coordinates and source-image hashes.

Avoid masking half the torso or eliminating all uniform cues. Use the same fill method in B and C; sensitivity analyses can use neutral fill versus blur, but these choices must be predeclared and do not establish causal feature attribution.

## Reproducible comparison and outputs

1. **Metadata and image preflight:** confirm verified G06 IDs, training gallery identity coverage, group/camera provenance and image checksums. Select a *bounded, representative* first cohort with both teams and multiple players/views; record exclusions. Preserve a full scored cohort later if the pilot is informative. Do not pick samples solely because of a known Re-ID failure.
2. **Annotate and freeze ROIs** for test-image masks independently from model scores. Keep original and masked RGB versions aligned (same source crop, same resize/transforms); training gallery and weights must not change.
3. **Run frozen inference** using an identical embedding and candidate-ranking algorithm for A/B/C. Save every candidate's score, not just the winning identity. Avoid re-running existing training or detector/tracker pipelines.
4. **Report paired outcomes** per G06 crop: original and perturbed correct-identity rank, top-1 agreement, correct-ID score, best alternative score and true-vs-closest-alternative margin. Report *changes* by player, visibility status, team, and camera/view. Compare B minus A and C minus A; if B and C both degrade similarly, attribution to number pixels alone is not supported.
5. **Account for correlation:** do not pretend adjacent frames are independent samples; cluster/aggregate by identity and/or track/time segment, and discuss small effective sample sizes.
6. **Preserve paired visual panels**, raw per-image CSV rankings, aggregate summary, ROI annotation file, SHA-256 manifest, and model/transform versions, in a new exclusive output path. Include both informative successes and failures.

**Interpretation guide:**
- B degrades much more than C: *consistent with* reliance on number-region information; **not proof of digit recognition**.
- B similar to C: number specificity **not established**; may reflect general sensitivity or lack of usable digits.
- Strong unmasked identity rank despite visually absent number: possible evidence that **non-digit cues** support identification (must still audit for other shortcuts).
- Robust A/B/C: model may be insensitive to the masked areas or strong other cues; not proof of learning equipment identities.
- Performance differences across viewpoints: motivates camera-balanced sampling and multi-frame aggregation, **not immediate retraining**.

## Scope boundaries and final-report language

This experiment is **diagnostic**. It does not by itself deliver permanent SIHF tracking, demonstrate automatic shift detection, prove jersey OCR success, or measure an operational fusion improvement.

**Draft methods statement for report (edit after experiment, keep facts separate):**

> We investigated whether our ResNet18-based player re-identification model depended disproportionately on jersey-number regions by comparing frozen identity rankings on original G06 player crops, digit-region-masked crops, and matched-area control-masked crops. The learned embedding had been trained with identity classification and same-team batch-hard triplet loss, but no explicit supervision of jersey digits or equipment attributes. We assessed paired changes in correct-player rank and similarity margin, stratified by number visibility and camera view. The masking intervention probes sensitivity to regions of the image; it does not establish which semantic features the model internally represents.

**Do not insert result or improvement claims until output and annotations have been independently verified.**

## Immediate next action

Perform a **read-only coverage audit** on `local_artifacts/reid/triplet_baseline_v1/val.csv` to establish the range of G06 labeled image crops and camera metadata available for a representative, view-balanced feature-dependence study. Then select and annotate the small pilot cohort *before* new inference. Do not spend additional cycles interpreting five cherry-picked collision detections as model-wide accuracy.
