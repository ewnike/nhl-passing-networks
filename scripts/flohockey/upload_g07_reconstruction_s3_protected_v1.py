#!/usr/bin/env python3
"""Protected G07 reconstruction archive upload."""

from pathlib import Path
import hashlib
import json
import boto3
from botocore.exceptions import ClientError

ROOT = Path(
    "local_artifacts/flohockey/swiss_nl_2026_finals/G07"
)

MANIFEST = ROOT / "metadata/G07_final_reconstruction_manifest_v1.json"

EXPECTED_MANIFEST_SHA = (
    "c2b0d0fe3ea53bdaecd5823b52db890ae60212ae3a7a3554546395d5cddaac4c"
)

BUCKET = "ewnike-nhl-passing-networks-2026"
PREFIX = "flohockey/swiss_nl_2026_finals/G07/"

PART_SIZE = 64 * 1024 * 1024

s3 = boto3.client("s3")


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(
            lambda: f.read(8 * 1024 * 1024), b""
        ):
            h.update(chunk)
    return h.hexdigest()


def assert_absent(key):
    try:
        s3.head_object(Bucket=BUCKET, Key=key)
    except ClientError as exc:
        code = exc.response["Error"]["Code"]
        status = exc.response["ResponseMetadata"]["HTTPStatusCode"]

        if status == 404 and code in ("404", "NoSuchKey", "NotFound"):
            return

        raise

    raise RuntimeError(f"STOP — Destination already exists: {key}")


def upload_small(path, key, record):
    with path.open("rb") as f:
        body = f.read()

    response = s3.put_object(
        Bucket=BUCKET,
        Key=key,
        Body=body,
        IfNoneMatch="*",
        Metadata={
            "sha256": record["sha256"],
        },
    )

    if response["ResponseMetadata"]["HTTPStatusCode"] != 200:
        raise RuntimeError(f"PutObject failed: {key}")


def upload_multipart(path, key, record):
    upload_id = None
    completed = False

    try:
        response = s3.create_multipart_upload(
            Bucket=BUCKET,
            Key=key,
            Metadata={
                "sha256": record["sha256"],
            },
        )

        upload_id = response["UploadId"]
        parts = []

        with path.open("rb") as f:
            part_number = 1

            while True:
                data = f.read(PART_SIZE)

                if not data:
                    break

                result = s3.upload_part(
                    Bucket=BUCKET,
                    Key=key,
                    UploadId=upload_id,
                    PartNumber=part_number,
                    Body=data,
                )

                parts.append({
                    "PartNumber": part_number,
                    "ETag": result["ETag"],
                })

                print(
                    f"  Part {part_number}: "
                    f"{len(data):,} bytes",
                    flush=True,
                )

                part_number += 1

        # Atomic destination-existence protection.
        s3.complete_multipart_upload(
            Bucket=BUCKET,
            Key=key,
            UploadId=upload_id,
            MultipartUpload={"Parts": parts},
            IfNoneMatch="*",
        )

        completed = True

    finally:
        if upload_id and not completed:
            try:
                s3.abort_multipart_upload(
                    Bucket=BUCKET,
                    Key=key,
                    UploadId=upload_id,
                )
            except ClientError as exc:
                print(
                    "WARNING — Multipart cleanup failed:",
                    exc,
                )


def main():
    print("G07 — PROTECTED AWS S3 RECONSTRUCTION UPLOAD")
    print("=" * 72)

    if sha256(MANIFEST) != EXPECTED_MANIFEST_SHA:
        raise SystemExit("STOP — Manifest SHA mismatch")

    manifest = json.loads(MANIFEST.read_text())

    objects = list(manifest["objects"])

    objects.append({
        "relative_path":
            "metadata/G07_final_reconstruction_manifest_v1.json",
        "bytes": MANIFEST.stat().st_size,
        "sha256": EXPECTED_MANIFEST_SHA,
    })

    if len(objects) != 8:
        raise SystemExit("STOP — Expected exactly eight objects")

    # Validate all local files before uploading anything.
    for record in objects:
        path = ROOT / record["relative_path"]

        if not path.is_file():
            raise SystemExit(f"STOP — Missing: {path}")

        if path.stat().st_size != record["bytes"]:
            raise SystemExit(f"STOP — Size mismatch: {path}")

        if sha256(path) != record["sha256"]:
            raise SystemExit(f"STOP — SHA mismatch: {path}")

    print("Local SHA-256 validation: PASS — 8/8")

    # Check all final destination keys before any upload.
    for record in objects:
        key = PREFIX + record["relative_path"]
        assert_absent(key)

    print("Destination preflight: PASS — 8/8 absent")
    print()

    for index, record in enumerate(objects, 1):
        relative = record["relative_path"]
        path = ROOT / relative
        key = PREFIX + relative

        print(f"[{index}/8] {relative}", flush=True)

        assert_absent(key)

        if record["bytes"] <= PART_SIZE:
            upload_small(path, key, record)
        else:
            upload_multipart(path, key, record)

        # Verify size and stored SHA metadata.
        remote = s3.head_object(
            Bucket=BUCKET,
            Key=key,
        )

        if remote["ContentLength"] != record["bytes"]:
            raise RuntimeError(
                f"STOP — Remote size mismatch: {relative}"
            )

        if remote.get("Metadata", {}).get("sha256") != record["sha256"]:
            raise RuntimeError(
                f"STOP — Remote SHA metadata mismatch: {relative}"
            )

        print("  Upload and metadata verification: PASS")

    print()
    print("G07 — UPLOAD COMPLETE")
    print("=" * 72)
    print("Objects uploaded: 8")
    print("Status: UPLOAD PASS")
    print("Next: independent remote SHA-256 audit")


if __name__ == "__main__":
    main()
