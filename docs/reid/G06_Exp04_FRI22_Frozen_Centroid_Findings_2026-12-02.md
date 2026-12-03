# G06 Experiment 04 — FRI #22 Frozen Re-ID Centroid Diagnostic

**Recorded:** December 2, 2026 (America/Chicago)  
**Status:** Completed frozen evaluation on researcher's Mac, with terminal results reported here. **Local CSV/JSON outputs are not yet independently hash-audited or committed.**  
**Run:** `python -u scripts/reid/g06_exp04_fri22_frozen_gallery_v1.py run`  
**Script:** `scripts/reid/g06_exp04_fri22_frozen_gallery_v1.py`, created in commit `05abf57`.

## Question and method

Can the existing six-epoch frozen V2 ResNet18 Re-ID model recognize **FRI #22 Christoph Bertschy**, SIHF `150352`, in G06 even though FRI's G06 blue uniform was not observed for FRI in its G01–G05 training footage by the researcher's game-by-game review?

- **Frozen checkpoint:** `local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt`, SHA-256 `e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809`.
- **Training:** G01 16, G02 38, G03 26, G04 36, G05 43 = **159 labeled Bertschy crops**, within 5,444 training crops from 45 players. This is label/quantity coverage, **not proved camera-view diversity**.
- **Frozen reference gallery:** **1,045 G01–G05 crops**, 45 player IDs, with 24 Bertschy reference crops. The scoring method is **cosine similarity to a normalized centroid of up to 24 reference embeddings per identity**; not the November 27 top-three individual-gallery cosine aggregation.
- **Queries:** **27 G06 validation crops** with the saved, previously human-reviewed Bertschy identity label. Labels are used for post-prediction scoring, not for model candidate ranking.
- **Candidate sets:** unrestricted 45 training IDs, then an **oracle FRI-team-only** candidate pool using roster membership and the researcher's established team ID (not model-predicted team color).
- **Protection:** G07 image files not opened. No retraining, detector/tracker runs, alterations of source images, or original dataset edits.
- **Independent video evidence:** A separately reviewed G06 P1 track `S000:6` has a human-verified continuous FRI #22 identity for source seconds 00:03–00:13. The 27 independent CSV crop rows **are not automatically tied** to that track or certified by it.

## User's complete terminal metrics

| Metric | Outcome |
|---|---:|
| Unrestricted 45-identity Top-1 | **10/27 = 37.04%** |
| Unrestricted 45-identity Top-5 | **15/27 = 55.56%** |
| FRI-only oracle Top-1 | **11/27 = 40.74%** |
| FRI-only oracle Top-5 | **17/27 = 62.96%** |
| Wrong unrestricted top-1 guesses belonging to HCD | **6** |
| Frozen raw candidate cosine rows saved | **27 × 45 = 1,215** |

Most frequent unrestricted 45-player identity predictions on Bertschy-labeled queries:

- Bertschy Christoph: **10**
- Johnson Ludvig: **2**
- Egli Chris: **2**
- Arola Juuso: **2**
- Reber Jamiro: **2**
- Waidacher Beni: **1**
- Marchon Nathan: **1**
- Dahlbeck Klas: **1**

Examples with low true-ID ranks or negative correct-ID similarity margins:

| G06 source frame | Bertschy rank / 45 | Wrong top prediction | Correct-ID vs best-other cosine margin |
|---|---:|---|---:|
| 000246 | **42** | HCD Klas Dahlbeck | **−0.4252** |
| 000262 | **36** | HCD Davyd Barandun | **−0.2623** |
| 000259 | **34** | FRI Juuso Arola | **−0.3771** |
| 000248 | **29** | HCD Chris Egli | **−0.2917** |
| 000258 | **19** | FRI Michael Kapla | **−0.3212** |

**Interpretation:** More training samples for a particular identity do **not** guarantee robust G06 recognition. A 45-way model correctly selects Bertschy on 10/27 observed G06 crops but ranks him very poorly on some others. An oracle team gate fixes only one top-1 error, although it also changes top-five placement. Uniform-domain shift is plausible; these numbers alone cannot establish its cause or establish that the model is reading jersey digits.

**Important:** This is a selected one-player subgroup of a previously used development set, not independent test accuracy and not a direct controlled comparison of training sizes. 27 images are likely correlated by player/camera/time, and the original labels were often established via jersey-number readability. G07 remains sealed.

## Related design insight (comparison to iPhone Face ID)

A phone's Face ID usually performs **verification** against an enrolled biometric template of an expected user using specialized near-field TrueDepth/infrared depth data; Apple states that its enrolled template can be updated after trusted matches. Our frozen hockey pipeline instead performs **identification** among 45 players from small, changing broadcast RGB crops, with fixed learned model weights and fixed gallery centroids. These are different engineering tasks: Face ID's high apparent reliability is **not** proof the frozen hockey Re-ID is trained incorrectly. The useful transferable principles are controlled capture conditions where possible, diverse enrollment/reference observations, explicit rejection/unknown behavior, and source-verified safe temporal aggregation. Do not update a player centroid from unverified track predictions (feedback contamination).

## Next bounded step

Preserve the G06 FRI22 output files with SHA-256 provenance in a versioned archive without changing the frozen sources; examine the actual original frames (especially 000246 and nearby 000248–000262) to assess visibility/label provenance, uniform, player size, camera angle, and whether errors are correlated within the same episode. Then compare view/number-readability strata and optionally gallery uniform subsets using the SAME frozen scoring procedure. No G07 evaluation, no retraining by default.

**Saved on Mac only:** `local_artifacts/reid/G06_Exp04_FRI22_frozen_centroid_v1/` containing `all_1215_full_gallery_cosines.csv`, `FRI22_G06_per_crop_rankings.csv`, `summary.json`.
