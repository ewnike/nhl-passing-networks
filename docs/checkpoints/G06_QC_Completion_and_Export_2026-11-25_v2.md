# G06 — Identity Quality Control Completion & Export Procedure

**Project:** NHL Puck Tracking & Passing Networks
**Prepared:** 2026-11-25
**Status:** **Final read-only G06 QC audit PASSED: 100% coverage, zero history/roster inconsistencies.** The final annotation export is **not yet reported complete**; run Section 3 before declaring the G06 checkpoint saved.

## Verified final QC audit — November 25, 2026

The user ran `python -u scripts/diagnostics/audit_g06_qc.py` after reviewing the final five missed crops, with the following confirmed output:

| Metric | Final verified result |
|---|---:|
| QC dataset image samples | 840 |
| Player detections | 6,544 |
| Goalie detections | 593 |
| Total player/goalie detections | 7,137 |
| Originally verified observations requiring QC | 1,202 |
| Reviewed with QC histories | **1,202** |
| Missing QC histories | **0** |
| QC review coverage | **100.0%** |
| Final confirm decisions | 1,196 |
| Final correct decisions | 5 |
| Final uncertain decisions | 1 |
| Current verified identities | 1,201 |
| Never verified detections | 5,935 |
| Total QC history entries (including repeats) | 1,206 |
| `qc_identity_ok` tags | 1,196 |
| `qc_identity_corrected` tags | 5 |
| `qc_identity_review` tags | 1 |
| `qc_overlap` tags | 156 |
| Training-approved detections | 0 |
| History/roster inconsistencies | **0** |

Current verified identities by team: **Fribourg (home) 647; Davos (away) 554**. These sum to 1,201; the one uncertain observation is excluded from the active verified total.

**Audit result:** `STATUS: PASS — G06 QC REVIEW COVERAGE VERIFIED`.

**Next action:** Run the G06 exporter in Section 3, pausing annotation saves. Record its new timestamped export path and SHA-256 in this document after a successful run. The earlier five-missed-crop figures below remain as a historical pre-final checkpoint, not the latest totals.

---

## 1. Where we left off

The G06 independent QC workstation was restored from the November 19 seven-game backup and its `G06 QC: Review or Correct Identity` plugin was installed and tested with a successful `confirm` save.

| Item | Recorded result |
|---|---|
| Independent QC dataset | `swiss_nl_g06_identity_qc_20261119T072241_309058Z` |
| Original collection dataset | `swiss_nl_g06_player_image_review_pilot_v1` |
| QC media samples | 840 |
| HockeyAI player detections | 6,544 |
| HockeyAI goalie detections | 593 |
| All player/goalie detections | 7,137 |
| Originally human-verified observations requiring QC | **1,202** |
| Previously unverified detections (not the QC review target) | 5,935 |

The most recent **observed** audit, before the user finished the last five crops, reported:

| Metric | Pre-final result |
|---|---:|
| Reviewed with QC histories | 1,197 / 1,202 (99.6%) |
| Still requiring decisions | 5 |
| Final `confirm` decisions | 1,191 |
| Final `correct` decisions | 5 |
| Final `uncertain` decisions | 1 |
| QC history entries | 1,201 |
| `qc_overlap` labels | 153 |
| History/roster inconsistencies | 0 |
| Training-approved detections | 0 |

**Do not copy these pre-final counts into a final results table.** The five additional reviews may have changed decision, history-entry, and tag counts. Rerun the audit below to establish the authoritative completed figures.

### Five formerly missed observations

The pre-final G06 audit identified these five detection IDs; the reviewer reports they have now been processed:

| Detection ID | Image | Previously assigned identity |
|---|---|---|
| `6afbeb4ad3c912fa45c73538` | `frame_000088.jpg` | Matej Stransky |
| `6afbeb4ad3c912fa45c73556` | `frame_000091.jpg` | Jeremi Gerber |
| `6afbeb4ad3c912fa45c7399a` | `frame_000192.jpg` | Samuel Walser |
| `6afbeb4ad3c912fa45c739c7` | `frame_000195.jpg` | Michael Kapla |
| `6afbeb4bd3c912fa45c74764` | `frame_000518.jpg` | Lucas Wallmark |

All observations remain in the independent QC copy. An `uncertain` QC decision removes the active verified player identity but keeps its original assignment in `qc_history_json`.

## 2. First: verify completion (READ ONLY)

With `NHL-FiftyOne-3.12` active and from the repository root:

```bash
cd ~/Documents/github/nhl-passing-networks
python -u scripts/diagnostics/audit_g06_qc.py
```

**Required successful completion:**

```text
Originally verified observations: 1202
Originally verified with QC history: 1202
Remaining without QC history: 0
Coverage: 100.0%
History/roster inconsistencies: 0
STATUS: PASS — G06 QC REVIEW COVERAGE VERIFIED
```

Record the **actual** final counts of confirm, correct, uncertain, overlap, bench, and all other QC tags from this audit. If it reports `REVIEW REQUIRED`, do not export; inspect its warnings and review only the remaining problem detections.

## 3. Then: export all G06 QC annotations

**Reusable script:** `export_g06_qc_checkpoint.py`
**Repository location:** `scripts/diagnostics/export_g06_qc_checkpoint.py`

Download the script into the Mac's `~/Downloads/` directory. The command below refuses to overwrite an existing repository script:

```bash
cd ~/Documents/github/nhl-passing-networks && \
test ! -e scripts/diagnostics/export_g06_qc_checkpoint.py && \
cp ~/Downloads/export_g06_qc_checkpoint.py scripts/diagnostics/ && \
python -u scripts/diagnostics/export_g06_qc_checkpoint.py
```

If the script is already present in the repository, inspect the existing file and run it directly; do not delete or overwrite it just to satisfy the copy command.

**Pause all QC annotation saves while exporting.** This script does **not** perform identity corrections, delete files, or update any source dataset. It writes a uniquely timestamped output folder such as:

```text
local_artifacts/fiftyone_exports/G06/g06_qc_final_<UTC_TIMESTAMP>/
```

### Export safeguards

The script checks, **before writing**, that:

1. Both G06 collection and QC datasets exist and contain 840 image samples.
2. The original production G06 sample-record digest still matches the November 19 verified backup.
3. All 7,137 QC player/goalie detections are still present, with the same IDs, classes, and bounding boxes as their source detections.
4. The complete population of **1,202 originally verified detection IDs** has QC histories, not just an arbitrary 1,202 reviews.
5. Every saved QC history begins with the original identity and ends with the current identity/status, and each confirmed/corrected/uncertain outcome has its expected label tag.
6. All verified identities agree with G06's official SIHF roster: player ID, name, jersey number, and team.
7. Unknown identities have no active player assignment; no detections have `training_approved=True`.
8. All referenced images exist in the existing backup-media folder.

It deliberately **does not hard-code the pre-final** confirmed/corrected/uncertain or tag counts. It records the final values actually present in the QC dataset after enforcing the 100%-review and integrity requirements.

### Files created

A successful checkpoint includes:

- `fiftyone_native/metadata.json` and `fiftyone_native/samples.json`: native FiftyOne export for later controlled restoration.
- `qc_sample_records_canonical_extended_json.json`: the full sample and detection snapshot, preserving MongoDB IDs, dynamic attributes, timestamps, corrections, and histories.
- `qc_review_decisions.csv`: a readable one-row-per-reviewed-detection report, including original and final identities, final action, reason, and QC tags.
- `qc_checkpoint_manifest.json`: provenance, original backup reference, audit counts, file list, and per-file SHA-256 checksums.
- `qc_checkpoint_manifest.json.sha256`: digest of the manifest.

A failed/interrupted export retains an `INCOMPLETE` marker; do not treat that directory as a finished backup. Successful output must report:

```text
STATUS: PASS — G06 QC CHECKPOINT WRITTEN
```

Copy the printed output directory and manifest SHA-256 into the next project checkpoint.

## 4. Source images and limits of this checkpoint

This G06 export **does not copy any JPEGs again**. It relies on the already verified seven-game image/annotation backup:

```text
~/Documents/nhl-research-backups/G01_G07_identity_20261119T072241_309058Z/
```

That archive contains the local copies of the seven standardized review datasets' image files. Preserve it unchanged. The export script checks media paths and the original backup manifest's verification marker, but it is **not** a fresh independent checksum pass over every JPEG.

The checkpoint is not yet a proven disaster-recovery backup until we complete:

- An **independent restore test** of the native FiftyOne export into a separate test dataset, checking records and image access.
- A **verified off-device copy**, e.g. to the project's existing AWS S3 bucket, of the referenced image backup and all final QC checkpoint folders.

Do not upload/delete/replace images in S3 as part of the G06 audit/export command.

## 5. QC classification and methodology

Keep identity correctness and appearance-training suitability separate:

- `qc_identity_ok`: active identity reviewed and supported by the available evidence.
- `qc_identity_corrected`: identity changed through the audit-tracked correction operator.
- `qc_identity_review`: active identity was marked uncertain; prior assignment remains in QC history.
- `qc_overlap`: another player substantially contaminates the target crop. **Do not delete the image**; exclude from an initial clean appearance-training selection unless later adjudicated.
- Bench, occlusion, severe blur, and bounding-box tags are independent crop-quality markers. Retain the source image and label; filter downstream training selections explicitly rather than erasing provenance.

The verified roster label is not an automatic guarantee that the single crop is good training evidence. Conversely, a blurred crop can still have a defensible human identity, supported by the entire frame/video sequence.

## 6. Project continuation

1. **G06:** obtain and record the final PASS audit, then run the checksummed G06 export.
2. **G07:** restore the independent QC dataset from the verified backup; install/test the G07 correction operator; review its originally verified 1,269 player detections; audit and export.
3. **Preservation:** test a restore and verify an off-device copy of all seven games' media and final QC checkpoints.
4. **Later separate research:** classify live-game versus replay intervals using displayed game clock progression plus human confirmation, to avoid double-counted passes/tracks. Preserve replay footage for identity evidence. The transcript-assisted passing workstation uses an **existing language model**, not a newly trained model; it proposes candidates that are video verified.

**Project principle:** Preserve every original research observation and correction history. QC changes live in separate review copies until a later controlled, audited promotion step.
