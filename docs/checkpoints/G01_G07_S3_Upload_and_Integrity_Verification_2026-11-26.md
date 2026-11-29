# NHL Puck Tracking & Passing Networks — S3 Upload & Verification

**Checkpoint date:** 2026-11-26
**Phase:** Seven-game post-QC archive preservation
**Status on receipt:** Local staging complete; **not yet uploaded**.

## Confirmed local staging state

Mac staging directory:

`~/Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1/`

S3 destination:

`s3://ewnike-nhl-passing-networks-2026/identity_qc/g01_g07_post_qc_20261126_v1/`

The local staging process reported **PASS** with:

| Item | Count |
|---|---:|
| Original full-frame JPEGs | 6,371 |
| Separately rendered verified-player JPEG crops | 8,510 |
| Final QC checkpoint directories | 7 |
| Files listed in `archive_manifest.json` | 14,969 |
| Additional archive-control files | 3 |
| Expected S3 objects total | **14,972** |

Archive manifest SHA-256:

`c4760bcd303208cfa8f254fc629c14c0208db2f8be597393110a902b48ee24d8`

The three control files are `archive_manifest.json`, `archive_manifest.json.sha256`, and `STAGING_VERIFIED.json`; they are uploaded after all manifest-listed files, with `STAGING_VERIFIED.json` last.

**Important:** all 8,510 verified crops are archived, including overlap/bench-flagged crops. Archival eligibility is *not* training approval. The full QC datasets also preserve uncertain identities and the correction histories.

## Installation

Save `upload_verify_g01_g07_s3_archive.py` in `scripts/diagnostics/` inside the project repository. Use `NHL-FiftyOne-3.12`, with `boto3` and working AWS credentials.

You can copy from Downloads without overwriting anything:

```bash
cd ~/Documents/github/nhl-passing-networks && \
test ! -e scripts/diagnostics/upload_verify_g01_g07_s3_archive.py && \
cp ~/Downloads/upload_verify_g01_g07_s3_archive.py scripts/diagnostics/ && \
python -u scripts/diagnostics/upload_verify_g01_g07_s3_archive.py upload
```

### Upload behavior

1. Check that the staged archive's manifest is the expected SHA-256 and all expected files exist with matching sizes.
2. Recheck **all local file SHA-256 hashes** before any cloud write.
3. Confirm the specified destination prefix is **currently empty**. If not, **STOP**; this first-pass uploader will not overwrite or automatically resume.
4. Upload manifest-listed files using S3 `PutObject` with `If-None-Match: *` and SHA-256 checksum headers. These reject overwrites and ask S3 to validate each payload checksum.
5. Only when all data uploads succeed, upload the archive manifest, checksum sidecar, and completion marker (last).
6. Print `STATUS: PASS — UPLOAD REQUESTS COMPLETED; REMOTE DOWNLOAD/HASH VERIFICATION PENDING`.

**Partial failure:** Leave S3 objects untouched. The destination may contain a partial upload and the same command will intentionally refuse to proceed when rerun. Inspect the failure, then design an explicit resume procedure that first validates existing objects; do **not** delete the prefix or use an unguarded `sync` command.

## Independent remote verification

After the upload reports PASS, run:

```bash
cd ~/Documents/github/nhl-passing-networks && \
python -u scripts/diagnostics/upload_verify_g01_g07_s3_archive.py verify
```

This second action:

1. Lists **all remote object keys and sizes** and requires an exact match to the local archive.
2. Reads **every remote object back from S3** and independently computes its SHA-256. It does not rely on an ETag or locally asserted metadata.
3. Prints `STATUS: PASS — S3 REMOTE INVENTORY AND SHA-256 VERIFIED` if **all 14,972** object contents match.
4. Writes a dated verification receipt and `.sha256` under `~/Documents/nhl-research-backups/S3_verification_receipts/`.

The remote verification downloads all content and incurs AWS requests/data transfer, but does not change S3 or FiftyOne datasets.

## Safeguards and outstanding tasks

- Do not delete the original source image backup, seven QC checkpoints, or the local S3 staging archive after upload.
- Do not confuse a successful **upload** with verified preservation: run the **remote GET/SHA-256 verification** separately.
- A complete **FiftyOne restoration test from the S3-backed exports** is still outstanding even after remote hashes match.
- This archive protects the seven-game image/identity QC library, **not** the complete full-length game videos, audio/transcripts, model weights, or every unrelated experiment artifact.
- The original production datasets and QC datasets are left unchanged by both commands.
- The upload does not train any model or select a clean Re-ID training set.

### Technical reference

Amazon S3 supports `If-None-Match: *` for conditional object creation and SHA-256 checksums on `PutObject`:

- <https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html>
- <https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/put_object.html>
