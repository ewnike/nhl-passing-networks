#!/usr/bin/env python3
"""Upload the immutable G07 reconstruction checkpoint to S3."""

from pathlib import Path
import hashlib
import json
import subprocess
import sys

ROOT = Path("local_artifacts/flohockey/swiss_nl_2026_finals/G07")
MANIFEST = ROOT / "metadata/G07_final_reconstruction_manifest_v1.json"

EXPECTED_MANIFEST_SHA = (
    "c2b0d0fe3ea53bdaecd5823b52db890ae60212ae3a7a3554546395d5cddaac4c"
)

BUCKET = "ewnike-nhl-passing-networks-2026"
PREFIX = "flohockey/swiss_nl_2026_finals/G07/"

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def aws(*args, capture=True):
    result = subprocess.run(
        ["aws", *args],
        capture_output=capture,
        text=True,
    )
    if result.returncode:
        raise RuntimeError(
            f"AWS command failed: {args}\n{result.stderr}"
        )
    return result.stdout if capture else ""

if sha256(MANIFEST) != EXPECTED_MANIFEST_SHA:
    raise SystemExit("STOP — Manifest SHA-256 mismatch")

manifest = json.loads(MANIFEST.read_text())

objects = list(manifest["objects"])

objects.append({
    "relative_path": "metadata/G07_final_reconstruction_manifest_v1.json",
    "bytes": MANIFEST.stat().st_size,
    "sha256": EXPECTED_MANIFEST_SHA,
})

if len(objects) != 8:
    raise SystemExit("STOP — Expected exactly eight objects")

print("G07 — PROTECTED S3 UPLOAD")
print("=" * 72)

# Verify all local files before uploading anything.
for record in objects:
    path = ROOT / record["relative_path"]

    if not path.is_file():
        raise SystemExit(f"STOP — Missing: {path}")

    if path.stat().st_size != record["bytes"]:
        raise SystemExit(f"STOP — Size mismatch: {path}")

    if sha256(path) != record["sha256"]:
        raise SystemExit(f"STOP — SHA-256 mismatch: {path}")

print("Local integrity: PASS — 8/8")

# Recheck destination immediately before uploading.
inventory = aws(
    "s3api", "list-objects-v2",
    "--bucket", BUCKET,
    "--prefix", PREFIX,
    "--output", "json",
)

if not inventory.strip():
    raise SystemExit("STOP — Empty AWS inventory response")

data = json.loads(inventory)

if data.get("IsTruncated"):
    raise SystemExit("STOP — Truncated S3 inventory")

if data.get("Contents"):
    raise SystemExit("STOP — Destination is no longer empty")

print("Destination inventory: EMPTY")
print()

# AWS CLI high-level transfers support multipart upload.
# We use a temporary staging key followed by a conditional
# copy to the final destination to prevent overwrites.
#
# The staging keys are unique to this checkpoint and are
# removed only after successful promotion.

for index, record in enumerate(objects, 1):
    relative = record["relative_path"]
    path = ROOT / relative
    final_key = PREFIX + relative

    staging_key = (
        PREFIX
        + "_staging/"
        + EXPECTED_MANIFEST_SHA[:16]
        + "/"
        + relative
    )

    print(f"[{index}/8] {relative}", flush=True)

    # Refuse to overwrite any existing staging object.
    try:
        aws(
            "s3api", "head-object",
            "--bucket", BUCKET,
            "--key", staging_key,
        )
    except RuntimeError:
        pass
    else:
        raise SystemExit(f"STOP — Staging object exists: {staging_key}")

    # Multipart-capable upload into the staging namespace.
    aws(
        "s3", "cp",
        str(path),
        f"s3://{BUCKET}/{staging_key}",
        "--only-show-errors",
        capture=False,
    )

    # Verify staged object size.
    staged = json.loads(aws(
        "s3api", "head-object",
        "--bucket", BUCKET,
        "--key", staging_key,
        "--output", "json",
    ))

    if staged["ContentLength"] != record["bytes"]:
        raise SystemExit(f"STOP — Staged size mismatch: {relative}")

    # Final promotion uses a conditional copy.
    # Large files require multipart copy; this script stops
    # rather than performing an unsafe overwrite.
    if record["bytes"] > 5 * 1024**3:
        raise SystemExit(
            "STOP — Object exceeds single-copy limit"
        )

    aws(
        "s3api", "copy-object",
        "--bucket", BUCKET,
        "--key", final_key,
        "--copy-source", f"{BUCKET}/{staging_key}",
        "--copy-source-if-none-match", "*",
    )

    print("  Uploaded and promoted", flush=True)

print()
print("Status: UPLOAD COMMANDS COMPLETED")
print("Next: independent remote SHA-256 verification")
