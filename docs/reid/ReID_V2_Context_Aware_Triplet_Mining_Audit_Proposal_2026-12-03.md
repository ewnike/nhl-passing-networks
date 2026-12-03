# Re-ID V2 — Context-Aware Triplet Mining: Hypothesis and Read-Only Audit

**Recorded:** December 3, 2026  
**Stage:** Post-hoc interpretation and design hypothesis only; **no new training run, ablation or accuracy improvement measured**.  
**Relevant code:** `scripts/reid/reid_pk_batchhard_v2.py` (sampler ~lines 82–147; same-team triplet objective ~193–210; training ~370–376).  
**Model:** Frozen G01–G05-trained ResNet18 with 256D unit-normalized embeddings, 45 identity logits and `CE(label_smoothing=0.05) + 0.5 × batch_hard_same_team_triplet(margin=0.3)`.

## User's research insight

During discussion of Bayesian identity updating and *negative evidence* (eliminating independently impossible identity hypotheses), the researcher proposed incorporating verified **cannot-link** evidence, lineup/physical context, and difficult inter-player visual similarities into the triplet mining design, rather than relying exclusively on same-team batch-hard selection. The central question is whether the original training algorithm's **mining policy** constrained the individual identity information learned by the model.

## Verified properties of original code

1. A batch comprises **P=8 randomly selected player identities × K=4 images per identity**, 32 images. Half of steps draw all eight players from one team (alternating teams); other steps draw four identities per team.
2. Positive candidates: other images with **the same SIHF ID** inside the current batch; the **farthest** same-ID image becomes the hardest positive.
3. Negative candidates: images with **different SIHF ID AND the same team ID**, inside the current batch; the **nearest** becomes the hardest negative. Code: `negatives = ~same & same_team`. Thus *cross-team* negatives **never contribute directly** to the triplet loss, even when present in the batch.
4. When possible, four images of an identity are seeded from different games, but the selection is **not balanced or conditioned** by view, jersey readability, equipment visibility, crop quality, unique tracklet, or manually verified uniform appearance.
5. The classification loss still learns among **all 45 identities** (both teams); no claim that cross-team identities received no supervision is warranted.
6. The fixed Euclidean-distance triplet margin **0.3** was set as a hyperparameter, not derived or optimized from the UMAP graph.

**Limitation hypothesis:** Batch-local same-team mining may undersample difficult cross-team visual lookalikes and overemphasize some difficult-looking or unrepresentative positives. A separate domain-generalization challenge exists because the researcher's G06 FRI blue uniform was absent among FRI G01–G05 training uniforms; mining cannot create entirely missing apparel appearances.

## New exploratory observations that motivated the hypothesis

- UMAP fitted on the actual **1,045 G01–G05 reference images**, with **1,045 G06** validation images projected, displayed two post-hoc selected cross-team islands. The first island was 128/133 images of **FRI #21 Borgström / HCD #44 Stransky**, the two special Top Scorers. The second was 83/89 images of **FRI #20 Berra / HCD #29 Aeschlimann**, the primary goalies. The islands are in **2D**, do not prove their 256D numerical similarity or what caused it. See `docs/reid/G06_V2_UMAP_Identity_Island_Audit_2026-12-03.md`.
- Frozen full-45 G06 validation **264/1045 Top-1**; among **781** incorrect predictions, **623 chose another player on the correct team**, **158 chose an opposing-team player**. Thus improving teammate discrimination remains important as well; adding cross-team negatives alone is unlikely to solve all errors.
- In the two-goalie oracle evaluation, Berra was incorrectly ranked below Aeschlimann on **11/23 G06** images even after restricting candidates to those two goalies. A 45-class cross-entropy objective by itself did not prevent this observed confusion.
- Individual identity, team/class labels, temporary track IDs, camera visibility, and on-ice status must remain distinct evidence types.

## Proposal for future mining, to test rather than assume superior

**Step A — Build trustworthy pair constraints in training data only.**
- `must-link`: two distinct-looking images joined by a **human-verified uninterrupted physical-player track**, or two verified crops with the same SIHF player ID after crop/identity audit.
- `cannot-link`: two independently distinguished physical people visibly co-occurring in the **same frame**, or two separately verified SIHF identities. Simultaneous detector boxes require duplicate-detection and overlapping-person checks; raw boxes or track IDs alone are not sufficient proof of distinct individuals.
- `soft context` only: roster team, likely unit/linemates, game clock and zone evidence. Hockey priors must not be made into hard identity constraints without independently verified supporting observations. Disappearing from broadcast view is never an off-ice negative.

**Step B — Improve positives.** Select vetted cross-game, cross-camera, varied-pose and (when available) cross-uniform positive images deliberately. Avoid repeatedly selecting near-duplicate adjacent frames or a single blurry/outlier crop simply because it is farthest away.

**Step C — Improve negatives.** Preserve hard **same-team** negatives, but **include explicitly verified cross-team, same-appearance-category negatives** (e.g. goalies vs goalies, Top Scorers vs Top Scorers), plus visually similar full-gallery neighbors in the **original 256D**. Consider semi-hard negatives or a mixture of difficulty levels instead of always selecting the single closest example, to limit contamination from outliers/mislabels. Do not assume the 2D UMAP placement is a valid mining distance.

**Step D — Controlled audit before retraining.**
- Use existing saved **G01–G05** reference embeddings `local_artifacts/reid/G06_ReID_V2_UMAP_reference_validation_v1/frozen_embeddings_256d.npz`, dataset metadata and original frozen sampler seed to report what fraction of sampled candidate negatives are same-team versus cross-team, their 256D distances, and coverage of independently known hard pairs.
- Rank verified cross-team same-role comparisons, hardest teammate confusions, and strongest/weakest positives in **256D**; review source crops and label integrity via FiftyOne.
- Specify reproducible candidate strategies and pair quotas *before* any new model training. If later justified, compare original same-team batch-hard against balanced/cross-team semi-hard mining with identical backbone, splits and training budget. Treat G06 as previously inspected development data; reserve G07 until protocol is frozen.

## Interpretation guardrails

- **No observed coding bug has yet been demonstrated.** The loss implementation matches its stated same-team hard-negative purpose. The question is whether that purpose and batch composition were optimal for hockey player Re-ID.
- **Constraint-guided mining is not equivalent to Bayesian posterior inference.** Mining selects training relationships; Bayesian identity fusion, if later implemented and calibrated, reasons about identity hypotheses using evidence during tracking. Avoid transferring uncertain model predictions into definitive training labels (confirmation-loop contamination).
- **Negative evidence can narrow candidates but cannot create missing positive identity evidence.** The desired final system must allow `UNKNOWN` and preserve uncertainty.
- **No causal attribution to triplet loss alone is justified:** the frozen model trained with both cross-entropy and triplet loss; no matched CE-only ablation yet.
- Keep original images, frozen weights, validation splits, earlier audit artifacts and G07 sealed; version any future audit outputs.

**Relevant methodological background:** Schroff et al., *FaceNet* (2015) — semi-hard mining and sensitivity to noisy/hard examples; Hermans et al., *In Defense of the Triplet Loss for Person Re-Identification* (2017) — PK batch-hard person Re-ID. These are research precedents, not proofs that a particular modification will improve this hockey model.

**Immediate project priority remains** completing the G06 P1 Bertschy evidence-based player activity demonstration; this mining proposal is a preserved future experiment rather than a request to start another training cycle today.
