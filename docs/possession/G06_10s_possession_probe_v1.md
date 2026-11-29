# G06 P1: teammate RBF-SVM 10-second possession probe

Status: **prepared and syntax/static-test validated; NOT yet executed on G06**.

## What is reused

The Python file incorporates **unmodified source definitions** from the attached `Hockey_G03_RBF_SVM_Single_Notebook (3).ipynb` (cells 6, 8, 10, 12):
- G01/G03 HockeyAI + BoT-SORT tracker integration with original SHA256 source guard.
- YOLO11s segmentation and silhouette selection with explicit rejected/ambiguous masks.
- ConvNeXt-Tiny `.keras` image feature extractor.
- RBF SVM 3-class model (`no_puck`, `stand_puck`, `moving_puck`).
- A conservative per-frame owner decision (unknown/ambiguous supported).

The **additive G06 CLI** uses G06 P1 video seconds **3.0–13.0** (first live period); 0.2-second inference sampling; CPU. This is MP4 time, not broadcast game-clock time. No confirmed camera-cut boundaries are supplied. All outputs are new and kept separate.

**Important security note:** The colleague-supplied `.joblib` uses pickle, which can execute Python when loaded. Run it only because you trust the source; the script intentionally does not deserialize that bundle during preflight.

## On your Mac

Copy `scripts/possession/g06_10s_possession_probe_v1.py` to the corresponding path in your repository (the ZIP is structured for `unzip -n ... -d .`). The original `RBF_SVM_Notebook_And_Files.zip` must remain in `~/Downloads` (or provide `--zip /exact/path.zip`). Keep existing `NHL-FiftyOne-3.12` and `nhl_passing_venv` untouched.

**1. First, preflight (read only):**

```bash
cd ~/Documents/github/nhl-passing-networks && ~/Documents/nhl_possession_probe_venv/bin/python scripts/possession/g06_10s_possession_probe_v1.py --preflight
```

**2. Dependencies (only in isolated `nhl_possession_probe_venv`, after preflight):**

Potential install plan: TensorFlow 2.21.0 (macOS arm64 Python 3.12 wheel), scikit-learn 1.9.1, original Keras nightly 3.16.0.dev2026102704, Ultralytics 8.4.191 and standard `numpy pandas pillow tqdm joblib opencv-python matplotlib` components. Because TensorFlow can also install a stable Keras version into the same import namespace, verify the reported `keras-nightly` version and actual model load before interpreting results. No auto-installs in the script.

**3. Run when dependencies pass:**

```bash
cd ~/Documents/github/nhl-passing-networks && ~/Documents/nhl_possession_probe_venv/bin/python -u scripts/possession/g06_10s_possession_probe_v1.py --run
```

Reads G06 P1 normalized MP4 and `local_artifacts/models/hockeyai/HockeyAI_model_weight.pt`; extracts **only four named model artifacts** from the teammate ZIP into a dedicated folder, preserving originals. Unmodified original tracker source is adapted in-memory to arbitrary frame counts (original hashes checked). Each result creates a new UTC-stamped run in `local_artifacts/possession_probe_G06_P1_v1/runs/`.

Output paths:
- `tracking/track_observations.csv` and `tracking/track_summary.csv`
- `possession/player_possession.csv` (raw probabilities and mask status)
- `possession/frame_possession.csv` (owner/unknown/ambiguous/no_owner decisions)
- `possession/review_template.csv` (human reviewer labels blank)
- Images/crops/tracking audit and provenance metadata.

## Evaluation policy

**Model output is NOT ground truth.** The notebook contains no G06 held-out annotated possession labels. Report candidate coverage and uncertainty, then visually review MP4 timestamps and owner boxes before calculating accuracy. A change in `owner_track_uid` does not prove a completed pass.

After first 10-second possession result, examine `tracking/track_summary.csv` to select one long, stable player track and measure track continuity, then attach jersey identity using existing G06 verified detections. Do not evaluate G07.

Source IP attribution: model and notebook supplied by teammate; source definitions preserved; adaptation generated for this controlled G06 pilot.
