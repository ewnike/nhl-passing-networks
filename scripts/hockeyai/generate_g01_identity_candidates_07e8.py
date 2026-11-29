#!/usr/bin/env python3
"""
Experiment 07E1 — Player Identity Candidate Generation

Generate temporally distributed player crops from existing
Stage 6D3 HockeyAI/BoT-SORT tracking observations.

Candidate crops are NOT verified physical-player identities.

Original frames, tracking outputs, and verified references
are never modified.

Run from the repository root.
"""

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path("local_artifacts/hockeyai_test/swiss_nl_2026_finals/G01")

TRACKING = (
    ROOT / "experiment_07/stage_07e7/camera_cut_aware_tracking/track_observations.csv"
)

FRAMES = Path(
    "local_artifacts/flohockey/"
    "swiss_nl_2026_finals/G01/"
    "frames/P1_experiment_07e7_360_390"
)

OUTPUT = ROOT / "experiment_07/stage_07e7/dataset_candidates"

CROPS = OUTPUT / "candidate_crops"

MANIFEST = OUTPUT / "candidate_manifest.csv"


def load_tracks():
    tracks = defaultdict(list)

    with TRACKING.open(newline="") as file:
        for row in csv.DictReader(file):
            uid = row["track_uid"]
            tracks[uid].append(row)

    return tracks


def sample_track(rows, count):
    """Select temporally distributed observations."""

    rows = sorted(rows, key=lambda row: int(row["frame_index"]))

    if len(rows) <= count:
        return rows

    indices = np.linspace(0, len(rows) - 1, num=count, dtype=int)

    return [rows[i] for i in sorted(set(indices))]


def prepare_candidates(tracks, per_track, min_observations):
    planned = []

    for uid, rows in sorted(tracks.items()):
        if len(rows) < min_observations:
            continue

        selected = sample_track(rows, per_track)

        for row in selected:
            frame = int(row["frame_index"])

            filename = f"G01_{uid.replace(':', '-')}_frame_{frame:04d}.png"

            planned.append(
                {
                    "game_id": "G01",
                    "frame_index": frame,
                    "track_uid": uid,
                    "source_image": str(FRAMES / f"frame_{frame:04d}.jpg"),
                    "filename": filename,
                    "x1": float(row["x1"]),
                    "y1": float(row["y1"]),
                    "x2": float(row["x2"]),
                    "y2": float(row["y2"]),
                    "identity_status": "unverified",
                    "player_id": "",
                }
            )

    return planned


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--per-track", type=int, default=10)

    parser.add_argument("--min-observations", type=int, default=50)

    parser.add_argument("--dry-run", action="store_true")

    args = parser.parse_args()

    if args.per_track < 1:
        raise ValueError("--per-track must be positive.")

    if args.min_observations < 1:
        raise ValueError("--min-observations must be positive.")

    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {OUTPUT}")

    tracks = load_tracks()

    planned = prepare_candidates(tracks, args.per_track, args.min_observations)

    names = set()

    for item in planned:
        if item["filename"] in names:
            raise ValueError(f"Duplicate filename: {item['filename']}")

        names.add(item["filename"])

        source = Path(item["source_image"])

        if not source.is_file():
            raise FileNotFoundError(source)

        with Image.open(source) as image:
            width, height = image.size

        x1 = max(0, math.floor(item["x1"]))
        y1 = max(0, math.floor(item["y1"]))
        x2 = min(width, math.ceil(item["x2"]))
        y2 = min(height, math.ceil(item["y2"]))

        if x2 <= x1 or y2 <= y1:
            raise ValueError(f"Invalid crop: {item['filename']}")

        item["crop_box"] = [x1, y1, x2, y2]

    print("\nEXPERIMENT 07E1 — CANDIDATE GENERATION")
    print("-" * 65)
    print("Available tracks:", len(tracks))
    print("Candidate crops planned:", len(planned))
    print("Per-track maximum:", args.per_track)
    print("Minimum track observations:", args.min_observations)

    if args.dry_run:
        print("\nDRY RUN COMPLETE — No files modified.")
        return

    CROPS.mkdir(parents=True)

    for item in planned:
        with Image.open(item["source_image"]) as image:
            crop = image.convert("RGB").crop(tuple(item["crop_box"]))

        crop.save(CROPS / item["filename"])

    fields = [
        "game_id",
        "frame_index",
        "track_uid",
        "source_image",
        "filename",
        "x1",
        "y1",
        "x2",
        "y2",
        "identity_status",
        "player_id",
        "crop_box",
    ]

    with MANIFEST.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)

        writer.writeheader()

        for item in planned:
            row = dict(item)
            row["crop_box"] = json.dumps(row["crop_box"])
            writer.writerow(row)

    print("\nGenerated:", len(planned), "candidate crops")
    print("Manifest:", MANIFEST)
    print("Original experimental data unchanged.")


if __name__ == "__main__":
    main()
