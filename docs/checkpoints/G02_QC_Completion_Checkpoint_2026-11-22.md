# G02 Identity Quality Control — Completion Checkpoint

**Checkpoint date:** 2026-11-22
**Research project:** NHL Puck Tracking & Passing Networks
**Status:** **QC coverage PASS; final export pending**

## Exact dataset and source

- FiftyOne QC dataset: `swiss_nl_g02_identity_qc_20261119T072241_309058Z`
- Original collection dataset: `swiss_nl_g02_player_image_review_pilot_v1`
- Source backing media and pre-QC annotations: `~/Documents/nhl-research-backups/G01_G07_identity_20261119T072241_309058Z`
- G02 QC was created as an independent dataset from that pre-QC backup. Its QC annotations live in the FiftyOne database until a final export is created.

## Read-only audit reported by the user

| Check | Result |
| --- | ---: |
| Image samples | 840 |
| Player + goalie detections | 6,717 |
| Player detections | 6,168 |
| Goalie detections | 549 |
| Originally verified observations | 1,179 |
| Originally verified with QC history | **1,179** |
| Remaining without QC history | **0** |
| QC coverage | **100.0%** |
| Current verified | 1,167 |
| Current uncertain | 12 |
| Current unverified | 5,538 |
| Final decisions — confirm | 1,163 |
| Final decisions — correct | 4 |
| Final decisions — uncertain | 12 |
| Total QC history entries, including repeat decisions | 1,191 |
| Training-approved detections | 0 |
| QC history inconsistencies | **0** |

Quality tags (not mutually exclusive): `qc_identity_corrected=4`, `qc_identity_ok=1163`, `qc_identity_review=12`, `qc_on_bench=31`, `qc_overlap=98`, `qc_timeclock=2`, `qc_video_occl=4`.

The **100% review result covers the 1,179 originally verified detections**, not all 6,717 player/goalie detections. The 12 uncertain labels remain preserved; no images were deleted.

## Next: non-destructive final export

**Do not re-run collection, detector inference, or QC dataset creation.** Stop submitting identity decisions during export.

The prior G02 exporter contained a **backup-path typo** (`G02_G07_identity_...`). A repaired version, `export_g02_qc_checkpoint_v2.py`, references the **actual** verified backup directory `G01_G07_identity_...` and requires the exact completed audit counts before exporting.

Put the repaired script under `scripts/diagnostics/`, then from the repository root with the `NHL-FiftyOne-3.12` environment active:

```bash
python -u scripts/diagnostics/export_g02_qc_checkpoint_v2.py
```

Successful output must report `PASS — G02 QC CHECKPOINT WRITTEN` and print the new timestamped checkpoint folder and SHA-256 manifest hash under `local_artifacts/fiftyone_exports/G02/`. **The script is syntax-checked, but has not yet been run against the user's MacBook dataset.** It refuses a mismatch and never overwrites an existing final-export folder.

Its export includes FiftyOne native annotation JSON, a canonical Extended JSON snapshot, QC decision history, label tags, and manifest/checksums. JPEGs remain in the existing **G01–G07 backup** and are referenced rather than recopied. Do not move or delete that backup.

## Preservation work remaining

1. Run the repaired **G02 final QC export** and verify the resulting PASS/manifest hash.
2. Perform a non-destructive **G02 restore test** in a new, separate dataset; compare annotations and counts against exported checkpoint.
3. Verify an **off-device copy** of the G01–G07 image backup plus the final G01 and G02 QC checkpoints. Local copy does not protect against loss of the MacBook.
4. After safeguarding G02, prepare G03's QC copy and per-game correction operator. Keep production datasets unchanged unless a separately audited promotion plan is approved.

## Research safeguards

- Distinguish identity correctness from crop suitability (`qc_overlap`, occlusions, bench, etc.).
- Do not delete blurred or overlapping images wholesale.
- Maintain append-only QC history and keep the original collection datasets untouched.
- Training approval remains **false** until deliberate dataset selection.
