# G03 — Identity Quality Control Completion and Export Checkpoint

**Project:** NHL Puck Tracking & Passing Networks
**Date:** 2026-11-22
**Status:** Human QC complete; final G03 export prepared but **not yet run on the Mac**.

## Verified G03 review results

The read-only audit for `swiss_nl_g03_identity_qc_20261119T072241_309058Z` reported:

| Measure | Confirmed count |
| --- | ---: |
| Image samples | 1,031 |
| Player detections | 7,547 |
| Goalie detections | 707 |
| Total player/goalie detections | 8,254 |
| Originally verified observations | 1,156 |
| Originally verified observations with QC history | **1,156** |
| Review coverage | **100.0%** |
| Final confirmations | 1,151 |
| Final identity corrections | 3 |
| Final uncertain decisions | 2 |
| Current identity status — verified | 1,154 |
| Current identity status — uncertain | 2 |
| Current identity status — unverified | 7,098 |
| Total QC history entries, including repeats | 1,161 |
| Overlap tags (`qc_overlap`) | 104 |
| Bench tags (`qc_on_bench`) | 2 |
| Training-approved detections | 0 |
| Unreviewed verified/uncertain detections | 0 |
| History inconsistencies | 0 |

The G03 human review is complete **for the 1,156 identities originally verified during collection**. It is not a review of all 8,254 player/goalie detections. The source image library remains unchanged. The two observations marked uncertain retain their evidence and audit history; no images should be deleted solely because they are blurry or have overlapping skaters.

## Dataset locations

- **Production collection (leave unchanged):** `swiss_nl_g03_player_image_review_pilot_v1`
- **Independent QC working copy:** `swiss_nl_g03_identity_qc_20261119T072241_309058Z`
- **Local verified image/annotation backup:** `~/Documents/nhl-research-backups/G01_G07_identity_20261119T072241_309058Z/`
- **G03 checkpoint destination:** `local_artifacts/fiftyone_exports/G03/g03_qc_final_<UTC timestamp>/`

## Export instructions

First, download `export_g03_qc_checkpoint.py` and place it in your repository's `scripts/diagnostics/` directory. Do not overwrite an existing file without checking it. Stop adding new QC decisions during export, but the FiftyOne app may remain open.

From the repository root, with `NHL-FiftyOne-3.12` activated:

```bash
python -u scripts/diagnostics/export_g03_qc_checkpoint.py
```

The script is adapted from the G02 exporter that already passed on the Mac. It validates the image count, detection classes, QC actions, tag totals, history consistency, and absence of training approvals **before** exporting. It checks that the original G03 production sample records still match the verified pre-QC backup. It then writes a timestamped checkpoint, a native FiftyOne export (`export_media=False`), a canonical Extended JSON snapshot with original sample/detection IDs, an integrity manifest, and SHA-256 hashes. It verifies written data against disk and rereads the production and QC datasets to detect changes made during export.

Expected terminal ending:

```text
G03 — FINAL QC CHECKPOINT
Native FiftyOne annotation export: PASS
Canonical sample-record snapshot: PASS
Export checksums: PASS
Original production G03 dataset: UNCHANGED
QC dataset: UNCHANGED
Image files: REFERENCED FROM EXISTING VERIFIED BACKUP (not recopied)
Restore test: NOT YET RUN
Off-device copy: NOT VERIFIED
STATUS: PASS — G03 QC CHECKPOINT WRITTEN
```

**Do not claim the checkpoint exists until the command reports PASS.** A partial run may leave a new folder marked `INCOMPLETE`; preserve that folder for investigation, and never overwrite an earlier checkpoint.

## Preservation limits and next steps

This checkpoint does **not** copy JPEG bytes or constitute a full MongoDB backup. It references the independently verified seven-game image backup, which must be retained. A **restore test into a separate dataset** and **off-device verified copy** of the image backup and checkpoints remain outstanding. Once the G03 exporter passes, prepare the independent G04 QC working copy and game-specific correction plugin. Do not edit the G01–G03 final checkpoints or original collection datasets.
