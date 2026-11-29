# G05 — Identity Quality Control Completion and Export Checkpoint

**Project:** NHL Puck Tracking & Passing Networks
**Prepared:** 2026-11-24
**Status:** QC human-review coverage **PASS**; final annotation export **not yet run**

## 1. Final audited G05 results

The following figures were reported by the saved G05 QC completion audit. They reflect the **independent QC working copy**, not a reassignment of identities in the original production dataset.

| Metric | Audited result |
|---|---:|
| Dataset | `swiss_nl_g05_identity_qc_20261119T072241_309058Z` |
| Image samples | 840 |
| Player detections | 5,782 |
| Goalie detections | 486 |
| All player/goalie detections | 6,268 |
| Originally verified, and now reviewed | **1,247 / 1,247 (100%)** |
| Final confirm decisions | 1,232 |
| Final correct decisions | 4 |
| Final uncertain decisions | 11 |
| Current verified identities | 1,236 |
| Current uncertain identities | 11 |
| Still unverified detections | 5,021 |
| Total history actions, including repeat reviews | 1,262 |
| `qc_identity_ok` tags | 1,232 |
| `qc_identity_corrected` tags | 4 |
| `qc_identity_review` tags | 11 |
| `qc_overlap` tags | 122 |
| QC histories / roster inconsistencies | **0** |
| Training approvals | **0** |

**Meaning of 100%:** all **1,247 formerly verified** player observations have been individually reviewed. This does not mean the other 5,021 originally unverified HockeyAI boxes have been given player identities.

### Confirmed G05 identity correction

- Detection ID: `6afb3771bee4d3d2700fb77c`
- Original: **#70 Enzo Corvi**, SIHF `143575`
- Corrected to: **#55 Calle Andersson**, SIHF `322236`
- Image: `G05/frames/P1_player_review_1fps/frame_000083.jpg` (in the verified backup tree)
- QC label tag: `qc_identity_corrected`
- Read-only audit of the correction history: **PASS**.

## 2. Reusable export script

File: `export_g05_qc_checkpoint.py`
Recommended repo location: `scripts/diagnostics/export_g05_qc_checkpoint.py`.

This was adapted from the **G04 exporter that already completed successfully**, and its Python syntax has been checked. It has **not** yet been executed against G05 on the MacBook.

From the project repo root, activate `NHL-FiftyOne-3.12`. **Pause all annotation saves while exporting.** If downloaded into `~/Downloads`, run exactly:

```bash
cd ~/Documents/github/nhl-passing-networks && \
test ! -e scripts/diagnostics/export_g05_qc_checkpoint.py && \
cp ~/Downloads/export_g05_qc_checkpoint.py scripts/diagnostics/ && \
python -u scripts/diagnostics/export_g05_qc_checkpoint.py
```

The `test ! -e` guard prevents overwriting an existing script. If it stops because that path exists, inspect the existing file rather than deleting or replacing it blindly.

Expected success line:

```text
STATUS: PASS — G05 QC CHECKPOINT WRITTEN
```

The exporter should create a uniquely timestamped folder under:

`local_artifacts/fiftyone_exports/G05/g05_qc_final_<UTC_TIMESTAMP>/`

and report the exact directory and `qc_checkpoint_manifest.json` SHA-256. Save those two values in the project checkpoint documentation.

## 3. Preservation and validation gates

The exporter performs these checks **before** writing a new final checkpoint:

1. Confirms the G05 QC and original collection datasets exist and contain 840 images each.
2. Checks the existing seven-game image backup is present and its manifest matches its verification marker.
3. Compares the original production G05 sample-record digest against the November 19 backup snapshot.
4. Confirms that original and QC detection IDs, classes, and originally verified population agree.
5. Requires all 1,247 originally verified identities to have complete QC histories, with current status/identity matching the final history record.
6. Requires **the exact audited G05 counts** listed above; a subsequent edit requires fresh review rather than silently saving mismatched figures.
7. Independently checks the #70 → #55 Andersson correction and `qc_identity_corrected` tag.
8. Prevents training approval from being silently set.

It writes a new native FiftyOne export and canonical Extended JSON snapshot with original sample/detection IDs, an integrity manifest, and SHA-256 checksums. Its checkpoint is marked `INCOMPLETE` until all read-back checks pass.

**Original G05 labels are not changed by this exporter.** Media is **not** copied again: the JPEG files are referenced from the verified seven-game backup.

## 4. The external dependency and unfinished safeguards

This checkpoint **does not constitute a full restore test or an off-device backup**.

Existing image archive:

`~/Documents/nhl-research-backups/G01_G07_identity_20261119T072241_309058Z/`

Keep this archive unchanged. The original seven-game backup copied **6,371 images** and passed its file checksums. An independent restoration test and a second, off-device verified copy are still pending. Do not delete or move the backup media until restoration has been tested and any dependent paths updated.

## 5. Next tasks

After export reports PASS:

1. Capture the new G05 checkpoint directory and manifest SHA-256 in the project log.
2. Prepare independent **G06** QC dataset from the existing verified seven-game backup (G06 collection count: 1,202 previously verified observations).
3. Configure the proven G05 QC correction operator for G06 and perform one confirmation save/read-back before broad review.
4. Keep restore tests and off-device backup verification on the preservation checklist.

**Research method:** Preserve full frames and all original detections. Do not discard blurry or overlapping identity evidence automatically. Keep verified identity decisions separate from crop training suitability; `qc_overlap` marks a potentially contaminated appearance crop, not an incorrect identity by itself.
