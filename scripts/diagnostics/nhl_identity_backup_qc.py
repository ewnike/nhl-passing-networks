#!/usr/bin/env python3
"""Back up G01-G07 identity-review images/annotations; open isolated FiftyOne QC.

Run in the existing NHL-FiftyOne-3.12 environment. No source dataset is edited.
Subcommands: backup, verify, qc. No cloud upload, deletion, or model inference.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
from datetime import datetime, timezone
from typing import Any

GAMES = tuple(f"G{n:02d}" for n in range(1, 8))
DEFAULT_REPO = Path.home() / "Documents/github/nhl-passing-networks"
DEFAULT_DEST = Path.home() / "Documents/nhl-research-backups"
ROSTER_REL = Path("data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv")


def require(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError(message)


def dataset_name(game: str) -> str:
    return f"swiss_nl_{game.lower()}_player_image_review_pilot_v1"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path: Path, obj: Any) -> None:
    data = (json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    require(path.read_bytes() == data, f"Write read-back failed: {path}")


def fo_modules():
    import fiftyone as fo
    from bson import json_util
    return fo, json_util


def snapshot(ds, json_util) -> dict:
    """Canonical Extended JSON preserves ObjectIds/dates and all dynamic fields."""
    return {
        str(s.id): json.loads(json_util.dumps(
            s.to_mongo_dict(include_id=True),
            json_options=json_util.CANONICAL_JSON_OPTIONS,
        ))
        for s in ds.iter_samples()
    }


def snapshot_digest(records: dict) -> str:
    return hashlib.sha256(json.dumps(records, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def file_entry(root: Path, path: Path) -> dict:
    require(not path.is_symlink(), f"Backup must contain real files, not symlinks: {path}")
    return {"path": path.relative_to(root).as_posix(),
            "bytes": path.stat().st_size, "sha256": sha256(path)}


def safe_child(root: Path, relative: str) -> Path:
    p = Path(relative)
    require(not p.is_absolute() and ".." not in p.parts, f"Unsafe backup path: {relative}")
    child = root / p
    require(child.resolve().is_relative_to(root.resolve()), f"Path escapes backup: {relative}")
    return child


def load_backup(path: Path) -> tuple[dict, str]:
    require(not (path / "INCOMPLETE").exists(), "Backup is incomplete. Do not use it for QC.")
    marker = json.loads((path / "BACKUP_VERIFIED.json").read_text(encoding="utf-8"))
    digest = sha256(path / "backup_manifest.json")
    require(marker["manifest_sha256"] == digest, "Backup manifest checksum mismatch")
    return json.loads((path / "backup_manifest.json").read_text(encoding="utf-8")), digest


def verify_backup(path: Path) -> dict:
    path = path.expanduser().resolve()
    manifest, _ = load_backup(path)
    require(manifest["schema_version"] == 1, "Unsupported backup format")
    print(f"\nVerifying backup: {path}", flush=True)
    for n, entry in enumerate(manifest["files"], 1):
        target = safe_child(path, entry["path"])
        require(target.is_file() and not target.is_symlink(), f"Missing/non-file backup item: {target}")
        require(target.stat().st_size == entry["bytes"], f"Size mismatch: {target}")
        require(sha256(target) == entry["sha256"], f"SHA-256 mismatch: {target}")
        if n % 500 == 0:
            print(f"  Files verified: {n}/{len(manifest['files'])}", flush=True)
    print(f"PASS — {len(manifest['files'])} backup files verified", flush=True)
    return manifest


def backup(repo: Path, destination: Path) -> Path:
    fo, json_util = fo_modules()
    repo = repo.expanduser().resolve()
    destination = destination.expanduser().resolve()
    require((repo / ROSTER_REL).is_file(), f"Repository roster missing: {repo / ROSTER_REL}")
    require(not destination.is_relative_to(repo), "Choose a backup destination outside the repository")
    if str(destination).startswith("/Volumes/"):
        require(destination.is_dir(), "External destination does not exist. Check that the drive is mounted.")
    else:
        destination.mkdir(parents=True, exist_ok=True)

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run = destination / f"G01_G07_identity_{run_id}"
    require(not run.exists(), "Backup directory already exists")

    plans, source_paths = [], set()
    print("\nG01-G07 — BACKUP PREFLIGHT (pause all identity saves)", flush=True)
    for game in GAMES:
        name = dataset_name(game)
        require(fo.dataset_exists(name), f"Dataset missing: {name}; no datasets will be silently skipped")
        ds = fo.load_dataset(name)
        ds.reload()
        require(ds.media_type == "image" and ds.persistent and len(ds) > 0, f"Unexpected dataset: {name}")
        records = snapshot(ds, json_util)
        mapping, statuses, verified_ids = [], {}, set()
        for s in ds.iter_samples():
            # Keep the original repo-relative spelling, even if the source is a symlink.
            p = Path(os.path.abspath(os.path.expanduser(s.filepath)))
            require(p.is_file(), f"Missing source image: {p}")
            require(p.is_relative_to(repo), f"Image outside repository needs explicit handling: {p}")
            relative = p.relative_to(repo).as_posix()
            mapping.append({"sample_id": str(s.id), "source_path": str(p), "repo_relative_path": relative})
            source_paths.add(p)
            container = getattr(s, "player_detections", None)
            for det in container.detections if container is not None else []:
                status = str(getattr(det, "identity_status", None) or "missing")
                statuses[status] = statuses.get(status, 0) + 1
                pid = getattr(det, "verified_player_id", None)
                if status == "verified" and pid is not None:
                    verified_ids.add(str(pid))
        require(len(mapping) == len(records), f"Dataset changed during preflight: {name}")
        require(len({m['source_path'] for m in mapping}) == len(mapping), f"Duplicate image paths in {name}")
        plans.append({"game_id": game, "dataset": name, "sample_count": len(records),
                      "review_status_counts": statuses, "distinct_verified_players": len(verified_ids),
                      "sample_records_sha256": snapshot_digest(records),
                      "samples": mapping, "_records": records})
        print(f"  {game}: {len(records)} images; {statuses.get('verified', 0)} verified observations", flush=True)

    total_bytes = sum(p.stat().st_size for p in source_paths)
    needed = total_bytes + 2 * 1024**3  # headroom for JSON, code, and manifests
    require(shutil.disk_usage(destination).free >= needed,
            f"Insufficient destination space: need at least {needed / 1e9:.2f} GB")
    print(f"Unique source images: {len(source_paths)} | image bytes: {total_bytes:,}", flush=True)

    run.mkdir(exist_ok=False)
    (run / "INCOMPLETE").write_text("Do not treat this folder as a completed backup.\n", encoding="utf-8")
    print(f"Backup directory: {run}", flush=True)
    file_records = []

    # Real independent file copies, including unverified frames and game extensions.
    for number, source in enumerate(sorted(source_paths), 1):
        target = run / "media" / source.relative_to(repo)
        target.parent.mkdir(parents=True, exist_ok=True)
        before = sha256(source)
        with source.open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst, length=4 * 1024 * 1024)
            dst.flush()
            os.fsync(dst.fileno())
        require(sha256(target) == before == sha256(source), f"Source/copy checksum mismatch: {source}")
        file_records.append({"path": target.relative_to(run).as_posix(),
                             "bytes": target.stat().st_size, "sha256": before})
        if number % 250 == 0 or number == len(source_paths):
            print(f"  Images copied and hash-checked: {number}/{len(source_paths)}", flush=True)

    # Native FiftyOne exports contain all fields, not just verified labels.
    # media/ holds the corresponding real images with the same relative paths.
    for plan in plans:
        ds = fo.load_dataset(plan["dataset"])
        ds.reload()
        require(snapshot_digest(snapshot(ds, json_util)) == plan["sample_records_sha256"],
                f"Annotations changed while backing up: {plan['dataset']}. Stop saves and run a fresh backup.")
        export_dir = run / "datasets" / plan["game_id"]
        require(not export_dir.exists(), f"Export destination occupied: {export_dir}")
        ds.export(export_dir=str(export_dir), dataset_type=fo.types.FiftyOneDataset,
                  export_media=False, rel_dir=str(repo))
        for required in ("metadata.json", "samples.json"):
            require((export_dir / required).is_file(), f"Native export missing: {required}")
            json.loads((export_dir / required).read_text(encoding="utf-8"))
        raw = run / f"{plan['game_id']}_original_sample_records.json"
        write_json(raw, {"dataset": plan["dataset"], "samples_by_id": plan.pop("_records")})
        plan["native_export"] = export_dir.relative_to(run).as_posix()
        plan["raw_snapshot"] = raw.relative_to(run).as_posix()
        print(f"  {plan['game_id']}: native annotation export + original-ID snapshot saved", flush=True)

    # Roster and Python plugin source are useful for reconstruction, not media substitutes.
    references = [repo / ROSTER_REL]
    plugin_root = repo / "plugins"
    if plugin_root.is_dir():
        references += [p for p in plugin_root.rglob("*") if p.is_file()
                       and p.suffix.lower() in {".py", ".yml", ".yaml"}
                       and "__pycache__" not in p.parts]
    for source in sorted(set(references)):
        target = run / "reference" / source.relative_to(repo)
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = sha256(source)
        with source.open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        require(sha256(target) == digest == sha256(source), f"Reference changed: {source}")

    helper = run / "nhl_identity_backup_qc.py"
    with Path(__file__).resolve().open("rb") as src, helper.open("xb") as dst:
        shutil.copyfileobj(src, dst)

    readme = """# Identity-library backup\n\nContains all image bytes referenced by the seven standardized G01-G07 image-review\ndatasets, complete native FiftyOne annotation exports, original sample/label-ID\nsnapshots, the SIHF roster, plugin source, and SHA-256 manifests.\n\nNot included: full videos/audio, unrelated historical G01 experiments, model weights,\nor images not referenced by those seven datasets. This is not a MongoDB server dump.\nA local backup is not protection against failure of that same drive. Copy this entire\nfolder to independent storage and run the verify command on that copy.\n\nDo not edit anything inside this backup. QC creates NEW datasets and uses the saved\nimage copies for display. Raw snapshots preserve original IDs even if an importer\nassigns new IDs. The QC command verifies identity labels after import.\n\nCommands (run in NHL-FiftyOne-3.12):\n```bash\npython nhl_identity_backup_qc.py verify --backup-dir .\npython nhl_identity_backup_qc.py qc --backup-dir . --game G01\n```\n\nManual recovery example: use a NEW name, never delete or overwrite a live dataset.\n```python\nfrom pathlib import Path\nimport fiftyone as fo\nb = Path.cwd()  # this backup folder\nrestored = fo.Dataset.from_dir(\n    dataset_dir=str(b / 'datasets/G01'),\n    dataset_type=fo.types.FiftyOneDataset,\n    rel_dir=str(b / 'media'),\n    name='g01_restore_TEST_unique_name',\n    persistent=True,\n)\n```\n\nNo automatic restore has been performed by the backup command.\n"""
    (run / "README.md").write_text(readme, encoding="utf-8")

    # Verify that every original sample record is unchanged at the end.
    for plan in plans:
        ds = fo.load_dataset(plan["dataset"])
        ds.reload()
        require(snapshot_digest(snapshot(ds, json_util)) == plan["sample_records_sha256"],
                f"Source annotations changed: {plan['dataset']}. Folder remains INCOMPLETE.")

    recorded = {r["path"] for r in file_records}
    for path in sorted(run.rglob("*")):
        if path.is_file() and path.name != "INCOMPLETE" and path.relative_to(run).as_posix() not in recorded:
            file_records.append(file_entry(run, path))
    manifest = {"schema_version": 1, "run_id": run_id, "fiftyone_version": fo.__version__,
                "created_utc": datetime.now(timezone.utc).isoformat(), "source_repository": str(repo),
                "image_files": len(source_paths), "image_bytes": total_bytes,
                "source_annotations_unchanged": True, "restore_test_performed": False,
                "off_device_copy_verified": False, "datasets": plans,
                "files": sorted(file_records, key=lambda r: r["path"])}
    write_json(run / "backup_manifest.json", manifest)
    checksum = sha256(run / "backup_manifest.json")
    with (run / "backup_manifest.json.sha256").open("x", encoding="utf-8") as f:
        f.write(f"{checksum}  backup_manifest.json\n")
    # Repeat read-back checks before declaring success; includes all images/JSON.
    for entry in manifest["files"]:
        path = safe_child(run, entry["path"])
        require(path.stat().st_size == entry["bytes"] and sha256(path) == entry["sha256"],
                f"Final backup verification failed: {path}")
    write_json(run / "BACKUP_VERIFIED.json", {"manifest_sha256": checksum, "status": "PASS"})
    (run / "INCOMPLETE").unlink()  # only our own status marker, never an input file

    print("\nG01-G07 — BACKUP VALIDATION\n" + "=" * 72)
    for p in plans:
        print(f"{p['game_id']}: {p['sample_count']} images | {p['review_status_counts'].get('verified', 0)} verified")
    print("Image files copied:", len(source_paths))
    print("File checksums: PASS")
    print("Original sample records: UNCHANGED")
    print("Full restore test: NOT YET RUN")
    print("Off-device copy: NOT VERIFIED")
    print("Backup:", run)
    print("Manifest SHA-256:", checksum)
    print("STATUS: PASS — IMAGE AND ANNOTATION BACKUP WRITTEN")
    print("\nQC command:\n" + f'python "{Path(__file__).resolve()}" qc --backup-dir "{run}" --game G01')
    return run


def labels_for_comparison(doc: dict) -> dict:
    return {k: doc.get(k) for k in ("player_detections", "other_detections")}


def start_qc(backup_dir: Path, game: str, port: int) -> None:
    """Import an independent QC dataset; NEVER write to a production dataset."""
    fo, json_util = fo_modules()
    b = backup_dir.expanduser().resolve()
    manifest = verify_backup(b)
    plan = next(p for p in manifest["datasets"] if p["game_id"] == game)
    source_name = plan["dataset"]
    require(fo.dataset_exists(source_name), "Source dataset unavailable; use documented recovery instead.")
    source = fo.load_dataset(source_name)
    source.reload()
    require(snapshot_digest(snapshot(source, json_util)) == plan["sample_records_sha256"],
            "Live annotations differ from the backup. Make a fresh backup before starting QC.")

    name = f"swiss_nl_{game.lower()}_identity_qc_{manifest['run_id']}"
    mapped = {str((b / "media" / r["repo_relative_path"]).resolve()): r for r in plan["samples"]}
    originals = json.loads((b / plan["raw_snapshot"]).read_text(encoding="utf-8"))["samples_by_id"]
    if fo.dataset_exists(name):
        qc = fo.load_dataset(name)
        require(qc.info.get("qc_source_snapshot") == plan["sample_records_sha256"]
                and qc.info.get("qc_setup_complete") is True,
                "Existing QC copy is incomplete or belongs to a different snapshot; do not overwrite it.")
        print("Reopening existing QC copy; previous QC decisions preserved.")
    else:
        qc = fo.Dataset.from_dir(dataset_dir=str(b / plan["native_export"]),
                                 dataset_type=fo.types.FiftyOneDataset,
                                 rel_dir=str(b / "media"), name=name, persistent=True)
        require(qc.name != source_name and len(qc) == plan["sample_count"], "Unexpected QC import")
        seen = set()
        # Check label IDs, boxes, identities and review fields against raw source records.
        for sample in qc.iter_samples():
            p = str(Path(sample.filepath).resolve())
            require(p in mapped and p not in seen and Path(p).is_file(), "QC image path mapping mismatch")
            seen.add(p)
            old = originals[mapped[p]["sample_id"]]
            current = json.loads(json_util.dumps(sample.to_mongo_dict(include_id=True),
                                                json_options=json_util.CANONICAL_JSON_OPTIONS))
            require(labels_for_comparison(current) == labels_for_comparison(old),
                    "Native restore did not preserve labels exactly. QC copy retained for inspection.")
            sample["qc_source_dataset"] = source_name
            sample["qc_source_sample_id"] = mapped[p]["sample_id"]
            sample["qc_status"] = "pending"
            sample.save()  # ONLY the newly imported independent QC dataset
        require(seen == set(mapped), "QC restore missed images")
        info = dict(qc.info)
        info.update({"qc_source_snapshot": plan["sample_records_sha256"],
                     "qc_backup": str(b), "qc_setup_complete": True,
                     "qc_scope": "flag-only; no production identity correction or training approval"})
        qc.info = info
        qc.save()

    # Verify that importing/annotating the QC COPY did not modify production records.
    source.reload()
    require(snapshot_digest(snapshot(source, json_util)) == plan["sample_records_sha256"],
            "Source dataset changed during QC setup; pause concurrent work.")
    from fiftyone import ViewField as F
    view = (qc.filter_labels("player_detections", F("identity_status") == "verified")
              .to_patches("player_detections")
              .sort_by("player_detections.verified_player_id"))
    expected = plan["review_status_counts"].get("verified", 0)
    require(len(view) == expected, "Verified crop count does not match backup")
    print("\nQC COPY:", name)
    print("Verified player/goalie crops:", len(view))
    print("Source dataset: UNCHANGED")
    print("Use LABEL tags on selected crops in this QC copy:")
    print("  qc_identity_ok, qc_identity_review, qc_keep_challenging,")
    print("  qc_exclude_bench, qc_exclude_severe_blur, qc_review_bbox")
    print("Do not delete crops. Do not use the original game identity-save operator here.")
    print("Corrections/approvals are NOT applied to production by this script.")
    session = fo.launch_app(view=view, address="127.0.0.1", port=port)
    session.wait()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    p = subs.add_parser("backup", help="Copy all referenced images and export all seven datasets")
    p.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    p.add_argument("--destination", type=Path, default=DEFAULT_DEST)
    p = subs.add_parser("verify", help="Verify an existing backup, including an external-drive copy")
    p.add_argument("--backup-dir", type=Path, required=True)
    p = subs.add_parser("qc", help="Create/reopen an independent per-game QC copy and patch view")
    p.add_argument("--backup-dir", type=Path, required=True)
    p.add_argument("--game", choices=GAMES, default="G01")
    p.add_argument("--port", type=int, default=5151)
    args = parser.parse_args()
    try:
        if args.command == "backup":
            backup(args.repo, args.destination)
        elif args.command == "verify":
            verify_backup(args.backup_dir)
        else:
            start_qc(args.backup_dir, args.game, args.port)
    except KeyboardInterrupt:
        print("\nInterrupted. Do not treat a folder marked INCOMPLETE as a backup.", file=sys.stderr)
        sys.exit(130)
    except Exception as exc:
        print(f"\nSTOP: {type(exc).__name__}: {exc}", file=sys.stderr)
        print("No automatic cleanup or production-data overwrite was attempted.", file=sys.stderr)
        raise


if __name__ == "__main__":
    main()
