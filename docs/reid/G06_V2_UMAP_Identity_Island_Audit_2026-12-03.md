# G06 Frozen V2 Re-ID UMAP — Cross-team identity islands

**Observed:** December 3, 2026 (America/Chicago).  
**Experiment code:** `scripts/reid/g06_reid_umap_frozen_v1.py` (fixed serialization in commit `2a0d00c`).  
**Actual output on researcher's Mac:** `local_artifacts/reid/G06_ReID_V2_UMAP_reference_validation_v1/`.  
**Evidence status:** Frozen model inference and graphing completed successfully on researcher's Mac. Numerical island tabulations below come directly from the researcher's read-only inspection of `umap_all_2090_samples.csv`, copied verbatim in conversation, **not independently re-read from the user's local CSV by the assistant**.

## Validated model and visualization setup

- 45 SIHF player identities, G01–G05 reference gallery **1,045** verified crops, G06 validation **1,045** verified crops (total **2,090** plotted source images).
- Frozen six-epoch V2 ResNet18, normalized **256-dimensional** embeddings, 24-reference-per-identity centroid gallery; model checkpoint SHA256 `e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809`.
- UMAP fitted on the **G01–G05 reference embeddings only**, G06 projections out-of-sample; `metric='cosine', n_neighbors=25, min_dist=0.12, random_state=42`.
- Model G06 Top-1 reproduced **264/1045**, Top-5 **593/1045**; wrong first choices: **623 same-team, 158 cross-team**.
- Original 256D **centroid** Euclidean distance medians: within HCD **1.0599** (276 pairs), within FRI **1.0981** (210 pairs), between teams **1.6140** (504 pairs). These refer to 45 player centroids, not the 2D projection.
- G07 images unopened, no model retraining, no source image or label edits.

## Two small, visually detached UMAP islands — identity census

**Crucial method clarification:** The text `around` in printed island labels is literal descriptive prose inside Python dictionary keys, not any special search function. Rectangle bounds were **manually chosen** after looking at the 2D plot, rather than discovered by an unsupervised clustering algorithm. This is a post-hoc exploratory audit; boundaries are not objectively established cluster definitions.

### Island 1 (approx center at UMAP x=5, y=0)

Code-selected rectangle: `4.3 <= UMAP_x <= 5.6` and `-0.9 <= UMAP_y <= 0.8`.

- **133 images** total; FRI 73, HCD 60.
- G01 10, G02 10, G03 9, G04 11, G05 6, **G06 87**.
- Predominant verified identity labels:
  - FRI #21 **Henrik Borgström**: **69** images
  - HCD #44 **Matej Stransky**: **59** images
  - FRI #86 Julien Sprunger: 1
  - FRI #5 Simon Seiler: 1
  - FRI #97 Nathan Marchon: 1
  - HCD #36 Simon Knak: 1
  - FRI #39 Jamiro Reber: 1
- Two predominant players: **128/133 = 96.24%**.
- **Candidate explanation:** The two prominent scorers have researcher-noted **special Top Scorer jerseys**. Such unusual outfit features may group cross-team images by shared visual appearance rather than player-specific identity. Validate actual crops, jersey styles, viewing angles, and game distribution before causal claims.

### Island 2 (approx center at UMAP x=7.5, y=1.7)

Code-selected rectangle: `6.7 <= UMAP_x <= 8.6` and `0.9 <= UMAP_y <= 2.3`.

- **89 images** total; FRI 48, HCD 41.
- G01 10, G02 12, G03 11, G04 11, G05 8, **G06 37**.
- Predominant verified identity labels:
  - FRI #20 **Reto Berra** (goalie): **46** images
  - HCD #29 **Sandro Aeschlimann** (goalie): **37** images
  - HCD #1 Laurin Solèr: 2
  - HCD #36 Simon Knak: 1
  - HCD #44 Matej Stransky: 1
  - FRI #27 Yannick Rathgeb: 1
  - FRI #12 Patrik Nemeth: 1
- Two predominant players: **83/89 = 93.26%**.
- **Candidate explanation:** Goaltender pads, posture, equipment, and net-adjacent visual context differentiate goalies from ordinary skaters across teams. In this model, goalie cross-team similarity is not directly discouraged by the **same-team-only** triplet-negative objective, although the 45-class cross entropy objective still distinguishes the two identities.

## What the result means — and does not

**Important positive:** These two little islands are not random points. Each is highly enriched for two independently named, cross-team identities with a plausible distinctive **appearance category**. This makes the model's representation an interesting and testable research result, potentially showing outfit/role-related clustering as well as team-related organization.

**Limits:**
- UMAP is a 2D nonlinear projection. It does not preserve all distances, and any 2D island or gap does not equal the **0.3 triplet margin**. Original 256D nearest-neighbor, centroid and per-player measurements must corroborate the interpretation.
- The two island rectangles are chosen after seeing the graph, so high enrichment is descriptive, not an unbiased significance/accuracy result.
- A shared UMAP region does **not prove** the model used the Top Scorer jersey or goaltender equipment *causally*. Verify actual source image appearances, crop backgrounds, class labels, and camera angles.
- Presence of same-team triplet negatives doesn't by itself prove failure; the trained objective combines 45-class cross entropy **plus 0.5 times** a same-team batch-hard triplet loss (margin 0.3). No matched CE-only ablation was run.
- Different games' and adjacent video frames' image crops may be correlated; avoid claims that counts represent independent trials. Use separately verified SIHF identity labels and leave doubtful cases marked uncertain, not silently relabeled.
- These islands do **not** prove that goalie pairs are indistinguishable in the full 256D feature space. They do motivate an explicit within-island discrimination check.

## Reproducibility references

- Main saved raw table `umap_all_2090_samples.csv` (fields: team, player name, SIHF id, crop path, game, UMAP x/y).
- Saved plots:
  - `01_HCD_FRI_gallery_vs_G06.png`
  - `02_Bertschy22_Egli96_focus.png`
  - `03_all_45_player_centroids.png`
- Saved native embeddings `frozen_embeddings_256d.npz`, projected 45 centroids `umap_projected_45_centroids.csv`, provenance `summary.json`, `SHA256SUMS.json`.
- Run also recorded UMAP warnings: layout compatibility default and seeded 1-thread run; nonfatal. Future exact-reproducibility should pin umap-learn version `0.6.0` and layout choice. This run is valid as an exploratory demonstration.

**Suggested next evidence check:** Use the already-saved table and source JPEGs to display a small contact sheet from each island across G01–G05 and G06, and classify actual garment/equipment visibility. Then measure 256D within-island similarities vs between-identity distances (and category baseline), **without retraining**. Priority is to tell the credible triplet-loss story, not to launch a new model cycle.
