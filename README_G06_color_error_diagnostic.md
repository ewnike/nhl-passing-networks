# G06 P1 Uniform-Color Error Diagnosis — v1

This add-on **does not change** `evaluate_g06_p1_uniform_color_v1.py`. It reuses the frozen Re-ID V2 checkpoint, G01–G05 gallery and the exact 216 G06 pilot crops. It reproduces the full aggregate evaluation and, immediately after evaluating the HSV torso colors, prints each misclassified non-UNKNOWN sample with its SIHF player ID, roster name/jersey when available, G06 MP4 second, crop path, and FRI-blue/HCD-yellow pixel fractions.

It should print exactly **4 `COLOR_ERROR:`** entries, all actual `HCD`, predicted `FRI`; if they differ, stop and audit before proceeding. This identifies if all four errors involve one player or different players. The top-scorer's distinctive helmet is *not inspected* by this classifier; the test uses upper torso pixels. Goalies are excluded by `detection_class == player`.

Single command from the repository root after downloading the zip to `~/Downloads`:

```bash
cd ~/Documents/github/nhl-passing-networks && unzip -n ~/Downloads/G06_Color_Error_Diagnostic_v1.zip -d . && python -u scripts/reid/inspect_g06_p1_color_errors_v1.py
```

Read-only evaluation. No training, no modifications to checkpoints, source video, FiftyOne, or S3, and no opening G07 JPEGs. Output is console-only.
