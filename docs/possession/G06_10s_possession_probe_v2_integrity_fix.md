# G06 P1 possession probe v2 — original tracker SHA-256 integrity repair

## What happened

The v1 package accidentally indented the entire embedded original Stage 6D3 tracking source while assembling the standalone Python file. Python triple-quoted strings preserve that indentation, so the source SHA-256 differed from the hard-coded value copied from the teammate's original notebook. The `load_tracker_script` function correctly raised `ValueError: Embedded original tracker source changed` before tracking began. This does **not** indicate failure of HockeyAI, BoT-SORT, TensorFlow, or the RBF SVM.

The original `Hockey_G03_RBF_SVM_Single_Notebook (3).ipynb`, cell 8, extracted directly from the uploaded `RBF_SVM_Notebook_And_Files.zip`, was used to restore the original tracking source **verbatim**. Recovered source SHA-256: `e085280d60d8e9679965ccf7d75dcf948d18c5e8091269e97a79aec03624c53c`.

## v2 changes

- Restores **exact original tracker source** (byte-for-byte UTF-8 string equality) from teammate notebook cell 8. Embedded SHA-256 matches.
- Does **not** remove or bypass the integrity check. Early integrity validation now occurs before any model staging or MP4 frame extraction.
- Adds `--verify-source`, a read-only checksum and AST inspection mode that never loads a model.
- Changes only the isolated output root from `local_artifacts/possession_probe_G06_P1_v1` to `local_artifacts/possession_probe_G06_P1_v2`. Existing v1 files remain untouched.
- Other tracking, segmentation, feature extraction, RBF SVM inference, and video input behavior remain the same as in v1.

## Run commands (one at a time)

With the already-available `~/Documents/nhl_possession_probe_venv/bin/python`:

```bash
cd ~/Documents/github/nhl-passing-networks && unzip -n ~/Downloads/G06_P1_10s_Possession_Probe_v2_Source_Integrity_Fix.zip -d . && ~/Documents/nhl_possession_probe_venv/bin/python scripts/possession/g06_10s_possession_probe_v2.py --verify-source
```

Only after `TRACKER SOURCE VERIFICATION: PASS`, try:

```bash
cd ~/Documents/github/nhl-passing-networks && ~/Documents/nhl_possession_probe_venv/bin/python scripts/possession/g06_10s_possession_probe_v2.py --run --start 3 --end 13
```

## Expected first-stage validation

- Embedded tracker SHA-256 is `e085280d60d8e9679965ccf7d75dcf948d18c5e8091269e97a79aec03624c53c`.
- Exactly three frame-count checks in the original `main()` require the existing minimal AST adaptation from fixed G01 750 frames to the G06 probe frame count.
- The original source notebook ZIP, the HockeyAI detector weights, G06 video, G07 test data, FiftyOne production datasets and S3 sources are never modified.
- Some v1 output (model copies, source-frame JPEGs) may remain from the aborted run. Do not remove without verifying their location and retention requirements.
- The `--run` stage loads the trusted teammate's `joblib` pickle checkpoint; this was already disclosed in v1 and is not used by `--verify-source`.

We still need to inspect any possession output against video before counting true ownership or passes. A track ID is not a player ID.
