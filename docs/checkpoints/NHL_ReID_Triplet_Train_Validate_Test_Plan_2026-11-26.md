# NHL player Re-ID — triplet-loss pilot plan

**Prepared:** November 26, 2026. **Status:** starter code built and syntax/synthetic-data tested; **not yet trained on the NHL image archive**.

## Decision: the relevant Python libraries

- **PyTorch** (`torch`, `torchvision`) provides a pretrained image encoder and `torch.nn.TripletMarginLoss`.
- **scikit-learn** (`sklearn.model_selection.GroupShuffleSplit`) is one option for **group-aware splitting**, but our first experiment uses **explicit game assignments** for transparency. **SciPy is not the trainer.**
- **FiftyOne** is the audit and visual-error-analysis interface, not the numerical triplet-loss trainer.

Our current goal is an appearance **embedding**: different images of the same hockey player should get similar embeddings and images of different players should be farther apart. We are **not** retraining HockeyAI detection or training a new language model. A pretrained ResNet-18 with a new 128-dimensional embedding head is the initial baseline; this is a **pilot**, not a guaranteed production-grade re-identification model.

## Where data come from

Existing verified and remotely checksummed S3 archive:

```text
s3://ewnike-nhl-passing-networks-2026/identity_qc/g01_g07_post_qc_20261126_v1/
```

The verified local staging copy is expected at:

```text
~/Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1/
```

We use the **actual archive field names** in `verified_crops_manifest.csv`: `game_id`, `sihf_player_id`, `team_id`, `source_image`, `crop_file`, `qc_tags`, `detection_id`, and provenance columns. This file describes 8,510 currently verified player/goalie crops. The original full frames, uncertain identities, and all QC histories remain preserved elsewhere in the archive.

**Do not edit this manifest or original S3 archive.** The starter script writes split files under `local_artifacts/reid/triplet_baseline_v1/`.

## The game-held-out split

| Split | Games | Purpose |
|---|---|---|
| **Train** | G01–G05 | Update Re-ID model weights via triplet loss |
| **Validation** | G06 | Select/baseline-check the model during training |
| **Test** | G07 | Final untouched evaluation, once training decisions are frozen |

This is a **fixed** game-group partition. It avoids the serious leakage of splitting nearly identical frames of the same play at random. G07 contains changed rosters; some G07 identities may not occur in the G01–G05 training/gallery split. The test explicitly reports **identity coverage** and only calculates known-gallery top-1 accuracy on eligible known identities. This is a **closed-set** evaluation; it does not prove successful tracking or open-set player identification.

For the **initial clean-pilot split**, the script excludes images bearing: `qc_overlap`, `qc_on_bench`, `qc_player_on_bench`, `qc_exclude_bench`, `qc_exclude_severe_blur`, `qc_review_bbox`, `qc_video_occl`, `qc_timeclock`, `qc_identity_review`, or `qc_keep_challenging`. It also excludes crops clipped at image edges. **Exclusion is only from this training/validation/test subset; no archived crop is deleted or relabeled.** The split summary reports exclusion counts and player coverage. Later experiments can compare clean-only against harder examples using a new versioned split.

## Reusable code

Save `reid_triplet_baseline_v1.py` into:

```text
scripts/reid/reid_triplet_baseline_v1.py
```

From the repository root, in the `NHL-FiftyOne-3.12` Python environment:

**1. Inspect versions and make the split (no network training):**

```bash
python -c 'import torch, torchvision, sklearn; print("torch",torch.__version__,"torchvision",torchvision.__version__,"sklearn",sklearn.__version__)'
python -u scripts/reid/reid_triplet_baseline_v1.py split --verify-crop-hashes
```

**STOP and review** `local_artifacts/reid/triplet_baseline_v1/split_summary.json`. Check how many crops and identities are retained in each split and whether the held-out players have training-gallery identities. Do **not** advance before reviewing this.

**2. Train a small proof-of-execution pilot (after split passes):**

```bash
python -u scripts/reid/reid_triplet_baseline_v1.py train --epochs 2 --steps-per-epoch 40 --batch-size 12
```

This loads ImageNet-pretrained `torchvision.models.resnet18` weights (first use may download them), trains a 128-D L2-normalized embedding head with `torch.nn.TripletMarginLoss(margin=0.3)`, and saves `best_model.pt` selected on **G06 validation**. On Apple Silicon, PyTorch uses the `mps` device when available; otherwise it uses CUDA or CPU. Training on CPU may be considerably slower. The first run is a **pilot**, not a fully tuned training schedule. Re-running training into the same saved model file is prohibited by the script: use a new versioned work directory for further experiments.

The triplet sampler prefers a **positive from a different training game** when available; otherwise it uses a different crop of the same player. It prefers **negative players from the same team** when possible to prevent trivially learning only uniform colors. This is only a starting sampling policy; hard/semi-hard mining, augmentations, cross-camera validation, and class-balance experiments are possible next steps.

**3. Evaluate the frozen model on G07 only when ready:**

```bash
python -u scripts/reid/reid_triplet_baseline_v1.py test
```

Output: `test_metrics.json`, `test_predictions.csv`; both are non-overwriting. The model builds small player-gallery prototypes from G01–G05 and compares G07 crops by cosine similarity. Report both **gallery coverage** and **top-1 accuracy conditional on a matching gallery identity**. Also inspect performance by team, individual player, goalie versus skater, camera view, occlusion, and image quality before interpreting headline accuracy.

**Important:** The split is audited on a synthetic 8,510-row manifest and the encoder forward pass has been tested, but **the full train/evaluation routine has not been run against your Mac's genuine archive**. We must validate library compatibility and actual split statistics first.

## Player positions: a separate live-game pipeline

**Re-ID image training is not player-position tracking.** A model trained on still crops cannot reconstruct an accurate 25/30-FPS path or distinguish live footage from a replay by itself.

Our required live/replay gate is:

```python
def eligible_for_game_position(frame, segment):
    return (
        segment["status"] == "verified_live"
        and segment["clock_progression_verified"] is True
        and frame["rink_homography_verified"] is True
        and frame["event_time_verified"] is True
    )
```

The program that generates positions must **refuse to emit on-ice coordinates** unless its source video frame falls in a human-verified `verified_live` interval with a progressing **broadcast game clock**, a valid homography, and valid game-time alignment. Clock disappearance or replay graphics should trigger a hold for review; clock visibility alone is insufficient evidence. Referee reviews, replays, timeouts/stoppages, and unknown transitions are **excluded** from on-ice game-event coordinates. Do not reuse tracking IDs across replay or camera cuts.

For eligible frames, detect players on **continuous source video**, associate them with a stable identity supported by the Re-ID model and verified roster, estimate the skates/ice-contact point rather than box center, and map that pixel location into the rink coordinate system using the appropriate camera-specific homography. Store period, official game-clock time, video time, SIHF player ID, rink x/y, calibration quality, source IDs, and whether the action was live. Maintain a separate `live_video_intervals.csv` that is audited before generating the position log. This is **not yet implemented** and is deliberately independent of the `split/train/test` commands.

**Broadcast game-clock time, source video time, and Whisper transcript time are not interchangeable.** Our previously discovered G06 audio-timestamp discrepancy remains unresolved.

## Preserve reproducibility

- Keep the S3 archive, all seven original QC datasets, original images, and all original annotation checkpoints unchanged.
- Save split manifests, code, package versions, model weights, configuration, train/validation metrics, prediction CSV, and checksum reports separately and version them.
- Do not infer from 100% human-QC *coverage* that all crops are approved for training. The initial split excludes manually flagged quality problems but remains a pilot and may need independent evaluation.
- Before changing anything in the live video pipeline, complete the pending full FiftyOne restore test from S3.

## Documentation

Official references:

- PyTorch triplet loss: https://docs.pytorch.org/docs/stable/generated/torch.nn.TripletMarginLoss.html
- Torchvision ResNet18: https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.resnet18.html
- scikit-learn group splitting: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupShuffleSplit.html
- PyTorch Apple Silicon MPS: https://docs.pytorch.org/docs/stable/notes/mps.html
