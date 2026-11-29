#!/usr/bin/env python3
"""Validate and export G07 identity QC without editing any FiftyOne dataset.

Run from the nhl-passing-networks repository root in NHL-FiftyOne-3.12:
    python -u scripts/diagnostics/export_g07_qc_checkpoint.py

Requires 1,269 originally verified player/goalie detections to have complete
QC histories, and an unchanged original collection dataset. Does not copy media:
keep the verified G01-G07 image backup at the recorded path intact.

Creates a timestamped G07 checkpoint containing a native FiftyOne annotation
export, a canonical Extended JSON copy of all saved sample/detection records,
a readable decision CSV, and a SHA-256 manifest. If interrupted, leaves an
INCOMPLETE marker. No restore test or cloud copy is performed by this script.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import fiftyone as fo
from bson import json_util

GAME = "G07"
QC_NAME = "swiss_nl_g07_identity_qc_20261119T072241_309058Z"
ORIGINAL_NAME = "swiss_nl_g07_player_image_review_pilot_v1"
BACKUP = (
    Path.home()
    / "Documents/nhl-research-backups/G01_G07_identity_20261119T072241_309058Z"
)
ROSTER = Path("data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv")
OUTBASE = Path("local_artifacts/fiftyone_exports/G07")
EXPECTED_IMAGES = 1140
EXPECTED_REVIEWED = 1269
EXPECTED_CLASSES = Counter({"player": 7310, "goalie": 597})
ALLOWED_ACTIONS = {"confirm", "correct", "uncertain"}
ACTION_TAGS = {
    "confirm": "qc_identity_ok",
    "correct": "qc_identity_corrected",
    "uncertain": "qc_identity_review",
}
FIELDS_TO_MATCH_HISTORY = (
    "identity_status", "verified_player_id", "verified_player_name",
    "verified_team", "verified_jersey_number",
)
CSV_COLUMNS = (
    "detection_id", "image_filepath", "detection_class",
    "original_player_id", "original_player_name", "original_jersey_number",
    "final_identity_status", "final_player_id", "final_player_name",
    "final_jersey_number", "final_qc_action", "final_review_reason",
    "qc_label_tags", "history_entry_count",
)


def require(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError("STOP: " + message)


def normal(value: object) -> str | None:
    if value is None or str(value).strip() == "":
        return None
    return str(value).strip()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_exclusive(path: Path, data: bytes) -> str:
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    require(path.read_bytes() == data, f"File read-back differs: {path}")
    return sha256_bytes(data)


def write_json_exclusive(path: Path, payload: object) -> str:
    data = (json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    return write_exclusive(path, data)


def snapshot(dataset: fo.Dataset) -> dict:
    return {
        str(sample.id): json.loads(json_util.dumps(
            sample.to_mongo_dict(include_id=True),
            json_options=json_util.CANONICAL_JSON_OPTIONS,
        ))
        for sample in dataset.iter_samples()
    }


def snapshot_digest(records: dict) -> str:
    data = json.dumps(records, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")
    return sha256_bytes(data)


def roster_by_id() -> dict:
    require(ROSTER.is_file(), f"Missing G07 roster; run from repository root: {ROSTER}")
    with ROSTER.open(newline="", encoding="utf-8-sig") as stream:
        entries = [row for row in csv.DictReader(stream)
                   if row["research_game_id"].strip() == GAME
                   and row["dressed"].strip().upper() == "TRUE"]
    ids = {normal(row["player_id"]): row for row in entries}
    require(len(entries) == 44 and len(ids) == 44 and None not in ids,
            "Expected exactly 44 unique dressed G07 SIHF player IDs")
    return ids


def main() -> None:
    print("\nG07 — FINAL QC EXPORT & INTEGRITY CHECK", flush=True)
    print("=" * 74)
    require(fo.dataset_exists(QC_NAME), f"QC dataset missing: {QC_NAME}")
    require(fo.dataset_exists(ORIGINAL_NAME), f"Original dataset missing: {ORIGINAL_NAME}")
    require(BACKUP.is_dir() and not (BACKUP / "INCOMPLETE").exists(),
            f"Verified local image backup missing or incomplete: {BACKUP}")
    require((BACKUP / "BACKUP_VERIFIED.json").is_file(),
            "Backup verification marker missing")
    manifest_path = BACKUP / "backup_manifest.json"
    require(manifest_path.is_file(), "Backup manifest missing")
    source_manifest_hash = sha256_file(manifest_path)
    verified_marker = json.loads((BACKUP / "BACKUP_VERIFIED.json").read_text(encoding="utf-8"))
    require(verified_marker.get("manifest_sha256") == source_manifest_hash,
            "Image-backup manifest checksum does not match verified marker")
    source_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    source_plan = next((x for x in source_manifest.get("datasets", [])
                        if x.get("game_id") == GAME), None)
    require(source_plan is not None, "G07 not present in verified backup manifest")
    roster = roster_by_id()

    qc = fo.load_dataset(QC_NAME)
    qc.reload()
    original = fo.load_dataset(ORIGINAL_NAME)
    original.reload()
    require(qc.persistent and qc.media_type == "image" and len(qc) == EXPECTED_IMAGES,
            "Unexpected QC dataset or image count")
    require(len(original) == EXPECTED_IMAGES, "Unexpected original image count")

    original_before = snapshot_digest(snapshot(original))
    require(original_before == source_plan.get("sample_records_sha256"),
            "Original production G07 differs from November 19 backup. Investigate before export.")

    source_by_id = {}
    original_verified_ids = set()
    source_classes = Counter()
    for sample in original.iter_samples():
        container = getattr(sample, "player_detections", None)
        require(container is not None, "Original sample missing player_detections")
        for det in container.detections:
            did = str(det.id)
            require(did not in source_by_id, f"Duplicate original detection ID: {did}")
            source_by_id[did] = det
            source_classes[det.label] += 1
            if getattr(det, "identity_status", None) == "verified":
                original_verified_ids.add(did)
    require(len(original_verified_ids) == EXPECTED_REVIEWED,
            "Original G07 verified population differs from 1,269")
    require(source_classes == EXPECTED_CLASSES,
            f"Original G07 detection class totals differ: {dict(source_classes)}")

    statuses = Counter()
    periods = Counter()
    all_actions = Counter()
    classes = Counter()
    actions = Counter()
    qc_tags = Counter()
    reviewed_ids = set()
    qc_label_ids = set()
    seen_action_ids = set()
    qc_media_paths = set()
    history_entries = 0
    training_approved = 0
    decision_rows = []
    media_root = (BACKUP / "media").resolve()

    for sample in qc.iter_samples():
        periods[getattr(sample, "period", None)] += 1
        image = Path(sample.filepath).resolve()
        require(image.is_relative_to(media_root) and image.is_file(),
                f"QC sample does not reference an existing backup image: {image}")
        require(str(image) not in qc_media_paths, f"Duplicate QC image path: {image}")
        qc_media_paths.add(str(image))
        require(getattr(sample, "game_id", None) in (GAME, None),
                f"Sample has unexpected game ID: {sample.id}")
        container = getattr(sample, "player_detections", None)
        require(container is not None, f"QC sample missing player detections: {sample.id}")

        for det in container.detections:
            did = str(det.id)
            require(did not in qc_label_ids, f"Duplicate QC detection ID: {did}")
            qc_label_ids.add(did)
            require(did in source_by_id, f"Unknown QC detection ID: {did}")
            source = source_by_id[did]
            require(det.label == source.label and det.bounding_box == source.bounding_box,
                    f"Detection class/bounding box differs from original: {did}")
            classes[det.label] += 1

            status = normal(getattr(det, "identity_status", None)) or "missing"
            statuses[status] += 1
            training_approved += int(getattr(det, "training_approved", False) is True)
            pid = normal(getattr(det, "verified_player_id", None))
            if status == "verified":
                require(pid in roster, f"Verified player missing from G07 roster: {did} -> {pid}")
                row = roster[pid]
                for field, expected in (
                    ("verified_player_name", row["player_name"]),
                    ("verified_team", row["team_id"]),
                    ("verified_jersey_number", str(int(row["player_jersey"]))),
                ):
                    require(normal(getattr(det, field, None)) == normal(expected),
                            f"G07 roster mismatch ({field}) on {did}")
            elif status == "uncertain":
                require(all(normal(getattr(det, field, None)) is None
                            for field in FIELDS_TO_MATCH_HISTORY[1:]),
                        f"Uncertain detection retains active verified identity: {did}")
            else:
                require(status == "unverified", f"Unexpected identity status on {did}: {status}")

            for tag in det.tags or []:
                if str(tag).startswith("qc_"):
                    qc_tags[str(tag)] += 1
            raw = getattr(det, "qc_history_json", None)
            if not raw:
                require(did not in original_verified_ids,
                        f"Originally verified detection lacks QC history: {did}")
                continue
            try:
                history = json.loads(raw)
            except (TypeError, ValueError) as exc:
                raise RuntimeError(f"STOP: Invalid QC history JSON on {did}: {exc}") from exc
            require(isinstance(history, list) and bool(history)
                    and all(isinstance(x, dict) for x in history),
                    f"Invalid/empty QC history list on {did}")
            require(did in original_verified_ids,
                    f"QC history unexpectedly added to originally unverified detection: {did}")
            require(history[0].get("before", {}).get("identity_status") == "verified",
                    f"QC history did not start from verified identity: {did}")
            for field in FIELDS_TO_MATCH_HISTORY:
                require(normal(history[0].get("before", {}).get(field))
                        == normal(getattr(source, field, None)),
                        f"First QC history 'before' differs from original ({field}): {did}")

            last = history[-1]
            final_action = last.get("action")
            require(final_action in ALLOWED_ACTIONS,
                    f"Invalid last QC action on {did}: {final_action}")
            for event in history:
                require(event.get("action") in ALLOWED_ACTIONS,
                        f"Invalid QC action on {did}")
                all_actions[event.get("action")] += 1
                require(normal(event.get("detection_id")) == did,
                        f"QC history detection ID mismatch on {did}")
                action_id = normal(event.get("qc_action_id"))
                if action_id:
                    require(action_id not in seen_action_ids,
                            f"Repeated QC history action UUID: {action_id}")
                    seen_action_ids.add(action_id)
            for field in FIELDS_TO_MATCH_HISTORY:
                require(normal(last.get("after", {}).get(field))
                        == normal(getattr(det, field, None)),
                        f"Last QC history disagrees with current field {field}: {did}")
            require(ACTION_TAGS[final_action] in (det.tags or []),
                    f"Final QC action tag missing: {did}")
            if final_action == "uncertain":
                require(status == "uncertain", f"Final uncertain action/status mismatch: {did}")
            else:
                require(status == "verified", f"Final confirm/correct action/status mismatch: {did}")

            reviewed_ids.add(did)
            actions[final_action] += 1
            history_entries += len(history)
            decision_rows.append({
                "detection_id": did,
                "image_filepath": str(image),
                "detection_class": det.label,
                "original_player_id": normal(history[0]["before"].get("verified_player_id")) or "",
                "original_player_name": normal(history[0]["before"].get("verified_player_name")) or "",
                "original_jersey_number": normal(history[0]["before"].get("verified_jersey_number")) or "",
                "final_identity_status": status,
                "final_player_id": pid or "",
                "final_player_name": normal(getattr(det, "verified_player_name", None)) or "",
                "final_jersey_number": normal(getattr(det, "verified_jersey_number", None)) or "",
                "final_qc_action": final_action,
                "final_review_reason": normal(last.get("reason")) or "",
                "qc_label_tags": ";".join(sorted(tag for tag in (det.tags or []) if tag.startswith("qc_"))),
                "history_entry_count": len(history),
            })

    require(periods == Counter({1: 900, 2: 240}),
            f"Unexpected P1/P2 distribution: {dict(periods)}")
    require(qc_label_ids == set(source_by_id), "QC detection IDs do not match original population")
    require(classes == EXPECTED_CLASSES, f"QC detection class counts changed: {dict(classes)}")
    require(qc_media_paths and len(qc_media_paths) == EXPECTED_IMAGES,
            "QC media population must contain 1,140 distinct images")
    require(reviewed_ids == original_verified_ids and len(reviewed_ids) == EXPECTED_REVIEWED,
            f"QC review incomplete: {len(reviewed_ids)}/{EXPECTED_REVIEWED}")
    require(sum(actions.values()) == EXPECTED_REVIEWED,
            "Final QC action counts do not add up to 1,269")
    require(statuses["verified"] + statuses["uncertain"] == EXPECTED_REVIEWED,
            "Final verified/uncertain count does not match original verified population")
    require(statuses["uncertain"] == actions["uncertain"],
            "Uncertain status and final uncertain actions disagree")
    require(statuses["verified"] == actions["confirm"] + actions["correct"],
            "Verified status and final confirm/correct actions disagree")
    require(statuses["unverified"] == 6638 and sum(statuses.values()) == 7907,
            f"Unverified/detection count changed unexpectedly: {dict(statuses)}")
    require(history_entries >= EXPECTED_REVIEWED,
            "Fewer QC history entries than reviewed detections")
    require(training_approved == 0, "One or more detections has training_approved=True")
    require(actions == Counter({"confirm": 1268, "uncertain": 1}),
            f"Final QC decisions differ from audited G07 results: {dict(actions)}")
    require(all_actions == Counter({"confirm": 1275, "correct": 7, "uncertain": 1}),
            f"QC history action totals differ from audited G07 results: {dict(all_actions)}")
    require(history_entries == 1283,
            f"Expected 1,283 QC history entries; found {history_entries}")
    require(qc_tags["qc_overlap"] == 155,
            f"Expected 155 overlapping-crop tags; found {qc_tags['qc_overlap']}")

    print("QC dataset:", qc.name)
    print("Images:", len(qc))
    print("P1/P2 images:", dict(periods))
    print("Detection classes:", dict(classes))
    print("Identity statuses:", dict(statuses))
    print("Final QC actions:", dict(actions))
    print("All QC history actions:", dict(all_actions))
    print("QC history entries:", history_entries)
    print("QC tags:", dict(qc_tags))
    print("Original production G07 snapshot matches Nov 19 backup: PASS", flush=True)
    print("QC review and roster integrity: PASS", flush=True)

    # Create a separate, new checkpoint. Existing exports are never replaced.
    qc_before = snapshot(qc)
    qc_digest = snapshot_digest(qc_before)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output_folder = OUTBASE / f"g07_qc_final_{stamp}"
    require(not output_folder.exists() and not output_folder.is_symlink(),
            f"Checkpoint destination already exists: {output_folder}")
    OUTBASE.mkdir(parents=True, exist_ok=True)
    output_folder.mkdir(parents=True, exist_ok=False)
    (output_folder / "INCOMPLETE").write_text(
        "Export in progress. Do not treat this checkpoint as complete.\n",
        encoding="utf-8",
    )

    native = output_folder / "fiftyone_native"
    qc.export(
        export_dir=str(native),
        dataset_type=fo.types.FiftyOneDataset,
        export_media=False,
        rel_dir=str(media_root),
    )
    for name in ("metadata.json", "samples.json"):
        native_file = native / name
        require(native_file.is_file(), f"Native FiftyOne export missing {name}")
        json.loads(native_file.read_text(encoding="utf-8"))

    sample_snapshot = output_folder / "qc_sample_records_canonical_extended_json.json"
    write_json_exclusive(sample_snapshot, {
        "dataset": QC_NAME,
        "description": "Canonical Extended JSON; original sample and detection IDs retained",
        "sample_count": EXPECTED_IMAGES,
        "samples_by_id": qc_before,
    })
    require(json.loads(sample_snapshot.read_text(encoding="utf-8"))["samples_by_id"] == qc_before,
            "Canonical JSON export does not match saved snapshot")

    decision_rows.sort(key=lambda r: (r["image_filepath"], r["detection_id"]))
    csv_stream = io.StringIO(newline="")
    writer = csv.DictWriter(csv_stream, fieldnames=list(CSV_COLUMNS))
    writer.writeheader()
    writer.writerows(decision_rows)
    csv_path = output_folder / "qc_review_decisions.csv"
    write_exclusive(csv_path, csv_stream.getvalue().encode("utf-8"))
    with csv_path.open(newline="", encoding="utf-8") as stream:
        require(len(list(csv.DictReader(stream))) == EXPECTED_REVIEWED,
                "QC review CSV read-back count differs from 1,269")

    # Detect any in-flight changes during the snapshot/export operation.
    qc.reload()
    original.reload()
    require(snapshot_digest(snapshot(qc)) == qc_digest,
            "QC dataset changed during export. Keep checkpoint marked INCOMPLETE.")
    require(snapshot_digest(snapshot(original)) == original_before,
            "Original G07 changed during export. Keep checkpoint marked INCOMPLETE.")

    files = []
    for path in sorted(output_folder.rglob("*")):
        if path.is_file() and path.name != "INCOMPLETE":
            files.append({
                "file": path.relative_to(output_folder).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            })

    export_manifest = {
        "checkpoint_type": "G07_final_identity_quality_control",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "fiftyone_version": fo.__version__,
        "qc_dataset": QC_NAME,
        "original_dataset": ORIGINAL_NAME,
        "samples": EXPECTED_IMAGES,
        "period_images": dict(periods),
        "originally_verified_reviewed": len(reviewed_ids),
        "detection_classes": dict(classes),
        "identity_statuses": dict(statuses),
        "final_qc_actions": dict(actions),
        "all_qc_history_actions": dict(all_actions),
        "qc_history_entries": history_entries,
        "intermediate_corrections_preserved": all_actions["correct"],
        "qc_label_tags": dict(qc_tags),
        "training_approved": training_approved,
        "backup_media_root": str(media_root),
        "original_backup_manifest_sha256": source_manifest_hash,
        "qc_sample_records_sha256": qc_digest,
        "source_dataset_unchanged": True,
        "media_embedded": False,
        "restore_test_performed": False,
        "off_device_copy_verified": False,
        "files": files,
    }
    export_manifest_path = output_folder / "qc_checkpoint_manifest.json"
    manifest_hash = write_json_exclusive(export_manifest_path, export_manifest)
    with (output_folder / "qc_checkpoint_manifest.json.sha256").open("x", encoding="utf-8") as stream:
        stream.write(f"{manifest_hash}  qc_checkpoint_manifest.json\n")
    require(sha256_file(export_manifest_path) == manifest_hash,
            "G07 final manifest hash differs on disk")
    for entry in files:
        path = output_folder / entry["file"]
        require(sha256_file(path) == entry["sha256"],
                f"Export file SHA-256 differs: {path}")
    (output_folder / "INCOMPLETE").unlink()

    print("\nG07 — FINAL QC CHECKPOINT")
    print("=" * 74)
    print("Native FiftyOne annotation export: PASS")
    print("Canonical sample-record snapshot: PASS")
    print("QC review decisions CSV: PASS")
    print("Export checksums: PASS")
    print("Original production G07 dataset: UNCHANGED")
    print("QC dataset: UNCHANGED")
    print("Image files: REFERENCED FROM EXISTING VERIFIED BACKUP (not recopied)")
    print("Restore test: NOT YET RUN")
    print("Off-device copy: NOT VERIFIED")
    print("Checkpoint:", output_folder.resolve())
    print("Manifest SHA-256:", manifest_hash)
    print("STATUS: PASS — G07 QC CHECKPOINT WRITTEN")


if __name__ == "__main__":
    main()
