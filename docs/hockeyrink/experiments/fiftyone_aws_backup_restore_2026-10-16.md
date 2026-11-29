# FiftyOne Landmark Audit — AWS S3 Backup and Recovery Record

**Project:** NHL Puck Tracking & Passing Networks (SIADS 699)  
**Checkpoint date:** October 16, 2026  
**Status:** **PASS — export, S3 upload, independent download, separate-dataset restore, and landmark-coordinate regression check completed**  
**Test identifier:** `FIFTYONE-QA-001 RESTORE`  
**Application version:** FiftyOne 1.8.1  
**Repository destination:** `docs/hockeyrink/experiments/fiftyone_aws_backup_restore_2026-10-16.md`

## 1. Purpose and scope

This record documents *what was actually done and verified* to safeguard our two-frame HockeyRink landmark-audit dataset. It captures a reproducible, portable FiftyOne export; an off-machine copy in Amazon S3; a fresh download; a non-destructive import into a differently named local dataset; and an exact-coordinate regression check.

**This is a backup of the FiftyOne audit snapshot, not a complete backup of all upstream research data or the entire local MongoDB database.** In particular, original YOLO `.txt` files, saved homography CSVs, analysis scripts, and the human-authored audit manifest must be preserved separately.

Our audit contains *hypotheses* about landmark identities, not automatically learned anomaly corrections. An exact restoration of a hypothesis does not prove that the proposed physical identity is correct.

## 2. Dataset and storage inventory

| Item | Value | Verification |
|---|---|---|
| Original persistent dataset | `nhl_hockeyrink_landmark_audit_v1` | Loaded and exported locally |
| Restored persistent dataset | `nhl_hockeyrink_landmark_audit_v1_restore_test` | Independently imported from S3 download |
| Frames | 2, each 1920 × 1080 | Export/import outputs and prior audit |
| Original keypoint observations | 34 (25 western, 9 eastern) | Restore label counts |
| Historical projected keypoints displayed | 30 (21 western, 9 eastern) | Restore label counts |
| Visual review-flag keypoints | 8 (4 western, 4 eastern) | Restore label counts |
| Proposed-relabel keypoints | 4 (western only) | Restore label counts |
| Human-authored manifest issues | 9 | Import/check output; one missing KP-06 observation has no visible marker |
| AWS bucket | `ewnike-nhl-research-backups-2026` | Upload and `aws s3 ls` results |
| AWS region | `us-east-2` | Commands used |
| Snapshot prefix | `fiftyone/landmark_audit/2026-10-16_v1/` | Object listing |
| Source export directory | `~/nhl-research-backups/fiftyone/2026-10-16_landmark_audit_v1/` | Export output |
| Independent download directory | `~/nhl-research-backups/fiftyone/restore_test_2026-10-16_v1/` | Download output |

### Object inventory verified in S3

```text
fiftyone/landmark_audit/2026-10-16_v1/data/0016cbde-770d-4d43-88ea-676d2f5f5f48.jpg   396558 bytes
fiftyone/landmark_audit/2026-10-16_v1/data/8d4fe67c-6528-4fbb-a8e5-860c2b650cfc.jpg   317311 bytes
fiftyone/landmark_audit/2026-10-16_v1/metadata.json                                     16545 bytes
fiftyone/landmark_audit/2026-10-16_v1/samples.json                                      27265 bytes
```

**Total listed object size:** 757,679 bytes across 4 objects.

These reported object sizes and the successful import establish a recoverable snapshot. A byte-for-byte local-versus-S3 checksum comparison was **not** separately recorded in this checkpoint; the import and label-regression tests supply functional verification.

## 3. Data model: what is inside the snapshot?

Our original FiftyOne importer (`scripts/hockeyrink/create_fiftyone_landmark_audit_v1.py`) constructed four separately selectable label fields:

| FiftyOne field | Meaning | Provenance |
|---|---|---|
| `source_annotations` | Original HockeyRink annotated keypoint locations and source visibility | Original YOLO `.txt` files |
| `historical_projections` | Saved homography projections and fitting residual metadata | Residual-analysis CSVs; projection versions differ by frame |
| `review_flags` | Flag locations, issue types, review status, human notes | Researcher-authored audit manifest |
| `proposed_relabels` | Candidate alternative identities at unchanged source image coordinates | Researcher-authored audit manifest; not approved ground truth |

**Frame-specific geometry provenance:** The western frame `8d4fe67c-...` uses the post-16-hash-mark-revision saved projection results; the eastern frame `0016cbde-...` uses the historical pre-revision projection results. They must not be casually pooled as identical calibration versions.

The original 56-keypoint physical dictionary uses our IIHF-style **60 m × 30 m**, center-origin `(0,0)` coordinates (lengthwise X ±30 m, lateral Y ±15 m). These physical coordinates should not be confused with FiftyOne's normalized *image* point coordinates.

## 4. Step-by-step recovery procedure (as executed)

All commands were run on the Mac with the `NHL-FiftyOne-3.12` environment active. The AWS CLI was configured for the appropriate account and authorized to use the bucket. **Never store AWS credentials or secret keys in the repository.**

### Step A — Export the original local dataset, including copied images

```bash
python - <<'PY'
from pathlib import Path
import fiftyone as fo

name = "nhl_hockeyrink_landmark_audit_v1"
destination = (Path.home() / "nhl-research-backups" / "fiftyone"
               / "2026-10-16_landmark_audit_v1")

ds = fo.load_dataset(name)
if destination.exists():
    raise SystemExit(f"STOP: Export exists; refusing overwrite: {destination}")
destination.parent.mkdir(parents=True, exist_ok=True)

ds.export(
    export_dir=str(destination),
    dataset_type=fo.types.FiftyOneDataset,
    export_media=True,
)
print("Dataset:", name)
print("Samples:", len(ds))
print("Exported to:", destination)
print("Metadata exists:", (destination / "metadata.json").exists())
print("Samples JSON exists:", (destination / "samples.json").exists())
print("Copied image files:", sum(
    p.is_file() for p in (destination / "data").rglob("*")
))
print("Original FiftyOne dataset unchanged.")
PY
```

**Observed:** 2 samples; `metadata.json` and `samples.json` present; 2 copied image files; original dataset unchanged.

### Step B — Preview S3 upload (dry run)

```bash
aws s3 sync \
  "$HOME/nhl-research-backups/fiftyone/2026-10-16_landmark_audit_v1/" \
  "s3://ewnike-nhl-research-backups-2026/fiftyone/landmark_audit/2026-10-16_v1/" \
  --region us-east-2 \
  --dryrun
```

**Observed:** exactly four proposed uploads, two JPGs and two JSONs. No objects modified by this dry run.

### Step C — Upload the snapshot

```bash
aws s3 sync \
  "$HOME/nhl-research-backups/fiftyone/2026-10-16_landmark_audit_v1/" \
  "s3://ewnike-nhl-research-backups-2026/fiftyone/landmark_audit/2026-10-16_v1/" \
  --region us-east-2
```

**Observed:** four successful `upload:` lines and return to the terminal prompt. This command did **not** use `--delete`. Nevertheless, `sync` is not an immutable archive mechanism: avoid reusing a snapshot prefix for subsequent changing exports. Use a new dated prefix for each snapshot.

### Step D — List the stored objects

```bash
aws s3 ls \
  "s3://ewnike-nhl-research-backups-2026/fiftyone/landmark_audit/2026-10-16_v1/" \
  --recursive \
  --region us-east-2
```

**Observed:** four expected objects, sizes given in Section 2.

### Step E — Download into a new recovery-test directory

```bash
RESTORE_DIR="$HOME/nhl-research-backups/fiftyone/restore_test_2026-10-16_v1"

if [ -e "$RESTORE_DIR" ]; then
    echo "STOP: Restore directory already exists. No files changed."
else
    aws s3 sync \
      "s3://ewnike-nhl-research-backups-2026/fiftyone/landmark_audit/2026-10-16_v1/" \
      "$RESTORE_DIR/" \
      --region us-east-2
fi
```

**Observed:** four `download:` lines. No original export or working dataset was overwritten.

### Step F — Import into a separately named FiftyOne dataset

```bash
python - <<'PY'
from pathlib import Path
import fiftyone as fo

restore_dir = (Path.home() / "nhl-research-backups" / "fiftyone"
               / "restore_test_2026-10-16_v1")
name = "nhl_hockeyrink_landmark_audit_v1_restore_test"

if fo.dataset_exists(name):
    raise SystemExit(f"STOP: Dataset '{name}' already exists.")
for required in ("metadata.json", "samples.json"):
    if not (restore_dir / required).is_file():
        raise SystemExit(f"STOP: Missing {required}")

restored = fo.Dataset.from_dir(
    dataset_dir=str(restore_dir),
    dataset_type=fo.types.FiftyOneDataset,
    name=name,
    persistent=True,
)
print("Restored dataset:", restored.name)
print("Samples:", len(restored))

fields = ["source_annotations", "historical_projections",
          "review_flags", "proposed_relabels"]
for sample in restored:
    print("Image:", Path(sample.filepath).name)
    print("Media exists:", Path(sample.filepath).is_file())
    for field in fields:
        value = sample[field]
        count = len(value.keypoints) if value is not None else 0
        print(f"  {field}: {count} keypoints")
print("Original dataset was not modified.")
PY
```

**Observed:** restore succeeds with 2 samples, both recovered images on disk, and these exact per-frame layer counts:

```text
8d4fe67c-... : source 25, projections 21, flags 4, proposals 4
0016cbde-... : source  9, projections  9, flags 4, proposals 0
```

**Note:** A MongoDB warning stated that the instance was running the oldest supported major version. It did not block export, import, or label verification. Treat the warning as an environment maintenance item, not a reason to modify MongoDB during recovery.

### Step G — Re-run the restored landmark-integrity check

```bash
python - <<'PY'
import fiftyone as fo
import math

name = "nhl_hockeyrink_landmark_audit_v1_restore_test"
frame_id = "8d4fe67c-6528-4fbb-a8e5-860c2b650cfc"
ds = fo.load_dataset(name)
samples = list(ds.match({"frame_id": frame_id}))
assert len(samples) == 1
sample = samples[0]

original = [
    kp for kp in sample["source_annotations"].keypoints
    if kp.label == "KP-02"
]
proposed = [
    kp for kp in sample["proposed_relabels"].keypoints
    if kp.label == "PROPOSED KP-03"
    and kp.original_annotation_slot == 2
]
assert len(original) == 1 and len(proposed) == 1

a, b = original[0].points[0], proposed[0].points[0]
distance = math.hypot((a[0] - b[0]) * 1920,
                      (a[1] - b[1]) * 1080)
print("Dataset:", name)
print("Original KP-02:", a)
print("Proposed KP-03:", b)
print(f"Pixel displacement: {distance:.9f}")
print("Exact coordinate match:", a == b)
print("Review status:", proposed[0].review_status)
assert a == b
assert proposed[0].review_status == "hypothesis_not_applied_to_source"
print("FIFTYONE-QA-001 RESTORE: PASS")
print("No labels modified.")
PY
```

**Actual observed output:**

```text
Dataset: nhl_hockeyrink_landmark_audit_v1_restore_test
Original KP-02: [0.22311, 0.078811]
Proposed KP-03: [0.22311, 0.078811]
Pixel displacement: 0.000000000
Exact coordinate match: True
Review status: hypothesis_not_applied_to_source
FIFTYONE-QA-001 RESTORE: PASS
No labels modified.
```

## 5. Exactly what is validated, and what is not

**Validated:**

1. The two-image FiftyOne dataset was exported into a portable, four-file snapshot containing copied media.
2. That snapshot was successfully uploaded to S3 and independently listed there.
3. All four objects were downloaded into a new local directory.
4. FiftyOne successfully imported those objects into a **separately named** persistent dataset.
5. The restored dataset contained both images and all expected annotation fields, with the observed per-frame counts.
6. KP-02 and the proposed KP-03 have exactly equal restored normalized image coordinates, with zero computed pixel displacement. This reproduces our earlier QA check.
7. The working FiftyOne dataset and source annotation files were not modified during this procedure.

**Not validated or not included:**

- **Physical identity:** The proposed KP-02 → physical KP-03 identity shift remains a human-guided hypothesis requiring independent landmark verification.
- **Full upstream reproduction:** The portable dataset snapshot does not include all the original YOLO `.txt` annotations, all homography residual CSVs, the entire 56-KP dictionary history, or code/environment dependencies. These need separate preservation.
- **Full MongoDB recovery:** The restore test covers this one dataset's portable export, not the whole MongoDB instance, arbitrary other FiftyOne datasets, or every database setting.
- **Immutable/versioned S3 retention:** We recommended blocking public access, enabling bucket versioning, and default encryption; their actual AWS configuration has **not been audited** in this test. Verify them independently before making retention/security claims.
- **Independent cryptographic integrity:** No checksum or hash manifest comparing exported and recovered objects was collected during this checkpoint.
- **Automated review/training:** No model was trained by saving flags, and no review decisions were applied to the original HockeyRink annotations.

## 6. Future operating procedure and ownership

- Treat **one dated S3 prefix as one snapshot**. Never silently reuse a prior version identifier for a changed export.
- Preserve `original → proposed → reviewer decision → approved annotation` as distinguishable stages.
- Track dataset version, source provenance, model/geometry version, reviewer, and verification status for future changes.
- Periodically conduct recovery drills using a **newly named dataset** and a new local restore directory. Do not delete production datasets to test recovery.
- Maintain private access and least-privilege credentials; do not commit secrets or restricted vendor footage to GitHub.
- If a future correction is approved, export a **new snapshot**, rather than changing `2026-10-16_v1`.
- Preserve upstream YOLO labels, audit JSON, scripts, and homography outputs as a **separate next task**, ideally with a manifest of source paths and checksums.
- Version-control this Markdown procedure. Do not commit the raw export or the local FiftyOne MongoDB files into Git.

## 7. Completion statement

**Done When:** A portable dataset export is off-machine in S3, independently downloaded, imported into a separate FiftyOne dataset, and verified to retain expected media, label-field counts, and the `FIFTYONE-QA-001` coordinate-equality result.

**Status:** **DONE — October 16, 2026.** The off-machine backup is functionally recoverable for this two-frame landmark audit. The upstream research archive and a broader recovery plan remain separate future tasks.
