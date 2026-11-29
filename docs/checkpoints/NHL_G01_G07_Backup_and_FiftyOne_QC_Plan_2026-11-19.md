# G01-G07 image backup and FiftyOne quality-control plan

Prepared: November 19, 2026.

## Purpose and current status

Preserve the image library and saved identity annotations before quality control.
Review identities and crop suitability in FiftyOne without deleting source images,
weakening the existing identity-save protections, or training any new model for QC.

The supplied `nhl_identity_backup_qc.py` has not run against the MacBook datasets.
Syntax and synthetic copy/checksum safeguards were tested separately. A mock
FiftyOne adapter was used to exercise control flow; this is NOT a real FiftyOne
export/restore test. Actual validation must run in `NHL-FiftyOne-3.12`.

The latest supplied G07 audit reports 1,140 image samples and 1,269 observations
marked verified across 38 players. These are user-provided audit results, not a
fresh database query. The backup reads current counts directly for every game.

## Scope of the backup

All image bytes referenced by these seven standardized datasets:

```text
swiss_nl_g01_player_image_review_pilot_v1
swiss_nl_g02_player_image_review_pilot_v1
swiss_nl_g03_player_image_review_pilot_v1
swiss_nl_g04_player_image_review_pilot_v1
swiss_nl_g05_player_image_review_pilot_v1
swiss_nl_g06_player_image_review_pilot_v1
swiss_nl_g07_player_image_review_pilot_v1
```

This includes images with no verified labels, G03's targeted extension, and G07's
300-image P1 extension whenever they are present in those datasets. Each full
frame is copied, not just the player crop. All original sample records are saved,
including verified/unverified/uncertain/rejected statuses, all detection classes,
normalized and original boxes, player identities, timestamps, notes, and dynamic
fields that actually exist in the database.

The package also includes native FiftyOne exports for restoration, original-ID
snapshots in MongoDB canonical Extended JSON, the SIHF roster, Python/YAML plugin
source found in the repository, and a file-by-file SHA-256 manifest.

Not included: images not referenced by the seven datasets, separate historical
G01 experiment datasets, full video/audio, model weights, and a MongoDB server
dump. A `source_video` path in a sample does not mean its video bytes were copied.
Those research assets require separate archival preservation.

## Stage 1 — Create the backup

Pause annotation saves for all games while this command runs. The App may stay
open, but no reviewer should submit changes. Use a second terminal with the
existing `NHL-FiftyOne-3.12` environment activated.

Save the supplied Python script in Downloads, then run:

```bash
cd ~/Documents/github/nhl-passing-networks
python -u ~/Downloads/nhl_identity_backup_qc.py backup
```

Default destination, outside the repository:

```text
~/Documents/nhl-research-backups/G01_G07_identity_<UTC timestamp>/
```

For an external destination, provide an EXISTING directory on the mounted drive:

```bash
python -u ~/Downloads/nhl_identity_backup_qc.py backup \
  --destination "/Volumes/ACTUAL_DRIVE/EXISTING_BACKUP_FOLDER"
```

Replace the external-path placeholder before running it. The script refuses a
nonexistent `/Volumes/...` destination rather than creating a pretend mount path.

### Safety and verification

- No original sample, detection, identity, training approval, or plugin is edited.
- Every run creates a new directory; older backups are not replaced.
- Media are copied as real files. They are not symlinks or hardlinks.
- Full relative paths are retained, avoiding collisions between games/periods
  that reuse `frame_000001.jpg`.
- Each source/copy pair is SHA-256 checked; all backup files are read back.
- All original sample records are compared before and after export.
- A stopped/failed run remains marked `INCOMPLETE`. It is not a completed backup.
- `PASS` means file copies and exported records were verified. It does not mean
  the backup is off-device or every native export has been restore-tested.

The final console section is `G01-G07 — BACKUP VALIDATION`. Preserve that output
and the exact backup directory. Do not proceed to QC after a `STOP`.

### Independent storage

The default is a local snapshot on the MacBook. It is not protection against loss
of that MacBook or its drive. Copy the ENTIRE completed backup directory to an
external drive or the existing project S3 archive as a distinct next operation.
This script performs no cloud upload and does not establish remote integrity.
Verify an accessible copied directory with:

```bash
python -u ~/Downloads/nhl_identity_backup_qc.py verify \
  --backup-dir "/ACTUAL/PATH/TO/COPIED_BACKUP"
```

A successful independent copy and verification should precede changes to the
production identity library. Keep original media where they are.

## Stage 2 — Start isolated QC in FiftyOne

After backup validation, use the exact QC command printed at the end of the
backup. It is equivalent to:

```bash
python -u ~/Downloads/nhl_identity_backup_qc.py qc \
  --backup-dir "/ACTUAL/PATH/TO/COMPLETED_BACKUP" \
  --game G01
```

Stop the previous FiftyOne launch process with Ctrl+C before reusing port 5151.
Do not stop MongoDB or delete any existing dataset.

The QC command:

1. Revalidates the backup files and checks that the live source records still
   match the backed-up snapshot. If labels changed, make a fresh backup.
2. Imports an independent persistent QC dataset from the native backup.
3. Checks every restored image path and the complete detection/identity records
   against the saved source snapshot, including detection IDs.
4. Records the original dataset name and original sample ID on the QC copy.
5. Opens only verified player/goalie detections as individual patches, sorted by
   assigned SIHF player ID.
6. On subsequent runs, reopens the same completed QC copy without resetting flags.

New QC names have the form:

```text
swiss_nl_g01_identity_qc_<backup run ID>
```

Original datasets keep their existing names and annotations. Image bytes remain
unchanged. QC copies use the backup image files for display: keep the selected
backup folder in place, or create a new QC copy after deliberately relocating it.
Do not move/delete the displayed media while reviewing.

A full native restore check is performed for the game when its QC copy is first
created; creating the backup alone does not perform this check for all seven games.

## Stage 3 — First review pass: flag, do not relabel

Use the App's LABEL tagging controls on selected patches in the QC copy, not
sample tags, so the flags attach to the player detection. This first version does
not implement an automatic identity-correction or training-approval operator.
Do not use the original `G01: Identify Player (Save)` operator here: its dataset
restriction is deliberate and must remain intact.

| Label tag | Meaning |
|---|---|
| `qc_identity_ok` | Reviewed; no identity concern found in the available evidence |
| `qc_identity_review` | Wrong or uncertain assignment suspected; full-frame/video review needed |
| `qc_keep_challenging` | Identity supported; a difficult crop worth retaining for later selection |
| `qc_exclude_bench` | Confirmed bench/off-ice observation; exclude from primary on-ice appearance selection |
| `qc_exclude_severe_blur` | Crop appears unusable for appearance matching; preserve source and annotation |
| `qc_review_bbox` | Crop/box is misplaced, truncated, or needs review |

Keep identity and appearance decisions separate. Do not apply both identity tags
to the same detection. A crop may be identity-correct AND difficult; neither tag
automatically approves training. No blur threshold automatically rejects data.

The task is not to read a jersey number in every crop. Reliable continuous-video
identity evidence remains useful when an isolated crop is blurry. Missing skates
alone does not prove bench location. Confirm ambiguous cases in full-frame/video
context. Do not upscale or invent visual detail and call that validation.

### Where to begin

G01 contains user-reported confusion pairs: FRI 12/32, 97/27, 27/77, 93/97, 5/95;
HCD 21/38; and FRI 23/HCD 57. Review both identities in each pair. The exact
direction and detections must be confirmed; never bulk-replace all labels for a
number. Team IDs and SIHF player IDs, not jersey numbers alone, distinguish players.

Review all collected verified crops game by game. The low-coverage targets used
during collection do not establish identity correctness or training readiness.

## Stage 4 — Controlled corrections (next implementation)

A separate correction operation is still required. Each confirmed change should
identify the original dataset/sample/detection, retain the previous identity and
box, validate the replacement against that game's roster, record reviewer/time/
reason, refuse stale edits, and verify persistence. Do not weaken the no-overwrite
protections in the collection plugins. A later controlled application step must
transfer only approved QC changes back to production and create a post-QC export.

QC tags on these independent copies do not automatically propagate to the original
G01-G07 identity datasets. There is no automated correction, deletion, roster
remapping, or training-approval update in the supplied script.

Keep original snapshots and post-QC versions so the research history remains
traceable. Exclude specific crops from a future training export rather than
removing whole full-frame images that may contain other useful players.

## Official reference basis

FiftyOne's native format supports complete dataset serialization; `export_media`
controls whether media are copied. This implementation deliberately uses
`export_media=False` for the native JSON exports PLUS separate checksum-verified
real image copies under `media/`. Both parts are required for restoration.
`rel_dir` ties exported image paths to the copied media tree.

- Exporting datasets: https://docs.voxel51.com/user_guide/export_datasets.html
- Importing native datasets: https://docs.voxel51.com/user_guide/dataset_creation/datasets.html
- Object patches and edit propagation: https://docs.voxel51.com/user_guide/using_views.html
- App label tagging: https://docs.voxel51.com/user_guide/app.html

The installed environment reported in the conversation is FiftyOne 1.8.1. The
script uses the existing native import/export, field, and patch APIs; actual
compatibility must be confirmed by its runtime checks, not assumed from synthetic
tests. No library/MongoDB upgrade is part of this procedure.
