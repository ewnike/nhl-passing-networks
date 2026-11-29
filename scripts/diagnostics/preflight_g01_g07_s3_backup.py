#!/usr/bin/env python3
"""Read-only local/AWS preflight for seven-game post-QC archive.

Does not create files or S3 objects. Run from nhl-passing-networks repo root
with the NHL-FiftyOne-3.12 environment activated.
"""

import hashlib
import math
import shutil
import subprocess
import sys
from pathlib import Path

BUCKET = "ewnike-nhl-passing-networks-2026"
PREFIX = "identity_qc/g01_g07_post_qc_20261126_v1/"
STAMP = "20261119T072241_309058Z"
BACKUP = Path.home() / "Documents" / "nhl-research-backups" / f"G01_G07_identity_{STAMP}"

# These directories were supplied in the verified terminal output for each game.
CHECKPOINTS = {
    "G01": ("g01_qc_final_20261120T100238_093480Z", "94c70ac92ac7e5070b482d116c1507628817c66a5c8a5dee9987e43ec9b06c94", 840, 1252),
    "G02": ("g02_qc_final_20261122T063910_047961Z", "5251304c3a7d89ae592f4035af3c33c3e75d86a916b4dc12825edc78bd374ba2", 840, 1167),
    "G03": ("g03_qc_final_20261123T000732_589472Z", "d4652c6d6f3dca478dc959d04d808964f533a4da83ec39ec8f092454c90c6ae5", 1031, 1154),
    "G04": ("g04_qc_final_20261123T194607_380659Z", "bf857dd9f95fd9040bf06c498af4fbca081591bacb18a9f43f9488ab2ce73849", 840, 1232),
    "G05": ("g05_qc_final_20261124T063908_141959Z", "99c14d3df277146cedc9931675e8e8ac08f30e1896c50bb106b53131074efc26", 840, 1236),
    "G06": ("g06_qc_final_20261125T070335_428124Z", "173bdd46002e5c32084d00bdfee18d5d95aec0aca0e403321e026844bed7c88c", 840, 1201),
    "G07": ("g07_qc_final_20261126T061418_627819Z", "a4d59bd789d4053ebbbbfb56559156c73f1a3b31e676302991cc5af4d9e8ac9f", 1140, 1268),
}


def stop(message):
    raise SystemExit("STOP: " + message)


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(2 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def check_aws():
    if shutil.which("aws"):
        def call(*args):
            process = subprocess.run(
                ["aws", *args], capture_output=True, text=True
            )
            if process.returncode:
                stop("AWS CLI check failed: " + (process.stderr.strip() or " ".join(args)))
            return process.stdout.strip()

        call("sts", "get-caller-identity", "--query", "Account", "--output", "text")
        call("s3api", "head-bucket", "--bucket", BUCKET)
        count = call(
            "s3api", "list-objects-v2", "--bucket", BUCKET,
            "--prefix", PREFIX, "--max-keys", "1", "--query", "KeyCount", "--output", "text"
        )
        if count != "0":
            stop(f"S3 destination is not empty or not readable (KeyCount={count}); no overwrite")
        return "AWS CLI"

    try:
        import boto3
    except ImportError:
        stop("Neither AWS CLI nor boto3 is available in this environment")

    try:
        boto3.client("sts").get_caller_identity()
        client = boto3.client("s3")
        client.head_bucket(Bucket=BUCKET)
        response = client.list_objects_v2(Bucket=BUCKET, Prefix=PREFIX, MaxKeys=1)
    except Exception as exc:
        stop(f"AWS read-only preflight failed: {type(exc).__name__}: {exc}")

    if response.get("KeyCount", 0):
        stop("S3 destination prefix already contains objects; no overwrite")
    return "boto3"


def main():
    print("\nSEVEN-GAME VERIFIED QC — S3 BACKUP PREFLIGHT (READ ONLY)")
    print("=" * 77)
    root = Path.cwd()
    print("Repository:", root)
    print("Backup:", BACKUP)
    print("S3 destination: s3://" + BUCKET + "/" + PREFIX)

    media = BACKUP / "media"
    if not media.is_dir():
        stop(f"Local image backup not found: {media}")

    source_images = [path for path in media.rglob("*") if path.is_file()]
    if len(source_images) != 6371:
        stop(f"Expected 6,371 copied source images, found {len(source_images)}")
    print(f"\nSource image files: {len(source_images):,}")
    print(f"Source image bytes: {sum(p.stat().st_size for p in source_images):,}")

    base = root / "local_artifacts/fiftyone_exports"
    for game, (dirname, digest, _, _) in CHECKPOINTS.items():
        manifest = base / game / dirname / "qc_checkpoint_manifest.json"
        if not manifest.is_file():
            stop(f"Missing {game} final QC manifest: {manifest}")
        actual = sha256(manifest)
        if actual != digest:
            stop(f"{game} final manifest hash mismatch; expected {digest}, got {actual}")
        print(f"{game} final QC checkpoint: PASS (manifest SHA-256)")

    try:
        import fiftyone as fo
    except ImportError as exc:
        stop(f"FiftyOne unavailable: {exc}")

    verified_total = 0
    used_images = set()
    missing = []
    bad_boxes = []
    for game, (_, _, sample_count, expected_verified) in CHECKPOINTS.items():
        name = f"swiss_nl_{game.lower()}_identity_qc_{STAMP}"
        if not fo.dataset_exists(name):
            stop(f"Missing restored QC dataset: {name}")
        dataset = fo.load_dataset(name)
        if len(dataset) != sample_count:
            stop(f"{game} sample count changed: {len(dataset)} != {sample_count}")
        n_verified = 0
        for sample in dataset.iter_samples():
            for detection in sample.player_detections.detections:
                if getattr(detection, "identity_status", None) != "verified":
                    continue
                n_verified += 1
                path = Path(sample.filepath).resolve()
                used_images.add(path)
                if not path.is_file():
                    missing.append(str(path))
                box = detection.bounding_box
                if (not box or len(box) != 4 or
                    not all(isinstance(v, (int, float)) and math.isfinite(v) for v in box) or
                    box[2] <= 0 or box[3] <= 0):
                    bad_boxes.append(f"{game}/{detection.id}")
        if n_verified != expected_verified:
            stop(f"{game} verified crops changed: {n_verified} != {expected_verified}")
        verified_total += n_verified
        print(f"{game} QC verified crops: {n_verified:,} — PASS")

    if missing:
        stop(f"{len(missing)} verified crop source image files missing; example: {missing[0]}")
    if bad_boxes:
        stop(f"{len(bad_boxes)} invalid crop boxes; example: {bad_boxes[0]}")
    if verified_total != 8510:
        stop(f"Verified crop total differs: {verified_total} != 8510")

    print(f"\nTotal currently verified player crops: {verified_total:,}")
    print(f"Distinct images referenced by verified crops: {len(used_images):,}")
    aws_source = check_aws()
    print(f"AWS authentication and S3 access: PASS ({aws_source})")
    print("Destination prefix: EMPTY — no objects to overwrite")
    print("\nSTATUS: PASS — READY TO PREPARE VERIFIED CROP + SOURCE + QC ARCHIVE")
    print("READ-ONLY: No local files or S3 objects were modified")


if __name__ == "__main__":
    main()
