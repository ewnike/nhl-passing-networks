# G06 P1 — Uniform-color team inference + frozen Re-ID pilot (v1)

**Status:** additive, read-only experiment prepared; independent synthetic color smoke test and pilot CSV audit passed. **Actual G06 image results have not been computed here:** the user's local crop archive and V2 weights are on the Mac. Do not report accuracy gains until its output is inspected.

## Research question

Can a simple, **image-predicted team identity** derived from G06 jersey color improve frozen V2 player Re-ID on the **same 216 clean skater crops** used in the verified three-minute on-ice oracle test?

This extends but **does not modify** `scripts/reid/evaluate_g06_p1_onice_oracle_v1.py`. It requires the original 90-event pilot CSV data, the previously frozen G01–G05 / G06 split and model, verified local crop archive, and roster. No G07 JPEGs are opened, no training occurs.

## Game-specific observations, provided by researcher

- **FRI (Fribourg):** blue jersey and blue helmet.
- **HCD (HC Davos):** yellow jersey and generally a white helmet, **except the top scorer**.
- Color classifier intentionally samples **upper torso jersey** region only, not helmet. It therefore does not assume all HCD helmets are white. It also avoids interpreting white ice or white helmets as a team feature.
- These uniform assignments are explicitly **G06 specific**. Do not apply them to other games without verifying their uniforms.

## Experimental design

1. Import original pilot's read-only CSV validation, MP4-to-game-clock mapping, 1-second substitution boundary guard, and 216-crop eligibility filter.
2. Verify original frozen V2 SHA-256, split metadata, archive manifest, and previously reported G06 performance (264/1,045; on the same pilot 58/216 unrestricted, 61/216 active roster, 64/216 team oracle roster, 115/216 ten-on-ice oracle, and 124/216 five-on-ice plus true-team oracle).
3. Compute original G01–G05 appearance gallery and G06 validation embedding scores using **the unchanged model**, just as original evaluator does.
4. For each **selected G06 skater crop**, compute color fraction in normalized upper-torso rectangle `x=0.18–0.82`, `y=0.20–0.62`. The frozen HSV rules are:
   - FRI blue: hue 180–260 degrees, saturation >=0.24, value >=0.10.
   - HCD yellow: hue 38–78 degrees, saturation >=0.30, value >=0.26.
   - A winner must cover at least 8.5% of that crop region, lead by at least 5.5 percentage points, and have >=1.9x the runner-up proportion. Otherwise output `UNKNOWN` (abstention).
5. Compare predicted team to the verified QC team **only after predicting**, yielding a confusion matrix and coverage. No ground-truth team label is supplied to the pixel classifier or candidate selection. The original team-oracle scores remain as a ceiling for direct comparisons.
6. Evaluate frozen V2 top-1 on **exactly the same 216 crops** under seven pools:

| Method | Selection |
|---|---|
| `unrestricted_45` | Full cross-game identity gallery |
| `active_roster_38` | G06 positive-TOI roster |
| `roster_plus_oracle_team` | Official roster + true QC team (oracle) |
| `roster_plus_predicted_color_team` | Official roster + color-predicted team; UNKNOWN falls back to 38 |
| `ten_on_ice_oracle` | Human G06 shift-derived 10-skater pool |
| `ten_on_ice_plus_predicted_color_team` | Shift-derived 10, narrowed to 5 using color prediction; UNKNOWN retains all 10 |
| `five_on_ice_plus_oracle_team` | Shift-derived 10, narrowed to true team (oracle upper bound) |

The run reports wrong non-UNKNOWN team gates that exclude the true player, and counts **both corrected errors and newly induced errors** from predicted team color relative to 10-on-ice oracle. A color gate can worsen accuracy, unlike a perfect oracle gate.

## Install (additive, no overwrites)

From the project repository root, with `NHL-FiftyOne-3.12` active:

```bash
unzip -n ~/Downloads/G06_P1_Uniform_Color_ReID_Addon_v1.zip -d . && python -u scripts/reid/evaluate_g06_p1_uniform_color_v1.py
```

Run the above command from `~/Documents/github/nhl-passing-networks`. The archive contains **only new paths**, leaving existing evaluator, snapshots, datasets and weights unchanged. If an identically named v1 file already exists, `unzip -n` **skips rather than overwrites it**, so stop and investigate the discrepancy rather than silently replace an existing experiment.

Optional synthetic check (no G06 photos, checkpoints, or GPU):

```bash
python scripts/reid/evaluate_g06_p1_uniform_color_v1.py --self-test
```

Optional pilot data audit (no model or crop images):

```bash
python scripts/reid/evaluate_g06_p1_uniform_color_v1.py --pilot-only
```

## Boundaries and limitations

- This is an HSV color-rule baseline, **not** a trained team classifier or an automatic jersey-number recognizer.
- Skater crop detection/verification is inherited from the original G06 image QC; goalie identity-locking is **separate**.
- Jersey hue could be obscured by back numbers, overlays, boards, shadows, compression, arms, or other players. The script measures failures and abstentions explicitly.
- The shift-derived on-ice pool is **manual oracle input**. This experiment does **not** automate shifts, tracks, clock synchronization, or the mapping of `track_id -> sihf_player_id`.
- No threshold search or parameter optimization against the held-out 216 G06 images. If fixed rules perform poorly, use a separate calibration set and a distinct G06 evaluation split; do not retrofit and report a tuned test result as unbiased.
- G07 remains withheld. Never open G07 crop JPEGs for development or threshold tuning.
- Read-only script, prints to stdout; it neither saves evaluations nor changes any video, JPEG, FiftyOne sample, S3 object, model, or CSV.

## Interpretation

The decisive results are (a) team-color precision and coverage, (b) change in top-1 identity accuracy from `ten_on_ice_oracle` to `ten_on_ice_plus_predicted_color_team`, and (c) false hard-gate count. A high-precision color predictor could supply team identity to the lineup-constrained Re-ID system. A wrong confident team prediction would make the true player impossible to identify, so operational deployment should include confidence, review, and track consistency rather than blind hard-gating.
