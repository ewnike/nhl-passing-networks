# G06 Experiment 04 — Berra front-number masking: frozen Re-ID diagnostic

**Recorded:** December 2, 2026  
**Status:** Two-image controlled sensitivity diagnostic executed successfully on Mac; original scores and all masks saved locally; **not a model-wide accuracy or feature-attribution result**.  
**Code:** `scripts/reid/g06_exp04_berra_front_number_mask_v1.py` (commit `fc98f02`).  
**Source:** Researcher's complete terminal output from `python -u scripts/reid/g06_exp04_berra_front_number_mask_v1.py run`. Raw numerical output is **not yet archived in GitHub**, so this report is a transcription of researcher-supplied console results, not an independently downloaded/signed audit.

## Study design

Use two previously human-labeled and correctly recognized G06 validation crops of **Reto Berra, FRI #20 (SIHF 101791)**, at `frame_000068.jpg` and `frame_000075.jpg`. The researcher marked and approved the front-number region in both crops. Compare three versions of each crop:

- **Original:** unchanged source JPEG pixels.
- **Number masked:** fixed solid RGB patch `(45, 54, 81)` covering the front-number area, 22×19 original image pixels.
- **Control masked:** equal-area 22×19 patch over a different region of the uniform not covering the number.

The preflight checksum-matched source JPEGs and previously saved original-prediction scores. The actual deterministic pixel masks are made using Pillow on the exact original images; unlike earlier AI-generated illustrative masked images, the scored masks alter **only the declared rectangular pixel areas**.

The same frozen V2 checkpoint (SHA-256 `e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809`), standard 256×128 image preprocessing, same G01–G05 reference image selection, 24 reference crops per goalie, **normalized centroid cosine similarity**, and two-goalie oracle candidate pool apply in all conditions. This is **not** the November 27 mean-top-three scoring method. G07 image files were **not** opened. No retraining or modification of historical results.

The preview human review had approved the number masking; the control rectangle deliberately does not overlap the number.

## Actual frozen inference results supplied by researcher

Margin = `cosine_to_Berra_centroid - cosine_to_Aeschlimann_centroid`. Positive margin selects Berra.

| G06 frame | Condition | Berra cosine | Aeschlimann cosine | Berra − Aeschlimann margin | Selects Berra |
|---|---|---:|---:|---:|---|
| 068 | Original | 0.7060 | 0.5408 | **+0.1652** | Yes |
| 068 | Number masked | 0.7271 | 0.5625 | **+0.1646** | Yes |
| 068 | Control masked | 0.7645 | 0.5968 | **+0.1677** | Yes |
| 075 | Original | 0.6257 | 0.4306 | **+0.1951** | Yes |
| 075 | Number masked | 0.6749 | 0.5553 | **+0.1197** | Yes |
| 075 | Control masked | 0.6787 | 0.4941 | **+0.1846** | Yes |

Reported four-decimal margins are rounded in console output; the run saved nine-decimal values into a local CSV.

### Paired margin changes from original (calculated at console precision)

| Frame | Number masked − original | Control masked − original | Extra number-mask change relative to control |
|---|---:|---:|---:|
| 068 | −0.0006 | +0.0025 | −0.0031 |
| 075 | −0.0754 | −0.0105 | −0.0649 |

In **frame 068**, masking the front number made virtually no difference relative to the control. In **frame 075**, the Berra-favoring margin decreased much more after number-region masking than control masking. **Berra remained the predicted identity in all six comparisons**; no top-1 prediction flipped.

For frame 075, masking the number **raised both absolute cosine scores**: Berra `0.6257 → 0.6749` (+0.0492) and Aeschlimann `0.4306 → 0.5553` (+0.1247). Thus the *relative* margin decreased because Aeschlimann's score increased more; it is false to say Berra's cosine score fell when the number disappeared.

## Interpretation and limitations

- There is **heterogeneous occlusion sensitivity** in these two selected G06 Berra frames. Frame 075 is *consistent with* identity ranking depending partly on visible jersey-number region; frame 068 is not.
- Neither case demonstrates that the neural network literally recognized the digit sequence `20`. Region masking also removes local texture and creates an out-of-distribution dark patch. Same-area non-number masking is a useful but imperfect control.
- This is a **post-hoc, two-success-only diagnostic**. No independence, generalization, statistical significance or causal attribution to jersey-number semantics can be claimed.
- The two masked variations of each source crop are not independent validation observations. The same G06 validation images have already been reviewed repeatedly; they are development, not G07 holdout.
- The current result does **not** establish jersey OCR success, shift-based fusion uplift, automatic player tracking, or calibrated identity probability. The two-goalie candidate pool was supplied as an oracle.
- Original source images, frozen model, original gallery, historical outputs, and G07 remain untouched.

## Local evidence / follow-up

Saved:
- `local_artifacts/reid/G06_Exp04_Berra_NumberMask_v1_preview/`: generated contact sheet, masked PNGs and SHA-256 manifest.
- `local_artifacts/reid/G06_Exp04_Berra_NumberMask_v1_scores/`: `paired_frozen_cosine_scores.csv` (6 scored condition rows) and `summary.json` with provenance.

Next: preserve these small outputs with hashes in a versioned archive and extend the *predeclared* feature-dependence evaluation to a **balanced, blinded/preselected** larger G06 group with readable, partly visible and unreadable numbers, matched non-number masks, both goalies and (later) skaters. Use FiftyOne to collect independent human ROI/readability annotations. Do not adjust masking choices based on whether they improve or worsen the desired score, and do not open G07 for development.

## Report-ready interpretation

> In a two-image exploratory intervention on correctly identified G06 images of FRI goalie Reto Berra, we obscured a human-reviewed front jersey-number region and compared frozen two-goalie cosine similarities against those from an equal-area non-number control mask. In one frame, number-region masking reduced Berra's similarity advantage by approximately 0.075 versus 0.011 under control masking; in the other, it had negligible impact. Both images remained correctly identified in all conditions. These observations suggest potentially view-dependent sensitivity to number-region pixels, but neither demonstrate semantic digit recognition nor establish a general number-dependence effect.
