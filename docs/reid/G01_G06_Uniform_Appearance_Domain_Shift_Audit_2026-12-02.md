# G01–G06 Uniform Appearance Distribution — Researcher-Reported Audit

**Recorded:** 2026-12-02, America/Chicago  
**Status:** Researcher-observed game uniforms and verified split-count arithmetic; descriptive **hypothesis generation**, not a model attribution result.  
**Source of uniforms:** Researcher provided per-game uniform descriptions in this project conversation after comparing the actual Swiss National League finals footage. Descriptions are **not yet independently certified against every crop**.  
**Source of counts:** Researcher's read-only audit of `local_artifacts/reid/triplet_baseline_v1/train.csv` and `val.csv`; source splits were checksum-verified in earlier Re-ID work.

## Uniforms observed by the researcher

| Game | HCD | FRI | Split |
|---|---|---|---|
| G01 | Blue pants, blue helmet, blue jersey with yellow lettering | Black pants, grey top, white helmet | Train |
| G02 | Yellow jersey with blue lettering, white helmet, dark blue pants | Black top and pants, black helmet, white lettering | Train |
| G03 | Same as G01 | Same as G01 | Train |
| G04 | Same as G02 | Same as G02 | Train |
| G05 | Same as G03 | Same as G03 | Train |
| G06 | Same as G02 for HCD | Blue jersey, blue pants, white lettering, blue helmet | Validation |

These descriptions supersede any generic/unverified photos or assumptions about home/away colors. No generic image is evidence of the outfits used in the finals.

## Verified split counts cross-tabulated with researcher-reported uniform

| Game | HCD crop count | HCD jersey | FRI crop count | FRI jersey |
|---|---:|---|---:|---|
| G01 | 670 | Blue | 491 | Grey |
| G02 | 495 | Yellow | 537 | Black |
| G03 | 537 | Blue | 511 | Grey |
| G04 | 498 | Yellow | 590 | Black |
| G05 | 564 | Blue | 551 | Grey |
| **G01–G05 total** | **2,764** | Blue **1,771**; yellow **993** | **2,680** | Grey **1,553**; black **1,127** |
| **G06 validation** | **489** | Yellow | **556** | **Blue** |

For clarity, these are **numbers of verified player crops in each game**, not per-image color detection counts. They infer the jersey style from the researcher-reported *game uniform* and do not measure which jersey pixels were visible inside an individual crop.

Among HCD training crops: blue 1,771/2,764 (**64.1%**); yellow 993/2,764 (**35.9%**). FRI training crops: grey 1,553/2,680 (**58.0%**); black 1,127/2,680 (**42.1%**, rounding). No **FRI blue** jersey appears in G01–G05 per researcher descriptions.

**Central hypothesis:** A nominally team-balanced training set (HCD 2,764, FRI 2,680) is *not outfit-balanced*. In G06, FRI wears a **blue jersey, blue helmet, and blue pants** not present for FRI in G01–G05, and HCD wears yellow, while **HCD blue is the dominant HCD training appearance**. If V2 Re-ID has learned uniform-color shortcuts, this train-to-validation shift may lower FRI G06 identity ranking and/or bias the model toward HCD reference crops for blue-uniformed FRI G06 players.

This is a **plausible** source of transfer difficulty, **not yet a demonstrated cause** of the 25.26% overall V2 top-1 result. The model also learns same-team negatives, uses mild color jitter that mostly preserves jersey hue, and sees multiple games for many identities. Its embeddings are not a simple color lookup.

## Same-team HCD collision countercheck

The same evidence cannot be used to claim that the selected HCD #21/#36/#96 collision errors were caused by unseen G06 HCD uniforms: HCD wore yellow in training G02 and G04 and again in G06. The sample counts were:

| HCD player | Total G01–G05 train crops | Yellow G02+G04 train crops | Blue G01+G03+G05 train crops |
|---|---:|---:|---:|
| HCD #21 Julian Parrée | 118 | 18+10 = **28** | 23+32+35 = **90** |
| HCD #36 Simon Knak | 106 | 25+14 = **39** | 21+27+19 = **67** |
| HCD #96 Chris Egli | 74 | 14+9 = **23** | 15+17+19 = **51** |

The three-HCD pilot has only five reviewer-selected probes and just one independently verified #96 anchor, so it is not an unbiased evaluation. Also, #21's G06 visual prominence cannot be explained by having the largest number of *yellow-uniform reference images*; #36 has more.

## Specific training implications

- **Triplet-loss implementation:** The frozen V2 algorithm constructs same-player positives and different-player **same-team** hard negatives in PK batches. This is a correct *objective* for same-team discrimination; it does **not** explicitly balance player positive pairs by **uniform style**, camera angle, jersey visibility, or independent tracklet.
- **Batch sampling:** It samples source images from different games when possible. This often gives some within-player outfit variation for G01–G05, but cannot produce examples of **FRI blue** if none are in the training games. Higher game count alone does not establish cross-uniform generalization.
- **Image augmentation:** V2 uses small affine modifications and mild ColorJitter (brightness=0.12, contrast=0.12, saturation=0.06) and does not include horizontal flips or large hue changes; the G06 FRI-blue condition is not simulated by default.
- **Other potential factors:** G06 broadcasts might differ in camera angle, lighting, compression, zoom, number visibility, and pose; individual player time-on-ice influences image availability; any of these can confound a uniform-only explanation.

## Predeclared next tests (no rerun/training yet)

1. **Visual confirmation:** Make a G01–G06 contact sheet of *actual* verified FRI player crops and manually label visible jersey color/helmet/body orientation. Use original vetted crop file paths, not online uniform photos. Keep color **UNKNOWN** if obscured.
2. **Team-stratified baseline:** On existing frozen G06 predictions or a single provenance-controlled evaluation, compare HCD and FRI top-1 and rank distribution, keeping the same reference-scoring rule. Do not mix a 24-reference centroid evaluation with the separate mean-top-three experiment.
3. **Per-player, per-reference-game check:** On G06 probes, compare same-player similarity under subsets of G01–G05 gallery grouped by **verified uniform**, with constant reference-cap/sample design when possible. A lower FRI performance would be *consistent* with outfit shift but not definitive: viewpoint, game effects, and identity distribution also differ.
4. **Counterfactual visual sensitivity:** Follow `docs/reid/G06_Exp04_Frozen_ReID_Feature_Dependence_Protocol_v1.md` with original, visible-digit mask, and matched-area control. Do not equate digit-region sensitivity with jersey-color dependence; test color as a separate predeclared factor.
5. **Possible eventual model improvement:** Only after completing analyses, consider uniform-balanced same-ID positives, camera/view balance and modest, separately evaluated color augmentation; training again is *not* justified solely from these descriptive counts.
6. **G07 remains strictly sealed**; any label tuning from G06 is development work, not a final independent performance estimate.

## Implications for reporting and capstone pipeline

The correct statement at this stage:

> Although training crops were nearly balanced between HC Davos and Fribourg-Gottéron, the outfit distribution was not balanced across games. Researcher-reviewed game uniforms indicate Fribourg's blue G06 uniform had no corresponding blue-uniform examples in the G01–G05 training games. This raises a domain-shift hypothesis: the learned representation may rely in part on clothing appearance instead of consistently transferable player-specific attributes. We will test the hypothesis with source-image audits and frozen, team-stratified validation before considering retraining.

No automatic shift detection, permanent track identity association, or Re-ID/jersey OCR fusion success should be claimed from this uniform distribution analysis. The final capstone still requires a human-auditable pass-event dataset even when identity remains UNKNOWN.
