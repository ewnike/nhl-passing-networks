# G06 Experiment 04 — Two-goalie frozen Re-ID candidate-pool comparison

**Recorded:** December 2, 2026  
**Status:** Bounded evaluation COMPLETE on user's Mac; raw numerical outputs remain in local_artifacts and should be archived/checksummed before long-term preservation.  
**Source:** Researcher's complete terminal stdout after running `python -u scripts/reid/g06_exp04_two_goalie_frozen_pool_v1.py run`; code in `scripts/reid/g06_exp04_two_goalie_frozen_pool_v1.py` committed at `9fb8bfa`.

## Research question and controlled design

Does the existing frozen 45-identity Re-ID representation distinguish two G06 goalies when the candidate pool contains only the two goalies, rather than all 45 available identities?

- **Frozen model:** 6-epoch V2 ResNet18 256D identity embedding; source checkpoint `local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt`, SHA-256 `e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809`.
- **Gallery:** original G01–G05 training archive, **1,045 reference crop embeddings**, 45 identities, 24 reference images per goalie, 24-reference normalized centroid cosine score. This is **not** the November 27 mean-of-top-three-crop scoring method.
- **Probes:** same **38 G06 human-labeled goalie identities**, 23 FRI #20 Reto Berra (SIHF `101791`) and 15 HCD #29 Sandro Aeschlimann (SIHF `150983`).
- **Candidate sets:** exactly the same frozen 38×45 score matrix; select argmax among all 45 IDs vs restrict argmax to the two named goalie IDs. The restricted candidate set is an **oracle diagnostic**, not automatic goalie detection, automatically verified on-ice status, or deployable lineup inference.
- **Source detection classifications:** all 38 selected G06 labeled goalie identity probes have `detection_class=goalie`. Four historical training records of these two goalie IDs have `detection_class=player`, retained in the training gallery and not relabeled.
- **Preflight:** checkpoint and archive manifest SHA-256 passed; G01–G05 training only; G06 validation only; G07 images never opened.
- No retraining, no detector/tracker run, no modification of original datasets or previously saved outputs.

## Researcher-reported results

| G06 human-reviewed truth | Unrestricted 45 identity top-1 | Two eligible goalies top-1 |
|---|---:|---:|
| Reto Berra (FRI #20) | 12/23 = 52.17% | 12/23 = 52.17% |
| Sandro Aeschlimann (HCD #29) | 13/15 = 86.67% | 14/15 = 93.33% |
| **Overall** | **25/38 = 65.79%** | **26/38 = 68.42%** |

Restricting the candidate pool added only **one correct image (+2.63 percentage points)**. The 11/23 Berra images still wrongly ranked Aeschlimann above Berra among the two candidates, so narrowing from 45 to two identities does **not** resolve those Berra images. This fits the previously reported unrestricted **Berra → Aeschlimann** confusion on 11 G06 crops. The remaining single Aeschlimann error in the two-goalie restriction would select Berra, but the unrestricted top prediction on that case should be audited in the saved paired CSV.

The trained embedding's identification errors are **asymmetric** between the two goalies on these selected validation crops. A 38-crop set from just two people does not provide independent game-level accuracy (crops from same people/time are correlated). Higher two-goalie accuracy does **not** prove the model learned player physique or equipment rather than uniforms.

## Interpretation: what this does and does not prove

- The user proposed goalies because their bulky equipment and distinctive silhouettes make them a valuable probe of *whether the existing general Re-ID model learned distinctive physical-player appearance*, **not** because they wished to abandon the 45-ID project or automatically train a two-goalie classifier.
- In the V2 triplet objective, negative pairs were explicitly **different players from the same team**, so Berra and Aeschlimann (opposite teams) were not selected as negative pairs in triplet training. The 45-way cross-entropy classification objective still distinguishes their classes; no coding error is established.
- **Possible uniform shift:** researcher-observed G06 FRI blue uniform was absent among FRI training images (FRI grey G01/G03/G05 and black G02/G04). HCD blue was common in G01/G03/G05; HCD wore yellow in G02/G04/G06. That could make some G06 FRI blue appearances look more like HCD training images, but specific goalie uniform and pixel evidence must be visually confirmed. This is an **unconfirmed hypothesis**, not a demonstrated cause.
- Candidate gating could improve overall 45-way accuracy for other identities; **this test specifically shows it does not fix Berra's 11 selected failures**.
- Original G06 data includes 40 `goalie`-class observations, two of which were skater SIHF identities. Those two are NOT part of these 38 verified goalie-ID probes. Class detection and individual recognition are separate questions.
- No change to historical labels should be made just because frozen model predictions disagree. Review source images and identity evidence independently before discussing mislabeling.
- G07 remains protected and must not be used in tuning.

## Raw result location and next steps

The successful script wrote a new versioned local folder:
`local_artifacts/reid/G06_Exp04_two_goalie_frozen_pool_v1/`

Expected files:
- `all_1710_candidate_centroid_scores.csv`: 38 × 45 candidate cosine scores and full ranks.
- `goalie_identity_predictions.csv`: 38 paired full-vs-two candidate decisions, both goalie scores, correct-goalie margin, source image/crop path.
- `summary.json`: run configuration, source hashes, per-goalie metrics and confusion tables.

**Next bounded step:** Read the **saved** `goalie_identity_predictions.csv` rather than recompute embeddings. Audit the correct-goalie-minus-other-goalie cosine margin by true goalie, list negative-margin cases with source-frame image paths, distinguish strong errors from near ties, and inspect selected source images for actual uniforms, equipment and number visibility. After that preserve the outputs with SHA-256 provenance. Do not retrain, open G07 images, or overstate an attribution to uniform-color shortcuts.

## Report-ready provisional statement

> In a controlled diagnostic of 38 G06 goalie image crops, restricting the frozen 45-identity Re-ID model to two eligible goalkeeper candidates improved top-1 agreement with human-reviewed identity labels only from 25/38 to 26/38. For Fribourg goalie Reto Berra, all 11 errors remained after candidate restriction, indicating that the original visual similarity representation itself preferred the opposite goalkeeper on those observations. This is consistent with, but does not establish, a uniform-related domain-shift explanation. The two-goalie candidate restriction is an oracle upper-bound study rather than an operational identity detector.
