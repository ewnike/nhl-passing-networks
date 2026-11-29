# G07 Identity QC — Completion and Final Checkpoint

**Project:** NHL Puck Tracking & Passing Networks
**Checkpoint date:** 2026-11-26
**Game:** Swiss National League Finals, G07
**Status:** Human identity quality control completed and independently audited; **final G07 checkpoint export not yet executed as of preparation of this document.**

## 1. Verified G07 QC completion audit

Source: user-reported output from `scripts/diagnostics/audit_g07_qc.py`. These are verified audit outputs, not invented export results.

| Measure | Result |
|---|---:|
| QC image samples | 1,140 |
| Period 1 / Period 2 | 900 / 240 |
| HockeyAI player detections | 7,310 |
| HockeyAI goalie detections | 597 |
| Total player + goalie detections | 7,907 |
| Originally verified identity observations | 1,269 |
| Originally verified identities with QC decisions | **1,269** |
| QC coverage | **100%** |
| Current verified identities | 1,268 |
| Marked uncertain | 1 |
| Never-verified detections remaining | 6,638 |
| Final `confirm` decisions | 1,268 |
| Final `uncertain` decisions | 1 |
| Final `correct` decisions | 0 |
| **All QC actions** (including repeat reviews) | 1,283 |
| Confirm actions in complete histories | 1,275 |
| Correction actions in complete histories | **7** |
| Uncertain actions in complete histories | 1 |
| `qc_overlap` tags | 155 |
| Training-approved detections | 0 |
| QC history/roster inconsistencies | **0** |
| Unreviewed identity observations | **0** |

**Important nuance:** The **seven corrections are intermediate actions in the QC history**, while the final actions on those detections are confirmations. Export must preserve every history event, not just the latest action. Thus `final correct = 0` does **not** mean `zero corrections were made`.

**G07 team side:** home HC Davos; away Fribourg-Gottéron. Current verified observations: home 679, away 589.

## 2. Dataset and media provenance

**QC dataset (persistent, independent):**

`swiss_nl_g07_identity_qc_20261119T072241_309058Z`

**Unmodified original production dataset:**

`swiss_nl_g07_player_image_review_pilot_v1`

**Verified local image/annotation backup:**

`~/Documents/nhl-research-backups/G01_G07_identity_20261119T072241_309058Z/`

The G07 review includes the original P1 and P2 1-FPS images and the 300-image G07 P1 extension (`G07_P1_extra_600_900`). All 1,140 source images were included in the earlier seven-game backup. **The QC export references the backup media; the JPEG bytes are not recopied.** Keep the entire backup directory intact for restoration.

## 3. Safe export procedure

The exporter is a reusable Python file named `export_g07_qc_checkpoint.py`, intended for placement under `scripts/diagnostics/` in the repository. It was adapted from the G06 exporter that completed successfully, with G07-specific counts and safeguards. **It has been syntax checked but has not yet executed against the MacBook's FiftyOne database at the time this document was generated.**

First, ensure the corresponding G07 audit passes:

```bash
python -u scripts/diagnostics/audit_g07_qc.py
```

Then pause all FiftyOne annotation saves, copy the downloaded script into your repository and execute it:

```bash
cd ~/Documents/github/nhl-passing-networks && \
test ! -e scripts/diagnostics/export_g07_qc_checkpoint.py && \
cp ~/Downloads/export_g07_qc_checkpoint.py scripts/diagnostics/ && \
python -u scripts/diagnostics/export_g07_qc_checkpoint.py
```

If the file is already installed in the repository, the guard stops rather than overwriting it; in that case inspect the existing file before using `python -u scripts/diagnostics/export_g07_qc_checkpoint.py`.

### Export validations

The script requires G07's exact audited population and validates:

- QC dataset persistence and 1,140 total images (900 P1, 240 P2), 7,907 player/goalie detections.
- 1,269 originally verified detection IDs and **100% QC history coverage**.
- Official G07 SIHF roster membership, team, player name, and jersey matching.
- Original production sample records matching the November 19 backup snapshot.
- Original detection IDs, classes, and bounding boxes unchanged in the QC copy.
- Audit history first/last identity consistency, unique available action UUIDs, action tags, and no training approval.
- The **seven intermediate corrections** and 1,283 total history actions as verified by audit.
- 155 `qc_overlap` labels, 1 uncertain, 1,268 current verified identities.
- An unchanged QC and production snapshot after export finishes.

### Export contents

The script creates a new, non-overwriting directory:

`local_artifacts/fiftyone_exports/G07/g07_qc_final_<UTC timestamp>/`

Expected files:

- `fiftyone_native/metadata.json` and `samples.json` — native FiftyOne annotation export, **without duplicating media**.
- `qc_sample_records_canonical_extended_json.json` — full sample/detection records, including IDs, tags, QC histories, current identities.
- `qc_review_decisions.csv` — one row per 1,269 reviewed detection; **the complete intermediate history remains in the native/JSON exports**, not fully in this summary CSV.
- `qc_checkpoint_manifest.json` and `.sha256` — export inventory, statistics and SHA-256 integrity hashes.

An `INCOMPLETE` marker is created during export. If the run stops or throws an exception, **do not assume the partial folder is valid**; report the error, do not delete, replace, or blindly rerun with changes.

Expected successful ending:

`STATUS: PASS — G07 QC CHECKPOINT WRITTEN`

Record the exact new checkpoint path and manifest SHA-256 from the terminal output.

## 4. Seven-game milestone (after G07 export succeeds)

| Game | Originally verified observations reviewed | QC export status before G07 run |
|---|---:|---|
| G01 | 1,327 | Saved locally with checksums |
| G02 | 1,179 | Saved locally with checksums |
| G03 | 1,156 | Saved locally with checksums |
| G04 | 1,243 | Saved locally with checksums |
| G05 | 1,247 | Saved locally with checksums |
| G06 | 1,202 | Saved locally with checksums |
| G07 | 1,269 | Human QC complete; **export pending** |
| **Total** | **8,623** | **7/7 human reviews complete** |

All games use a distinct QC working dataset to preserve the original production collection and its existing image backup. We did not delete blurry, overlapping, bench or otherwise challenging observations as part of QC; exclusion from a future clean Re-ID selection will be based on separate quality evidence and explicit rules.

## 5. Outstanding preservation and research work

1. **G07 export**, followed by read-back/checksum confirmation.
2. **Independent restoration tests** of saved QC checkpoints in separate test datasets (not yet established for all seven games).
3. **Verified off-device backup** of the local image library and final QC exports to the existing project S3 bucket; S3 upload/verification is **not yet performed for these checkpoints**.
4. Full seven-game dataset and QC evaluation; build a *selection* of clean Re-ID examples without deleting the evidence library.
5. Separate live-versus-replay classification: use visible/counting game clock, period/video time and transitions to prevent duplicate tracks/events from replays. Clock visibility is evidence, not an infallible rule.
6. Existing-language-model-assisted commentary extraction and FiftyOne passing-event verification for Scott and Zach remain a separate pipeline and do not require training an LLM.

**Avoid merging QC changes back into production automatically.** Preservation and explicit review of proposed merges come first.
