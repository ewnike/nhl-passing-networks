#!/usr/bin/env python3
"""Export a verified, non-destructive G05 QC checkpoint from FiftyOne 1.8.x.

Run from ~/Documents/github/nhl-passing-networks in NHL-FiftyOne-3.12:
    python -u scripts/diagnostics/export_g05_qc_checkpoint.py

This is a checkpoint, not a MongoDB backup. It exports all 840 samples and
all player/goalie and other detections, including all QC history and tags.
It does not duplicate media: the 840 JPEGs remain in the verified G01-G07
backup, whose path is recorded in the checkpoint. Keep that backup intact.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import fiftyone as fo
from bson import json_util

QC_NAME = "swiss_nl_g05_identity_qc_20261119T072241_309058Z"
ORIGINAL_NAME = "swiss_nl_g05_player_image_review_pilot_v1"
BACKUP = Path.home() / "Documents/nhl-research-backups/G01_G07_identity_20261119T072241_309058Z"
OUTBASE = Path("local_artifacts/fiftyone_exports/G05")
EXPECTED_SAMPLE_COUNT = 840
EXPECTED_REVIEWED = 1247
# Lock this export to the completed G05 audit posted on 2026-11-24.
# Any intervening labeling changes should be investigated and re-audited.
EXPECTED_CLASSES = Counter({"player": 5782, "goalie": 486})
EXPECTED_STATUSES = Counter({"verified": 1236, "uncertain": 11, "unverified": 5021})
EXPECTED_FINAL_ACTIONS = Counter({"confirm": 1232, "correct": 4, "uncertain": 11})
EXPECTED_QC_TAGS = Counter({
    "qc_identity_ok": 1232,
    "qc_identity_corrected": 4,
    "qc_identity_review": 11,
    "qc_overlap": 122,
})
EXPECTED_HISTORY_ENTRIES = 1262
# Audited roster correction: HC Davos #70 Enzo Corvi to #55 Calle Andersson
FLAGGED_DETECTION_ID = "6afb3771bee4d3d2700fb77c"
EXPECTED_PREVIOUS_SIHF_ID = "143575"  # Enzo Corvi, #70
EXPECTED_CORRECT_SIHF_ID = "322236"   # Calle Andersson, #55


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError("STOP: " + message)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def save_json_exclusive(path: Path, payload: object) -> str:
    data = (json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    require(path.read_bytes() == data, f"Write/read-back mismatch: {path}")
    return sha256_bytes(data)


def snapshot(dataset: fo.Dataset) -> dict:
    # Extended JSON preserves MongoDB ObjectIds, datetimes, and dynamic fields.
    return {
        str(sample.id): json.loads(json_util.dumps(
            sample.to_mongo_dict(include_id=True),
            json_options=json_util.CANONICAL_JSON_OPTIONS,
        ))
        for sample in dataset.iter_samples()
    }


def snapshot_digest(records: dict) -> str:
    payload = json.dumps(records, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    return sha256_bytes(payload)


def main() -> None:
    print("\nG05 — FINAL QC EXPORT & INTEGRITY CHECK", flush=True)
    print("=" * 74)
    require(fo.dataset_exists(QC_NAME), f"QC dataset missing: {QC_NAME}")
    require(fo.dataset_exists(ORIGINAL_NAME), f"Collection dataset missing: {ORIGINAL_NAME}")
    require(BACKUP.is_dir(), f"Original image/annotation backup missing: {BACKUP}")
    require(not (BACKUP / "INCOMPLETE").exists(), "Image backup is marked INCOMPLETE")
    require((BACKUP / "BACKUP_VERIFIED.json").is_file(), "Image backup has no verification marker")

    original_manifest_path = BACKUP / "backup_manifest.json"
    require(original_manifest_path.is_file(), "Original backup manifest missing")
    original_manifest = json.loads(original_manifest_path.read_text(encoding="utf-8"))
    marker = json.loads((BACKUP / "BACKUP_VERIFIED.json").read_text(encoding="utf-8"))
    require(marker.get("manifest_sha256") == sha256_file(original_manifest_path),
            "Original backup manifest checksum does not match its verified marker")
    g05_plan = next((item for item in original_manifest.get("datasets", [])
                     if item.get("game_id") == "G05"), None)
    require(g05_plan is not None, "G05 missing from backup manifest")

    qc = fo.load_dataset(QC_NAME)
    qc.reload()
    original = fo.load_dataset(ORIGINAL_NAME)
    original.reload()
    require(qc.persistent and qc.media_type == "image" and len(qc) == EXPECTED_SAMPLE_COUNT,
            "QC dataset is not the expected persistent 840-image dataset")
    require(len(original) == EXPECTED_SAMPLE_COUNT, "Original dataset size differs")

    # Verify production G05 remains identical to its pre-QC backup snapshot.
    original_before = snapshot_digest(snapshot(original))
    require(original_before == g05_plan["sample_records_sha256"],
            "Original G05 annotations differ from the original backup. Stop and investigate.")

    # Establish the original label population directly from the preserved
    # production dataset; this detects unexpected class or ID changes in QC.
    original_classes = Counter()
    original_verified_ids = set()
    original_label_ids = set()
    for source_sample in original.iter_samples():
        labels = getattr(source_sample, "player_detections", None)
        require(labels is not None, "Production image missing player_detections")
        for det in labels.detections:
            did = str(det.id)
            require(did not in original_label_ids,
                    f"Duplicate original detection ID: {did}")
            original_label_ids.add(did)
            original_classes[det.label] += 1
            if getattr(det, "identity_status", None) == "verified":
                original_verified_ids.add(did)
    require(len(original_verified_ids) == EXPECTED_REVIEWED,
            "Production G05 original verified count is not 1247")

    status = Counter()
    classes = Counter()
    final_actions = Counter()
    tags = Counter()
    reviewed_ids = set()
    history_entries = 0
    training_approved = 0
    issues = []
    all_image_paths = set()
    qc_label_ids = set()
    flagged_record = None
    flagged_history = None
    media_root = (BACKUP / "media").resolve()

    for sample in qc.iter_samples():
        image = Path(sample.filepath).resolve()
        require(image.is_relative_to(media_root), f"QC image outside backup: {image}")
        require(image.is_file(), f"Missing image: {image}")
        require(str(image) not in all_image_paths, f"Duplicate image path: {image}")
        all_image_paths.add(str(image))
        require(getattr(sample, "game_id", None) == "G05", "Non-G05 sample found")

        for det in sample.player_detections.detections:
            classes[det.label] += 1
            did = str(det.id)
            require(did not in qc_label_ids, f"Duplicate QC detection ID: {did}")
            qc_label_ids.add(did)
            if did == FLAGGED_DETECTION_ID:
                flagged_record = {
                    "detection_id": did,
                    "filepath": sample.filepath,
                    "detection_class": det.label,
                    "identity_status": getattr(det, "identity_status", None),
                    "verified_player_id": getattr(det, "verified_player_id", None),
                    "verified_player_name": getattr(det, "verified_player_name", None),
                    "verified_jersey_number": getattr(det, "verified_jersey_number", None),
                    "qc_label_tags": list(det.tags or []),
                }
            identity = str(getattr(det, "identity_status", None) or "missing")
            status[identity] += 1
            training_approved += bool(getattr(det, "training_approved", False))
            for tag in det.tags or []:
                if tag.startswith("qc_"):
                    tags[tag] += 1

            raw = getattr(det, "qc_history_json", None)
            if not raw:
                if identity in ("verified", "uncertain"):
                    issues.append(f"Reviewed/uncertain identity missing QC history: {did}")
                continue
            try:
                events = json.loads(raw)
                require(isinstance(events, list) and bool(events),
                        f"Empty QC history for {did}")
                first = events[0]
                last = events[-1]
                require(first["before"]["identity_status"] == "verified",
                        f"QC history did not begin from verified status: {did}")
                require(last["after"]["identity_status"] == identity,
                        f"Last QC history status mismatch: {did}")
                expected_id = last["after"].get("verified_player_id")
                actual_id = getattr(det, "verified_player_id", None)
                require(str(expected_id) == str(actual_id),
                        f"Last QC history player ID mismatch: {did}")

                for field in ("verified_player_name", "verified_team", "verified_jersey_number"):
                    require(str(last["after"].get(field)) == str(getattr(det, field, None)),
                            f"Last QC history {field} mismatch: {did}")
                require(did not in reviewed_ids, f"Duplicate detection ID: {did}")
                reviewed_ids.add(did)
                history_entries += len(events)
                final_actions[last["action"]] += 1
                if did == FLAGGED_DETECTION_ID:
                    flagged_history = events
            except (ValueError, KeyError, TypeError, RuntimeError) as exc:
                issues.append(f"Invalid QC history {did}: {exc}")

    require(not issues, f"QC history issues: {issues[:5]}")
    require(classes == original_classes,
            f"G05 detection classes changed relative to production: {dict(classes)}")
    require(qc_label_ids == original_label_ids,
            "G05 player/goalie detection IDs do not match original backup population")
    require(reviewed_ids == original_verified_ids,
            "Reviewed IDs do not exactly match the 1247 originally verified detections")
    require(len(reviewed_ids) == EXPECTED_REVIEWED,
            f"G05 QC review incomplete: {len(reviewed_ids)}/{EXPECTED_REVIEWED} reviewed")
    require(sum(final_actions.values()) == EXPECTED_REVIEWED,
            "Final QC decisions do not cover the original 1,247 identities")
    require(history_entries >= EXPECTED_REVIEWED,
            "Unexpectedly fewer history entries than reviewed detections")
    require(training_approved == 0, "Training approval was changed")
    require(len(all_image_paths) == EXPECTED_SAMPLE_COUNT, "QC images are incomplete")
    require(set(status) <= {"verified", "uncertain", "unverified"},
            f"Unexpected G05 identity statuses: {dict(status)}")
    require(set(final_actions) <= {"confirm", "correct", "uncertain"},
            f"Unexpected G05 QC actions: {dict(final_actions)}")
    require(status["verified"] + status["uncertain"] == EXPECTED_REVIEWED,
            "Verified/uncertain identity counts do not reconcile to 1247")
    require(status["uncertain"] == final_actions["uncertain"],
            "Uncertain identity status count disagrees with final QC actions")
    require(status["verified"] == final_actions["confirm"] + final_actions["correct"],
            "Verified identity status count disagrees with final QC actions")
    require(len(qc_label_ids) == sum(status.values()),
            "QC player/goalie label inventory disagrees with status counts")
    require(classes == EXPECTED_CLASSES,
            f"G05 classes changed since final audit: {dict(classes)}")
    require(status == EXPECTED_STATUSES,
            f"G05 identity statuses changed since final audit: {dict(status)}")
    require(final_actions == EXPECTED_FINAL_ACTIONS,
            f"G05 final actions changed since final audit: {dict(final_actions)}")
    require(tags == EXPECTED_QC_TAGS,
            f"G05 QC tag counts changed since final audit: {dict(tags)}")
    require(history_entries == EXPECTED_HISTORY_ENTRIES,
            f"G05 history-entry count changed since final audit: {history_entries}")
    require(flagged_record is not None and flagged_history is not None,
            "Required G05 #55 detection/history is missing; investigate before export")
    require(str(flagged_record["verified_player_id"]) == EXPECTED_CORRECT_SIHF_ID,
            "G05 #55 detection is not currently assigned to Andersson (322236)")
    require(str(flagged_record["verified_jersey_number"]) == "55" and
            flagged_record["verified_player_name"] == "Andersson Calle" and
            flagged_record["identity_status"] == "verified" and
            "qc_identity_corrected" in flagged_record["qc_label_tags"],
            "G05 #55 roster fields or correction tag are inconsistent")
    correction_verified = any(
        event.get("action") == "correct" and
        str(event.get("before", {}).get("verified_player_id")) == EXPECTED_PREVIOUS_SIHF_ID and
        str(event.get("after", {}).get("verified_player_id")) == EXPECTED_CORRECT_SIHF_ID
        for event in flagged_history
    )
    require(correction_verified,
            "G05 audited correction #70 Corvi -> #55 Andersson is absent")

    print("QC dataset:", qc.name)
    print("Images:", len(qc))
    print("Detection classes:", dict(classes))
    print("Identity statuses:", dict(status))
    print("Final actions:", dict(final_actions))
    print("History entries:", history_entries)
    print("QC label tags:", dict(tags))
    print("Audit totals match the 2026-11-24 G05 completion audit: PASS")
    print("Required #70 -> #55 correction verified: PASS", flagged_record)
    print("Original collection snapshot matches November 19 backup: PASS", flush=True)

    # Snapshot the exact bytes represented in memory before writing output.
    qc_before = snapshot(qc)
    qc_digest = snapshot_digest(qc_before)
    output_folder = OUTBASE / ("g05_qc_final_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ"))
    require(not output_folder.exists() and not output_folder.is_symlink(),
            f"Export destination already exists: {output_folder}")
    output_folder.mkdir(parents=True, exist_ok=False)
    (output_folder / "INCOMPLETE").write_text("Export in progress; do not treat as final.\n", encoding="utf-8")

    # Native FiftyOne export is restorable with the existing image backup.
    native = output_folder / "fiftyone_native"
    qc.export(export_dir=str(native), dataset_type=fo.types.FiftyOneDataset,
              export_media=False, rel_dir=str(media_root))
    for name in ("metadata.json", "samples.json"):
        required = native / name
        require(required.is_file(), f"Native FiftyOne export is missing {name}")
        json.loads(required.read_text(encoding="utf-8"))

    sample_snapshot = output_folder / "qc_sample_records_canonical_extended_json.json"
    save_json_exclusive(sample_snapshot, {
        "dataset": QC_NAME,
        "description": "Canonical Extended JSON; original QC detection/sample IDs retained",
        "sample_count": EXPECTED_SAMPLE_COUNT,
        "samples_by_id": qc_before,
    })
    # Independently read and compare JSON; don't just trust the hash.
    reread = json.loads(sample_snapshot.read_text(encoding="utf-8"))
    require(reread["samples_by_id"] == qc_before, "QC JSON snapshot read-back differs")

    qc.reload()
    original.reload()
    require(snapshot_digest(snapshot(qc)) == qc_digest,
            "QC dataset changed during export. Keep folder marked INCOMPLETE and investigate.")
    require(snapshot_digest(snapshot(original)) == original_before,
            "Original G05 dataset changed during export. Investigate before proceeding.")

    files = []
    for path in sorted(output_folder.rglob("*")):
        if path.is_file() and path.name != "INCOMPLETE":
            files.append({
                "file": path.relative_to(output_folder).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            })
    manifest = {
        "checkpoint_type": "G05_final_identity_quality_control",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "fiftyone_version": fo.__version__,
        "qc_dataset": QC_NAME,
        "original_dataset": ORIGINAL_NAME,
        "samples": len(qc),
        "qc_reviewed_orig_verified": len(reviewed_ids),
        "detection_classes": dict(classes),
        "identity_statuses": dict(status),
        "final_qc_actions": dict(final_actions),
        "qc_history_entries": history_entries,
        "qc_label_tags": dict(tags),
        "verified_correction_70_to_55": flagged_record,
        "correction_70_to_55_history_verified": correction_verified,
        "training_approved": training_approved,
        "backup_media_root": str(media_root),
        "original_backup_manifest_sha256": sha256_file(original_manifest_path),
        "qc_sample_records_sha256": qc_digest,
        "source_dataset_unchanged": True,
        "restore_test_performed": False,
        "off_device_copy_verified": False,
        "media_embedded": False,
        "files": files,
    }
    manifest_path = output_folder / "qc_checkpoint_manifest.json"
    manifest_hash = save_json_exclusive(manifest_path, manifest)
    with (output_folder / "qc_checkpoint_manifest.json.sha256").open("x", encoding="utf-8") as stream:
        stream.write(f"{manifest_hash}  qc_checkpoint_manifest.json\n")
    require(sha256_file(manifest_path) == manifest_hash, "Final manifest hash mismatch")
    for item in files:
        file_path = output_folder / item["file"]
        require(sha256_file(file_path) == item["sha256"], f"Export file checksum mismatch: {file_path}")
    (output_folder / "INCOMPLETE").unlink()

    print("\nG05 — FINAL QC CHECKPOINT", flush=True)
    print("=" * 74)
    print("Native FiftyOne annotation export: PASS")
    print("Canonical sample-record snapshot: PASS")
    print("Export checksums: PASS")
    print("Original production G05 dataset: UNCHANGED")
    print("QC dataset: UNCHANGED")
    print("Image files: REFERENCED FROM EXISTING VERIFIED BACKUP (not recopied)")
    print("Restore test: NOT YET RUN")
    print("Off-device copy: NOT VERIFIED")
    print("Checkpoint:", output_folder.resolve())
    print("Manifest SHA-256:", manifest_hash)
    print("STATUS: PASS — G05 QC CHECKPOINT WRITTEN")
    print("Audited #70 Corvi -> #55 Andersson correction: PASS")


if __name__ == "__main__":
    main()
