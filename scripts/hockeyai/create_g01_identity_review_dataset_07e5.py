#!/usr/bin/env python3
"""
Experiment 07E5 — FiftyOne Identity Candidate Review

Import unverified player crops into FiftyOne for human review.

Source crops and manifests remain unchanged.
No physical player identities are assigned automatically.

Run from the nhl-passing-networks repository root.
"""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import fiftyone as fo

ROOT = Path("local_artifacts/hockeyai_test/swiss_nl_2026_finals/G01/experiment_07")

CANDIDATES = ROOT / "stage_07e4/dataset_candidates"

MANIFEST = CANDIDATES / "candidate_manifest.csv"

CROPS = CANDIDATES / "candidate_crops"

DATASET_NAME = "swiss_nl_g01_experiment_07e5_identity_review"


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate inputs without creating a FiftyOne dataset",
    )

    parser.add_argument(
        "--launch",
        action="store_true",
        help="Launch the FiftyOne App after importing",
    )

    args = parser.parse_args()

    with MANIFEST.open(newline="") as file:
        rows = list(csv.DictReader(file))

    if not rows:
        raise ValueError("Candidate manifest is empty.")

    samples = []
    seen = set()

    for row in rows:
        filename = row["filename"]
        image_path = CROPS / filename

        if not image_path.is_file():
            raise FileNotFoundError(image_path)

        key = (
            row["game_id"],
            int(row["frame_index"]),
            row["track_uid"],
        )

        if key in seen:
            raise ValueError(f"Duplicate candidate: {key}")

        seen.add(key)

        if row["identity_status"] != "unverified":
            raise ValueError(f"Unexpected identity status: {key}")

        if row["player_id"]:
            raise ValueError(f"Candidate already has a player ID: {key}")

        sample = fo.Sample(
            filepath=str(image_path.resolve()),
            game_id=row["game_id"],
            frame_index=int(row["frame_index"]),
            track_uid=row["track_uid"],
            video_time_seconds=330.0 + int(row["frame_index"]) / 25.0,
            camera_segment=row["track_uid"].split(":")[0],
            source_image=str(Path(row["source_image"]).resolve()),
            bbox_original=json.loads(row["crop_box"]),
            identity_status="unverified",
            player_id=None,
            player_name=None,
            jersey_number=None,
            review_notes=None,
        )

        samples.append(sample)

    print("\nEXPERIMENT 07E2 — FIFTYONE DATASET IMPORT")
    print("-" * 65)

    print("Candidate samples:", len(samples))
    print("Unique tracks:", len({sample.track_uid for sample in samples}))

    print(
        "Camera segments:", dict(Counter(sample.camera_segment for sample in samples))
    )

    if args.dry_run:
        print("\nDRY RUN COMPLETE — No dataset created.")
        return

    if DATASET_NAME in fo.list_datasets():
        raise FileExistsError(f"FiftyOne dataset already exists: {DATASET_NAME}")

    dataset = fo.Dataset(DATASET_NAME)
    dataset.persistent = True

    dataset.add_samples(samples)

    dataset.create_index("track_uid")
    dataset.create_index("frame_index")
    dataset.create_index("identity_status")

    print("\nDataset created:", dataset.name)
    print("Samples imported:", len(dataset))
    print("Persistent:", dataset.persistent)

    if args.launch:
        session = fo.launch_app(dataset)
        print("\nFiftyOne App launched.")
        session.wait()


if __name__ == "__main__":
    main()
