#!/usr/bin/env python3
"""Recover G06 missing TS segments using registered alternate renditions."""

import argparse
import concurrent.futures
import hashlib
import json
import os
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path("local_artifacts/flohockey/swiss_nl_2026_finals/G06")
PLAN = ROOT / "metadata/G06_resolution_recovery_plan_v1.json"
PLAYLIST = ROOT / "metadata/playlists/G06_1080p.m3u8"

PLAN_SHA = "181a26407d7aeefc9f2e95986377638e63194db4424a765d963c87e586c33eb3"
PLAYLIST_SHA = "8ebf090890618b351fc0b609cf73ca9e7f9ed9a4b4e647337ac04ab5871224dc"

SOURCE_ROOT = ROOT / "source_segments"
RECEIPT_ROOT = ROOT / "metadata/recovery_v1/receipts"
FAILURE_ROOT = ROOT / "metadata/recovery_v1/failures"

ALLOWED = {"720p", "540p", "480p", "360p", "270p"}


def sha_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_plan():
    for path, expected in ((PLAN, PLAN_SHA), (PLAYLIST, PLAYLIST_SHA)):
        if not path.is_file() or sha_file(path) != expected:
            raise RuntimeError(f"Registered input missing or changed: {path}")

    plan = json.loads(PLAN.read_text())

    if (
        plan.get("game_id") != "G06"
        or plan.get("version") != 1
        or plan.get("recovery_segments") != 81
        or plan.get("expected_total_segments") != 2025
    ):
        raise RuntimeError("Recovery plan metadata mismatch")

    records = plan["records"]
    sequences = [r["sequence"] for r in records]

    if len(sequences) != 81 or len(set(sequences)) != 81:
        raise RuntimeError("Duplicate or missing recovery sequences")

    entries = []

    for record in records:
        seq = record["sequence"]
        selected = record["selected"]

        if not selected or selected["rendition"] not in ALLOWED:
            raise RuntimeError(f"Invalid recovery selection: {seq}")

        rendition = selected["rendition"]
        url = selected["source_url"]
        filename = urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1]

        if not filename.endswith(f"_{seq}.ts"):
            raise RuntimeError(f"Unexpected source filename: {filename}")

        entries.append((seq, rendition, filename, url, selected["playlist_sha256"]))

    return sorted(entries)


def paths(entry):
    seq, rendition, filename, _, _ = entry
    dest = SOURCE_ROOT / rendition / filename
    receipt = RECEIPT_ROOT / rendition / f"{seq}.json"
    failure = FAILURE_ROOT / rendition / f"{seq}.json"
    return dest, receipt, failure


def verify_existing(entry):
    seq, rendition, filename, url, playlist_sha = entry
    dest, receipt, _ = paths(entry)

    if not dest.exists() and not receipt.exists():
        return False

    if not dest.is_file() or not receipt.is_file():
        raise RuntimeError(f"Partial recovery artifact: {seq}")

    data = json.loads(receipt.read_text())

    if (
        data.get("game_id") != "G06"
        or data.get("sequence") != seq
        or data.get("rendition") != rendition
        or data.get("filename") != filename
        or data.get("source_url") != url
        or data.get("playlist_sha256") != playlist_sha
        or data.get("bytes") != dest.stat().st_size
        or data.get("sha256") != sha_file(dest)
    ):
        raise RuntimeError(f"Recovery integrity mismatch: {seq}")

    return True


def publish_exclusive(temp, destination):
    os.link(temp, destination)


def recover_one(entry, retries):
    seq, rendition, filename, url, playlist_sha = entry
    dest, receipt, failure = paths(entry)

    if verify_existing(entry):
        return seq, rendition, "SKIP verified", ""

    for attempt in range(1, retries + 1):
        tmp = None

        try:
            request = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0"},
            )

            with urllib.request.urlopen(request, timeout=90) as response:
                if response.status != 200:
                    raise RuntimeError(f"Unexpected HTTP {response.status}")

                fd, name = tempfile.mkstemp(
                    prefix=f".{seq}.",
                    suffix=".part",
                    dir=dest.parent,
                )

                tmp = Path(name)
                digest = hashlib.sha256()
                count = 0

                with os.fdopen(fd, "wb") as f:
                    while True:
                        block = response.read(1024 * 1024)

                        if not block:
                            break

                        f.write(block)
                        digest.update(block)
                        count += len(block)

                    f.flush()
                    os.fsync(f.fileno())

            if count == 0 or count % 188 != 0:
                raise RuntimeError(f"Invalid MPEG-TS byte count: {count}")

            with tmp.open("rb") as f:
                if f.read(1) != b"\x47":
                    raise RuntimeError("MPEG-TS sync byte missing")

            publish_exclusive(tmp, dest)

            metadata = {
                "game_id": "G06",
                "sequence": seq,
                "rendition": rendition,
                "filename": filename,
                "source_url": url,
                "bytes": count,
                "sha256": digest.hexdigest(),
                "playlist_sha256": playlist_sha,
                "recovery_plan_sha256": PLAN_SHA,
            }

            fd, name = tempfile.mkstemp(
                prefix=f".{seq}.",
                suffix=".json.part",
                dir=receipt.parent,
            )

            receipt_tmp = Path(name)

            try:
                with os.fdopen(fd, "w") as f:
                    json.dump(metadata, f, indent=2, sort_keys=True)
                    f.write("\n")
                    f.flush()
                    os.fsync(f.fileno())

                publish_exclusive(receipt_tmp, receipt)

            finally:
                receipt_tmp.unlink(missing_ok=True)

            failure.unlink(missing_ok=True)

            return seq, rendition, "PASS", f"{count:,} bytes"

        except urllib.error.HTTPError as exc:
            error = f"HTTP {exc.code}"

            if exc.code in (401, 403, 404):
                break

        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"

            if dest.exists() or receipt.exists():
                break

        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)

        if attempt < retries:
            time.sleep(min(attempt * 2, 8))

    if not failure.exists():
        with failure.open("x") as f:
            json.dump(
                {
                    "sequence": seq,
                    "rendition": rendition,
                    "source_url": url,
                    "error": error,
                },
                f,
                indent=2,
            )
            f.write("\n")

    return seq, rendition, "FAIL", error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--workers", type=int, default=3, choices=range(1, 7))
    parser.add_argument("--retries", type=int, default=3, choices=range(1, 7))
    args = parser.parse_args()

    entries = load_plan()

    print(
        f"G06 recovery plan PASS; segments={len(entries)}; "
        f"workers={args.workers}",
        flush=True,
    )

    if args.dry_run:
        print("DRY RUN: no files created or downloaded")
        return

    for entry in entries:
        dest, receipt, failure = paths(entry)
        for directory in (dest.parent, receipt.parent, failure.parent):
            directory.mkdir(parents=True, exist_ok=True)

    # Validate all existing recovery artifacts before any network requests.
    for entry in entries:
        verify_existing(entry)

    counts = {"PASS": 0, "SKIP verified": 0, "FAIL": 0}

    with concurrent.futures.ThreadPoolExecutor(
        max_workers=args.workers
    ) as pool:

        futures = [
            pool.submit(recover_one, entry, args.retries)
            for entry in entries
        ]

        for index, future in enumerate(
            concurrent.futures.as_completed(futures), 1
        ):
            seq, rendition, status, detail = future.result()

            counts[status] += 1

            print(
                f"[{index}/{len(entries)}] "
                f"{seq} {rendition}: {status} {detail}",
                flush=True,
            )

    print("RESULT:", counts, flush=True)

    if counts["FAIL"]:
        raise SystemExit(
            "Incomplete recovery: inspect failure receipts"
        )


if __name__ == "__main__":
    main()
