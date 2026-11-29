# G04 — Identity QC Audit and Preservation

**NHL Puck Tracking & Passing Networks**
**Prepared:** 2026-11-23
**Status:** User reports that G04 human review is finished. **The completion audit and final export have not been executed on the user's Mac in this session.**

## Source-of-truth datasets and files

- Original collection dataset: `swiss_nl_g04_player_image_review_pilot_v1` (**do not edit**).
- Independent QC dataset: `swiss_nl_g04_identity_qc_20261119T072241_309058Z`.
- Source images (840) and original annotations are in the locally verified seven-game backup: `~/Documents/nhl-research-backups/G01_G07_identity_20261119T072241_309058Z/`.
- Original verified identities: **1,243**. This is the QC coverage denominator, not the total number of HockeyAI detections.
- QC operator: `fiftyone_g04_qc_identity_review/review_g04_qc_identity`.
- A previously flagged detection may not be player #22: **`6af7c5b85f085bcde80b9296`**. The audit displays its saved identity and last QC action. Verify it visually before declaring the dataset definitively ready for training.

## Script 1 — Read-only G04 completion audit

File: `scripts/diagnostics/audit_g04_qc.py`

```bash
python -u scripts/diagnostics/audit_g04_qc.py
```

This scans the existing **QC copy** without changing it and reports:

- player/goalie detection totals and current `verified`, `uncertain`, `unverified` statuses;
- count and percentage of originally verified identities with QC history;
- final decisions (`confirm`, `correct`, `uncertain`) and all historical decisions;
- each `qc_...` label tag, including overlap and bench/occlusion flags;
- training approval count and consistency problems;
- individual detection IDs that were skipped;
- current record of the previously flagged #22 crop.

Required successful ending: `STATUS: PASS — G04 QC REVIEW COVERAGE VERIFIED` (1,243 of 1,243). If it reports `REVIEW REQUIRED`, **do not export yet**; review the missed observations with Script 2, then rerun the audit. The script exits with a nonzero status on failed audit.

## Script 2 — Reopen only any missed crops

File: `scripts/diagnostics/launch_g04_remaining_qc.py`

```bash
python -u scripts/diagnostics/launch_g04_remaining_qc.py
```

Stop any FiftyOne process using port 5151 before launching. The script derives the missing crops from the dataset; it does not assume a particular number will be missing. It selects patches by their original detection IDs and checks that exactly those patches are displayed. Use **G04 QC: Review or Correct Identity** to complete their decisions, then rerun Script 1.

## Script 3 — Save a final G04 QC checkpoint

File: `scripts/diagnostics/export_g04_qc_checkpoint.py`

**Only after the audit passes**, pause new QC saves and run:

```bash
python -u scripts/diagnostics/export_g04_qc_checkpoint.py
```

The exporter performs its own independent 100%-review gate against the **original 1,243 verified detection IDs**, checks that the QC detection population/classes agree with the production dataset, checks annotation histories and training approvals, and compares the untouched production dataset to its November 19 backup snapshot. It does **not** require predetermined final correction/tag counts, which are unknown until the audit runs.

It then creates a new timestamped folder under:

`local_artifacts/fiftyone_exports/G04/g04_qc_final_<timestamp>/`

with:

1. `fiftyone_native/metadata.json` and `samples.json`: complete native FiftyOne annotation export, **without copying media bytes**;
2. `qc_sample_records_canonical_extended_json.json`: all sample records, original label IDs, corrected identities, QC tags, and full audit histories;
3. `qc_checkpoint_manifest.json` and `.sha256` checksum file; SHA-256 hashes for the native and canonical files.

It rereads the exported files, checks their hashes, then reloads QC and production datasets to confirm both are unchanged. A partly written directory stays marked `INCOMPLETE` for investigation. It never overwrites earlier checkpoint folders.

**Known preservation limitations:** This is an **annotation checkpoint** relying on the already verified local image backup. It is not a MongoDB dump, and it does not create a second copy of the JPEGs. A separate restore test and a verified off-device image/archive copy remain **not completed**. The #22 visual follow-up cannot be verified by software alone; the checkpoint records the crop information but does not certify its identity.

## Methodology safeguards

Retain the original image even if overlapping skaters, blur, bench footage, or an obstruction makes a crop unsuitable for clean Re-ID training. Identity correction decisions are separate from image-quality tags. Keep corrected identities and their previous assignments in `qc_history_json`. No game’s original collection annotations are modified by this procedure, and training approval remains disabled.

## How to save these scripts to the repository

Place the three `.py` files under `scripts/diagnostics/` and this manual under `docs/checkpoints/`. Keep checkpoints and full image backups outside Git; do not commit the media archive. Run one terminal command at a time and keep the final audit and checkpoint output in your project log.
