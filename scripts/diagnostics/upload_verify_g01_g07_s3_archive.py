#!/usr/bin/env python3
"""Safely upload and independently verify the G01-G07 post-QC S3 archive.

Run from the repository root in NHL-FiftyOne-3.12:
    python -u scripts/diagnostics/upload_verify_g01_g07_s3_archive.py upload
    python -u scripts/diagnostics/upload_verify_g01_g07_s3_archive.py verify

This program NEVER deletes S3 objects, overwrites S3 objects, modifies FiftyOne,
or edits the staged archive. It refuses an occupied destination on initial upload.
If an upload is interrupted, STOP and inspect the partial prefix before retrying.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

BUCKET = "ewnike-nhl-passing-networks-2026"
PREFIX = "identity_qc/g01_g07_post_qc_20261126_v1/"
STAGE = Path.home() / "Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1"
MANIFEST_SHA256 = "c4760bcd303208cfa8f254fc629c14c0208db2f8be597393110a902b48ee24d8"
EXPECTED_LISTED_FILES = 14969
EXPECTED_SOURCE_JPEGS = 6371
EXPECTED_CROPS = 8510
SPECIAL = ("archive_manifest.json", "archive_manifest.json.sha256", "STAGING_VERIFIED.json")
MAX_WORKERS = 8


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise RuntimeError("STOP: " + reason)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def local_inventory():
    require(STAGE.is_dir() and not STAGE.is_symlink(), f"staging folder missing: {STAGE}")
    require(not (STAGE / "INCOMPLETE").exists(), "INCOMPLETE marker found. Do not upload.")
    manifest_file = STAGE / "archive_manifest.json"
    require(manifest_file.is_file() and not manifest_file.is_symlink(), "missing archive manifest")
    require(sha256_file(manifest_file) == MANIFEST_SHA256, "archive manifest SHA-256 differs from verified staging output")
    doc = json.loads(manifest_file.read_text(encoding="utf-8"))
    require(doc.get("bucket") == BUCKET and doc.get("prefix") == PREFIX, "archive destination mismatch")
    require(doc.get("schema_version") == 1, "unexpected manifest schema")
    require(doc.get("source_images") == EXPECTED_SOURCE_JPEGS, "unexpected source image total")
    require(doc.get("verified_crops") == EXPECTED_CROPS, "unexpected verified crop total")
    listed = doc.get("files")
    require(isinstance(listed, list) and len(listed) == EXPECTED_LISTED_FILES, "unexpected file manifest count")
    require(doc.get("file_count_excluding_archive_manifest") == EXPECTED_LISTED_FILES, "manifest count differs")
    stamp_file = STAGE / "STAGING_VERIFIED.json"
    require(stamp_file.is_file() and not stamp_file.is_symlink(), "missing staging-verification marker")
    marker = json.loads(stamp_file.read_text(encoding="utf-8"))
    require(marker.get("archive_manifest_sha256") == MANIFEST_SHA256 and marker.get("status") == "PASS",
            "staging verification marker mismatch")
    expected_checksum_file = f"{MANIFEST_SHA256}  archive_manifest.json\n"
    require((STAGE / "archive_manifest.json.sha256").read_text(encoding="utf-8") == expected_checksum_file,
            "archive checksum sidecar mismatch")

    records = {}
    for raw in listed:
        require(isinstance(raw, dict), "invalid manifest entry")
        relative = raw.get("path")
        require(isinstance(relative, str) and relative and "\\" not in relative,
                f"invalid relative path: {relative!r}")
        pp = PurePosixPath(relative)
        require(not pp.is_absolute() and pp.as_posix() == relative and ".." not in pp.parts and "." not in pp.parts,
                f"unsafe relative path: {relative}")
        require(relative not in records and relative not in SPECIAL, f"duplicate or reserved path: {relative}")
        path = STAGE / relative
        require(path.is_file() and not path.is_symlink(), f"missing or symlinked staged file: {relative}")
        count = raw.get("bytes")
        digest = raw.get("sha256")
        require(type(count) is int and count >= 0 and path.stat().st_size == count,
                f"size mismatch: {relative}")
        require(isinstance(digest, str) and len(digest) == 64 and all(c in "0123456789abcdef" for c in digest),
                f"invalid sha256: {relative}")
        records[relative] = (count, digest)

    for name in SPECIAL:
        path = STAGE / name
        require(path.is_file() and not path.is_symlink(), f"missing special archive file: {name}")
        records[name] = (path.stat().st_size, sha256_file(path))

    # Require exact manifest coverage. An unnoticed local extra file should
    # never be silently ignored or accidentally uploaded.
    disk_files = {p.relative_to(STAGE).as_posix() for p in STAGE.rglob("*") if p.is_file()}
    require(disk_files == set(records),
            f"staging file-set mismatch: {len(disk_files)} files on disk, {len(records)} expected")
    require(sum(k.startswith("original_backup/media/") for k in records) == EXPECTED_SOURCE_JPEGS,
            "source image count differs")
    require(sum(k.startswith("verified_crops/") for k in records) == EXPECTED_CROPS,
            "verified crop count differs")
    return records


def boto3_client():
    try:
        import boto3
        from botocore.config import Config
    except ImportError as exc:
        raise RuntimeError("STOP: boto3/botocore not available in this Python environment") from exc
    return boto3.client("s3", config=Config(retries={"max_attempts": 5, "mode": "standard"},
                                             connect_timeout=20, read_timeout=180,
                                             max_pool_connections=MAX_WORKERS + 3))


def remote_inventory(s3):
    found = {}
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=BUCKET, Prefix=PREFIX):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            require(key.startswith(PREFIX), f"unexpected S3 key: {key}")
            rel = key[len(PREFIX):]
            require(rel and rel not in found, f"duplicate or empty remote path: {rel}")
            found[rel] = obj["Size"]
    return found


def upload(records):
    s3 = boto3_client()
    print("\nG01-G07 — S3 UPLOAD (NO OVERWRITES)", flush=True)
    print("Bucket:", BUCKET)
    print("Prefix:", PREFIX)
    print("Local staging:", STAGE)
    print("Checking remote prefix is still empty...", flush=True)
    found = remote_inventory(s3)
    require(not found, f"remote prefix is NOT EMPTY ({len(found)} objects). STOP; never overwrite."
            " If a prior upload was interrupted, inspect the partial archive before resuming.")
    print("Remote destination: EMPTY — PASS", flush=True)
    print("Validating every local SHA-256 before any cloud writes...", flush=True)
    for i, (relative, (_size, expected)) in enumerate(sorted(records.items()), 1):
        require(sha256_file(STAGE / relative) == expected, f"local content changed: {relative}")
        if i % 1000 == 0 or i == len(records):
            print(f"  Local checksums: {i:,}/{len(records):,}", flush=True)
    print("Local checksums: PASS", flush=True)

    def put_one(relative):
        size, digest = records[relative]
        key = PREFIX + relative
        checksum_b64 = base64.b64encode(bytes.fromhex(digest)).decode("ascii")
        with (STAGE / relative).open("rb") as f:
            # IfNoneMatch protects against concurrent or accidental overwrites.
            # S3 verifies ChecksumSHA256 against the uploaded payload.
            s3.put_object(Bucket=BUCKET, Key=key, Body=f, ContentLength=size,
                          ChecksumSHA256=checksum_b64, IfNoneMatch="*",
                          Metadata={"sha256": digest})
        return size

    # Upload payload first; archive manifest and completion marker LAST.
    data_files = sorted(k for k in records if k not in SPECIAL)
    started = time.monotonic()
    completed = 0
    completed_bytes = 0
    errors = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(put_one, k): k for k in data_files}
        for future in as_completed(futures):
            key = futures[future]
            try:
                completed_bytes += future.result()
            except Exception as exc:
                errors.append(f"{key}: {type(exc).__name__}: {exc}")
            completed += 1
            if completed % 250 == 0 or completed == len(data_files):
                print(f"  Uploaded payload objects: {completed:,}/{len(data_files):,}; "
                      f"failures: {len(errors)}; bytes completed: {completed_bytes:,}", flush=True)
    if errors:
        print("\nUPLOAD INCOMPLETE — S3 now contains a partial archive. Do not rerun blindly.")
        for err in errors[:20]:
            print("ERROR:", err)
        raise RuntimeError(f"STOP: {len(errors)} S3 uploads failed. Leave existing objects in place for inspection.")

    # Upload the manifest and checksum as data; completion marker goes LAST.
    for k in SPECIAL:
        put_one(k)
        print("  Uploaded:", k, flush=True)

    print("\nSTATUS: PASS — UPLOAD REQUESTS COMPLETED; REMOTE DOWNLOAD/HASH VERIFICATION PENDING")
    print("Expected objects:", len(records))
    print("Elapsed seconds:", round(time.monotonic() - started, 1))
    print("Next command: python -u scripts/diagnostics/upload_verify_g01_g07_s3_archive.py verify")


def verify(records):
    s3 = boto3_client()
    print("\nG01-G07 — INDEPENDENT S3 RESTORED-BYTES VERIFICATION", flush=True)
    print("S3:", f"s3://{BUCKET}/{PREFIX}")
    inventory = remote_inventory(s3)
    require(set(inventory) == set(records),
            f"remote inventory mismatch: {len(inventory):,} remote objects vs {len(records):,} expected")
    for relative, (size, _digest) in records.items():
        require(inventory[relative] == size, f"remote size mismatch: {relative}")
    print(f"Remote inventory and sizes: PASS ({len(records):,} objects)", flush=True)

    checked = 0
    bytes_read = 0
    started = time.monotonic()
    errors = []
    def verify_one(relative):
        size, digest = records[relative]
        response = s3.get_object(Bucket=BUCKET, Key=PREFIX + relative)
        data = response["Body"]
        h = hashlib.sha256()
        n = 0
        try:
            for chunk in data.iter_chunks(chunk_size=1024 * 1024):
                if chunk:
                    n += len(chunk)
                    h.update(chunk)
        finally:
            data.close()
        require(n == size and h.hexdigest() == digest,
                f"S3 content mismatch for {relative}: size={n}, sha256={h.hexdigest()}")
        return n

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(verify_one, k): k for k in sorted(records)}
        for future in as_completed(futures):
            k = futures[future]
            try:
                bytes_read += future.result()
            except Exception as exc:
                errors.append(f"{k}: {type(exc).__name__}: {exc}")
            checked += 1
            if checked % 250 == 0 or checked == len(records):
                print(f"  Remote SHA-256 checked: {checked:,}/{len(records):,}; "
                      f"failures: {len(errors)}; bytes downloaded: {bytes_read:,}", flush=True)
    if errors:
        for err in errors[:20]:
            print("ERROR:", err)
        raise RuntimeError(f"STOP: {len(errors)} remote objects failed independent content verification")

    receipt = {
        "schema_version": 1,
        "verified_utc": datetime.now(timezone.utc).isoformat(),
        "bucket": BUCKET,
        "prefix": PREFIX,
        "original_images": EXPECTED_SOURCE_JPEGS,
        "verified_player_crops": EXPECTED_CROPS,
        "objects_verified": len(records),
        "bytes_verified_from_s3": bytes_read,
        "archive_manifest_sha256": MANIFEST_SHA256,
        "verification_method": "S3 list inventory and sizes + GET every object and independently compute SHA-256",
        "full_fiftyone_restoration_test": "NOT YET RUN",
    }
    receipt_dir = Path.home() / "Documents/nhl-research-backups/S3_verification_receipts"
    receipt_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    path = receipt_dir / f"g01_g07_post_qc_20261126_v1_verified_{stamp}.json"
    data = (json.dumps(receipt, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    with path.open("xb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    with Path(str(path) + ".sha256").open("x", encoding="utf-8") as out:
        out.write(f"{sha256_bytes(data)}  {path.name}\n")
    print("\nSTATUS: PASS — S3 REMOTE INVENTORY AND SHA-256 VERIFIED")
    print("Objects:", len(records))
    print("Bytes:", bytes_read)
    print("Source JPEGs:", EXPECTED_SOURCE_JPEGS)
    print("Verified crops:", EXPECTED_CROPS)
    print("Archive manifest SHA-256:", MANIFEST_SHA256)
    print("Receipt:", path)
    print("Elapsed seconds:", round(time.monotonic() - started, 1))
    print("NOTE: Full FiftyOne restore test still pending. Do not delete local backups.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("upload", "verify"))
    args = parser.parse_args()
    records = local_inventory()
    print(f"Local archive manifest: PASS ({len(records):,} expected S3 objects)", flush=True)
    if args.action == "upload":
        upload(records)
    else:
        verify(records)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("INTERRUPTED — inspect S3 prefix before any retry; no automatic cleanup", file=sys.stderr)
        sys.exit(130)
    except Exception as exc:
        print(f"\n{type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
