#!/usr/bin/env python3
"""Prepare a checksummed, portable G01-G07 S3 archive. NO CLOUD WRITES.

Run from ~/Documents/github/nhl-passing-networks in NHL-FiftyOne-3.12.

Archives all 6,371 original JPEGs, the full November 19 backup (including
original annotation exports), all seven final QC checkpoint directories, and
8,510 separately rendered verified player crops. Crops are derivatives; source
frames and QC annotations are preserved byte-for-byte. QC tags are metadata,
NOT automatic training approval.

The program NEVER changes existing source files or FiftyOne datasets.
It creates a new stage directory, refusing any existing path. Interrupted runs
leave INCOMPLETE as a warning, and are not safe to upload.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import shutil
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

BUCKET = "ewnike-nhl-passing-networks-2026"
PREFIX = "identity_qc/g01_g07_post_qc_20261126_v1/"
STAMP = "20261119T072241_309058Z"
BACKUP = Path.home() / "Documents/nhl-research-backups" / f"G01_G07_identity_{STAMP}"
STAGE = Path.home() / "Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1"

# Final checkpoint names and expected SHA-256 digests are verified user-reported outputs.
CHECKPOINTS = {
    "G01": ("g01_qc_final_20261120T100238_093480Z", "94c70ac92ac7e5070b482d116c1507628817c66a5c8a5dee9987e43ec9b06c94", 840, 1252),
    "G02": ("g02_qc_final_20261122T063910_047961Z", "5251304c3a7d89ae592f4035af3c33c3e75d86a916b4dc12825edc78bd374ba2", 840, 1167),
    "G03": ("g03_qc_final_20261123T000732_589472Z", "d4652c6d6f3dca478dc959d04d808964f533a4da83ec39ec8f092454c90c6ae5", 1031, 1154),
    "G04": ("g04_qc_final_20261123T194607_380659Z", "bf857dd9f95fd9040bf06c498af4fbca081591bacb18a9f43f9488ab2ce73849", 840, 1232),
    "G05": ("g05_qc_final_20261124T063908_141959Z", "99c14d3df277146cedc9931675e8e8ac08f30e1896c50bb106b53131074efc26", 840, 1236),
    "G06": ("g06_qc_final_20261125T070335_428124Z", "173bdd46002e5c32084d00bdfee18d5d95aec0aca0e403321e026844bed7c88c", 840, 1201),
    "G07": ("g07_qc_final_20261126T061418_627819Z", "a4d59bd789d4053ebbbbfb56559156c73f1a3b31e676302991cc5af4d9e8ac9f", 1140, 1268),
}


def require(condition, message):
    if not condition:
        raise RuntimeError("STOP: " + message)


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_exclusive(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = content.encode("utf-8")
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    require(path.read_bytes() == data, f"write read-back mismatch: {path}")
    return hashlib.sha256(data).hexdigest()


def json_text(value):
    return json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def safe_entry(relative):
    p = Path(relative)
    require(not p.is_absolute() and ".." not in p.parts and relative not in ("", "."),
            f"unsafe manifest entry: {relative}")
    return p


def copy_checked(source, destination, expected_hash=None, expected_size=None):
    require(source.is_file() and not source.is_symlink(), f"missing or linked input: {source}")
    require(not (destination.exists() or destination.is_symlink()), f"destination occupied: {destination}")
    if expected_size is not None:
        require(source.stat().st_size == expected_size, f"source size mismatch: {source}")
    before = sha256_file(source)
    if expected_hash is not None:
        require(before == expected_hash, f"source SHA-256 mismatch: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as inp, destination.open("xb") as out:
        shutil.copyfileobj(inp, out, length=4 * 1024 * 1024)
        out.flush()
        os.fsync(out.fileno())
    require(sha256_file(destination) == before, f"copied file SHA-256 mismatch: {destination}")
    return before


def snapshot_digest(dataset, json_util):
    records = {
        str(sample.id): json.loads(json_util.dumps(
            sample.to_mongo_dict(include_id=True),
            json_options=json_util.CANONICAL_JSON_OPTIONS,
        ))
        for sample in dataset.iter_samples()
    }
    data = json.dumps(records, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def pixel_box(box, width, height):
    require(box is not None and len(box) == 4 and
            all(isinstance(x, (int, float)) and math.isfinite(x) for x in box),
            f"invalid normalized box {box}")
    x, y, w, h = box
    require(w > 0 and h > 0, f"nonpositive box: {box}")
    raw = [math.floor(x * width), math.floor(y * height),
           math.ceil((x + w) * width), math.ceil((y + h) * height)]
    left, top, right, bottom = raw
    clamped = [max(0, min(width, left)), max(0, min(height, top)),
               max(0, min(width, right)), max(0, min(height, bottom))]
    require(clamped[2] > clamped[0] and clamped[3] > clamped[1],
            f"crop empty after clamping: {box}")
    return clamped, clamped != raw


def verify_source_manifests(repo):
    require(not STAGE.exists() and not STAGE.is_symlink(),
            f"archive staging directory already exists: {STAGE}. Never overwrite it.")
    require(BACKUP.is_dir() and not (BACKUP / "INCOMPLETE").exists(),
            f"backup missing or incomplete: {BACKUP}")
    source_manifest_path = BACKUP / "backup_manifest.json"
    marker_path = BACKUP / "BACKUP_VERIFIED.json"
    require(source_manifest_path.is_file() and marker_path.is_file(),
            "November 19 image backup manifest/verification marker missing")
    backup_hash = sha256_file(source_manifest_path)
    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    require(marker.get("manifest_sha256") == backup_hash, "original image backup manifest mismatch")
    backup_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    require(len(backup_manifest.get("files", [])) == 6416,
            "expected 6,416 entries in original backup manifest")
    media_files = [p for p in (BACKUP / "media").rglob("*") if p.is_file()]
    require(len(media_files) == 6371, f"expected 6,371 original images; found {len(media_files)}")

    manifests = {}
    export_root = repo / "local_artifacts/fiftyone_exports"
    for game, (folder, expected, _sample_count, _verified_count) in CHECKPOINTS.items():
        src = export_root / game / folder
        manifest_path = src / "qc_checkpoint_manifest.json"
        require(src.is_dir() and not (src / "INCOMPLETE").exists(),
                f"missing or incomplete QC export: {src}")
        require(manifest_path.is_file() and sha256_file(manifest_path) == expected,
                f"{game} QC manifest does not match verified checksum")
        doc = json.loads(manifest_path.read_text(encoding="utf-8"))
        require(doc.get("originally_verified_reviewed", doc.get("qc_reviewed_orig_verified")) == {"G01":1327,"G02":1179,"G03":1156,"G04":1243,"G05":1247,"G06":1202,"G07":1269}[game],
                f"{game} checkpoint review coverage differs")
        for entry in doc.get("files", []):
            p = src / safe_entry(entry["file"])
            require(p.is_file() and not p.is_symlink() and p.stat().st_size == entry["bytes"],
                    f"{game} checkpoint file missing or size mismatched: {p}")
        manifests[game] = (src, doc)
    return backup_manifest, backup_hash, manifests


def main():
    import fiftyone as fo
    from bson import json_util
    from PIL import Image

    repo = Path.cwd().resolve()
    require((repo / "data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv").is_file(),
            "run from the NHL repository root")
    print("\nSEVEN-GAME POST-QC — BUILD VERIFIED S3 ARCHIVE (LOCAL ONLY)", flush=True)
    print("=" * 78)
    print("AWS destination (NOT UPLOADED BY THIS SCRIPT): s3://" + BUCKET + "/" + PREFIX)
    print("Local staging location:", STAGE)

    backup_manifest, backup_hash, checkpoint_manifests = verify_source_manifests(repo)
    verified_total = 0
    samples_verified = Counter()
    source_media_root = (BACKUP / "media").resolve()

    # Preflight QC snapshots against frozen final checkpoints: prevents exporting
    # crops whose identity fields have changed since the final QC export.
    for game, (_folder, _expected_sha, sample_count, expected_verified) in CHECKPOINTS.items():
        dsname = f"swiss_nl_{game.lower()}_identity_qc_{STAMP}"
        require(fo.dataset_exists(dsname), f"QC dataset missing: {dsname}")
        ds = fo.load_dataset(dsname)
        ds.reload()
        require(len(ds) == sample_count, f"{game} sample count changed")
        saved_digest = checkpoint_manifests[game][1].get("qc_sample_records_sha256")
        require(saved_digest is not None, f"{game} checkpoint lacks snapshot digest")
        actual = snapshot_digest(ds, json_util)
        require(actual == saved_digest,
                f"{game} live QC dataset differs from final checkpoint; pause and investigate, do not archive mismatched data")
        n = 0
        for sample in ds.iter_samples():
            image = Path(sample.filepath).resolve()
            require(image.is_file() and image.is_relative_to(source_media_root),
                    f"{game} image outside verified backup: {image}")
            for det in sample.player_detections.detections:
                if getattr(det, "identity_status", None) != "verified":
                    continue
                pid = getattr(det, "verified_player_id", None)
                require(pid is not None and str(pid).strip(),
                        f"{game} verified detection missing player ID {det.id}")
                n += 1
        require(n == expected_verified, f"{game} expected {expected_verified} verified crops, got {n}")
        verified_total += n
        samples_verified[game] = n
        print(f"{game}: frozen QC snapshot matches final checkpoint | {n:,} verified", flush=True)
    require(verified_total == 8510, "verified crop population differs from 8,510")

    # Stage is a real copy, NOT hardlinks/symlinks to the earlier local backup.
    # Leave enough disk space for images, crops, and metadata.
    source_size = sum(x["bytes"] for x in backup_manifest["files"])
    checkpoint_size = sum(p.stat().st_size for src, _ in checkpoint_manifests.values()
                          for p in src.rglob("*") if p.is_file())
    needed = source_size + checkpoint_size + 2 * 1024**3  # crop/headroom
    STAGE.parent.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(STAGE.parent).free
    require(free > needed,
            f"not enough free disk for staging ({free / 1e9:.2f} GB available; "
            f"need at least {needed / 1e9:.2f} GB)")

    STAGE.mkdir(parents=False, exist_ok=False)
    write_exclusive(STAGE / "INCOMPLETE", "Archive preparation interrupted or not yet verified. DO NOT UPLOAD.\n")

    # Copy ALL original verified backup content: 6,371 JPEGs plus its native
    # annotation exports, original snapshots, roster, and plugin copies.
    all_backup_files = sorted((p for p in BACKUP.rglob("*") if p.is_file()))
    require(not any(p.is_symlink() for p in all_backup_files), "symlink in original backup")
    known = {e["path"]: e for e in backup_manifest["files"]}
    for i, src in enumerate(all_backup_files, 1):
        rel = src.relative_to(BACKUP)
        entry = known.get(rel.as_posix())
        copy_checked(src, STAGE / "original_backup" / rel,
                     expected_hash=(entry or {}).get("sha256"),
                     expected_size=(entry or {}).get("bytes"))
        if i % 500 == 0 or i == len(all_backup_files):
            print(f"Original backup: {i:,}/{len(all_backup_files):,} files copied and SHA-256 verified", flush=True)
    require(len([x for x in (STAGE / "original_backup/media").rglob("*") if x.is_file()]) == 6371,
            "staged original JPEG count differs")

    # Copy the seven *final* QC export folders without editing native FiftyOne JSON.
    for game, (src, manifest) in checkpoint_manifests.items():
        target = STAGE / "qc_final_checkpoints" / game / src.name
        for source in sorted(p for p in src.rglob("*") if p.is_file()):
            rel = source.relative_to(src)
            matching = next((e for e in manifest.get("files", []) if e["file"] == rel.as_posix()), None)
            copy_checked(source, target / rel,
                         expected_hash=(matching or {}).get("sha256"),
                         expected_size=(matching or {}).get("bytes"))
        print(f"{game}: final QC checkpoint copied with verified hashes", flush=True)

    # Save one separately rendered JPEG crop per VERIFIED detection. The original
    # frames above are always retained byte-for-byte. Never discard overlap/bench
    # crops here: use their QC tags later for training selection.
    fields = ["game_id", "period", "sample_id", "detection_id", "detection_class",
              "sihf_player_id", "player_name", "team_id", "jersey_number", "qc_tags",
              "source_image", "crop_file", "image_width", "image_height",
              "bbox_normalized", "bbox_pixels", "clipped_at_image_edge", "sha256"]
    csv_path = STAGE / "verified_crops_manifest.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for game, (_folder, _expected_sha, _sample_count, expected_verified) in CHECKPOINTS.items():
            ds = fo.load_dataset(f"swiss_nl_{game.lower()}_identity_qc_{STAMP}")
            count = 0
            for sample in ds.iter_samples():
                source = Path(sample.filepath).resolve()
                relative_image = source.relative_to(source_media_root)
                archive_image_rel = Path("original_backup/media") / relative_image
                # Each full-frame image is decoded only once, regardless of how many
                # verified detections it contains.
                verified = [d for d in sample.player_detections.detections
                            if getattr(d, "identity_status", None) == "verified"]
                if not verified:
                    continue
                with Image.open(source) as frame:
                    frame.load()
                    width, height = frame.size
                    for det in verified:
                        did = str(det.id)
                        pid = str(det.verified_player_id)
                        rel = Path("verified_crops") / game / pid / f"{did}.jpg"
                        dest = STAGE / rel
                        require(not dest.exists(), f"duplicate verified detection ID: {did}")
                        bounds, clipped = pixel_box(det.bounding_box, width, height)
                        crop = frame.crop(tuple(bounds))
                        if crop.mode not in ("RGB", "L"):
                            crop = crop.convert("RGB")
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        # Make a fresh JPEG derivative. Original JPEG pixels/files are
                        # unchanged and recoverable from the archive above.
                        with dest.open("xb") as output:
                            crop.save(output, format="JPEG", quality=95, subsampling=0)
                            output.flush()
                            os.fsync(output.fileno())
                        require(dest.is_file() and dest.stat().st_size > 0,
                                f"empty rendered crop: {dest}")
                        crop_sha = sha256_file(dest)
                        writer.writerow({
                            "game_id": game,
                            "period": getattr(sample, "period", ""),
                            "sample_id": str(sample.id),
                            "detection_id": did,
                            "detection_class": det.label,
                            "sihf_player_id": pid,
                            "player_name": getattr(det, "verified_player_name", "") or "",
                            "team_id": getattr(det, "verified_team", "") or "",
                            "jersey_number": getattr(det, "verified_jersey_number", "") or "",
                            "qc_tags": ";".join(sorted(x for x in (det.tags or []) if str(x).startswith("qc_"))),
                            "source_image": archive_image_rel.as_posix(),
                            "crop_file": rel.as_posix(),
                            "image_width": width,
                            "image_height": height,
                            "bbox_normalized": json.dumps(det.bounding_box),
                            "bbox_pixels": json.dumps(bounds),
                            "clipped_at_image_edge": clipped,
                            "sha256": crop_sha,
                        })
                        count += 1
                        if count % 500 == 0:
                            print(f"{game}: {count:,}/{expected_verified:,} crops prepared", flush=True)
            require(count == expected_verified,
                    f"{game}: expected {expected_verified} crops, actually created {count}")
            print(f"{game}: {count:,} verified player crops prepared", flush=True)
    require(sum(samples_verified.values()) == 8510, "final crop total differs")

    instructions = f"""# G01–G07 post-QC research archive

This archive includes all 6,371 ORIGINAL full-frame JPEGs; the entire verified
November 19 source backup (original FiftyOne annotations, image paths, rosters,
plugin source); all seven final QC exports; and 8,510 JPEG player crops rendered
from the current **verified** detections in the frozen QC datasets.

Source image bytes and final QC export files were copied without modification.
The 8,510 JPEG crops are DERIVED objects, not exact byte-for-byte copies of
full-frame pixel regions. Their bounding-box coordinates and image provenance
are recorded in `verified_crops_manifest.csv`.

Archive structure:
- `original_backup/media/`: all 6,371 source full-frame JPEGs
- `original_backup/datasets/`: original identity collection exports
- `qc_final_checkpoints/Gxx/`: completed QC exports and review histories
- `verified_crops/Gxx/SIHF_ID/DETECTION_ID.jpg`: reviewed and verified crops
- `verified_crops_manifest.csv`: crop identities, bounds, QC tags, hashes
- `archive_manifest.json`: SHA-256/size for every staged object

This preserves QC overlap and bench flags as-is, without excluding/deleting
any verified observation. Training approval remains independent of archival
eligibility. Uncertain identities remain in the complete QC annotations but
are not included in the `verified_crops/` collection.

Intended S3 prefix: `s3://{BUCKET}/{PREFIX}`

RESTORATION NOTE: The original native FiftyOne JSON may contain paths from the
source Mac. When restoring elsewhere, provide the appropriate new media root
(e.g. `original_backup/media`) and perform an independent test before treating
this archive as a validated full restoration.

No local dataset is changed by the staging script; cloud upload is a separate,
explicit operation with its own S3 inventory and checksum verification.
"""
    write_exclusive(STAGE / "README.md", instructions)

    # Independently recheck that live snapshots were not altered during work.
    for game, (_, manifest) in checkpoint_manifests.items():
        ds = fo.load_dataset(f"swiss_nl_{game.lower()}_identity_qc_{STAMP}")
        ds.reload()
        require(snapshot_digest(ds, json_util) == manifest["qc_sample_records_sha256"],
                f"{game} QC changed during staging: do not upload incomplete archive")

    # Complete file inventory: all objects the uploader must transfer.
    entries = []
    for path in sorted(p for p in STAGE.rglob("*") if p.is_file() and p.name != "INCOMPLETE"):
        rel = path.relative_to(STAGE).as_posix()
        entries.append({"path": rel, "bytes": path.stat().st_size,
                        "sha256": sha256_file(path)})
    require(sum(x["path"].startswith("verified_crops/") for x in entries) == 8510,
            "final archive has wrong crop count")
    require(sum(x["path"].startswith("original_backup/media/") for x in entries) == 6371,
            "final archive has wrong source image count")
    archive_doc = {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "bucket": BUCKET,
        "prefix": PREFIX,
        "original_backup_manifest_sha256": backup_hash,
        "qc_final_checkpoint_manifest_sha256": {game: CHECKPOINTS[game][1] for game in CHECKPOINTS},
        "source_images": 6371,
        "verified_crops": 8510,
        "verified_counts_by_game": dict(samples_verified),
        "file_count_excluding_archive_manifest": len(entries),
        "files": entries,
    }
    hash_value = write_exclusive(STAGE / "archive_manifest.json", json_text(archive_doc))
    write_exclusive(STAGE / "archive_manifest.json.sha256", f"{hash_value}  archive_manifest.json\n")
    write_exclusive(STAGE / "STAGING_VERIFIED.json", json_text({
        "archive_manifest_sha256": hash_value,
        "original_backup_manifest_sha256": backup_hash,
        "source_images": 6371,
        "verified_crops": 8510,
        "status": "PASS",
    }))
    (STAGE / "INCOMPLETE").unlink()
    print("\nG01-G07 — VERIFIED LOCAL ARCHIVE READY FOR S3", flush=True)
    print("=" * 78)
    print("Original source JPEGs:", 6371)
    print("Verified player crops:", 8510)
    print("Final QC checkpoints:", 7)
    print("Manifest-listed files:", len(entries))
    print("Manifest SHA-256:", hash_value)
    print("Local archive:", STAGE)
    print("Destination (not uploaded): s3://" + BUCKET + "/" + PREFIX)
    print("STATUS: PASS — LOCAL STAGING COMPLETE; NO S3 OBJECTS MODIFIED", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nINTERRUPTED — do not upload a folder containing INCOMPLETE", file=sys.stderr)
        raise
    except Exception as exc:
        print(f"\n{type(exc).__name__}: {exc}", file=sys.stderr)
        print("No cleanup attempted. Existing datasets and backups were not modified.", file=sys.stderr)
        raise
