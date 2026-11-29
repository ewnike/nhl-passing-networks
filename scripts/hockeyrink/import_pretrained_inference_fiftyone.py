#!/usr/bin/env python3
"""
Import HockeyRink pretrained inference results into FiftyOne.

Creates a new persistent dataset without modifying:
- Original HockeyRink annotations
- Pretrained model predictions
- Existing FiftyOne audit datasets
- Physical rink landmark dictionary
"""

import csv
import json
from pathlib import Path

import fiftyone as fo

DATASET_NAME = "nhl_hockeyrink_pretrained_inference_v1"

STEM = "00be33b8-21ba-42f8-af6a-b47016027da6"

FRAME_DIR = Path("local_artifacts/hockeyrink_test/reference_set_2") / STEM

IMAGE_PATH = FRAME_DIR / f"{STEM}.jpg"

EXPERIMENT_DIR = FRAME_DIR / "pretrained_inference_v1"

COMPARISON_PATH = EXPERIMENT_DIR / "annotation_comparison.csv"

METADATA_PATH = EXPERIMENT_DIR / "inference_metadata.json"

CONFIDENCE_THRESHOLD = 0.50


def main():

    # Protect existing datasets
    if DATASET_NAME in fo.list_datasets():
        raise RuntimeError(f"Dataset already exists: {DATASET_NAME}")

    # Validate inputs
    for path in (
        IMAGE_PATH,
        COMPARISON_PATH,
        METADATA_PATH,
    ):
        if not path.is_file():
            raise FileNotFoundError(path)

    with COMPARISON_PATH.open(newline="") as file:
        rows = list(csv.DictReader(file))

    metadata = json.loads(METADATA_PATH.read_text())

    if len(rows) != 56:
        raise ValueError(f"Expected 56 landmarks, found {len(rows)}")

    # Image dimensions
    width = 1920
    height = 1080

    source_keypoints = []
    predicted_keypoints = []
    high_confidence_keypoints = []

    for row in rows:
        confidence = float(row["keypoint_confidence"])

        if confidence < CONFIDENCE_THRESHOLD:
            continue

        kp_id = int(row["landmark_id"])

        px = float(row["predicted_x_px"]) / width
        py = float(row["predicted_y_px"]) / height

        high_confidence_keypoints.append(
            fo.Keypoint(
                label=f"KP-{kp_id:02d}",
                points=[(px, py)],
                confidence=[confidence],
                landmark_id=kp_id,
            )
        )

    # Create persistent dataset
    dataset = fo.Dataset(DATASET_NAME)
    dataset.persistent = True

    sample = fo.Sample(filepath=str(IMAGE_PATH.resolve()))

    sample["frame_id"] = STEM

    sample["source_annotations"] = fo.Keypoints(keypoints=source_keypoints)

    sample["pretrained_predictions"] = fo.Keypoints(keypoints=predicted_keypoints)

    sample["inference_metadata"] = json.dumps(metadata)

    sample["predictions_high_confidence"] = fo.Keypoints(
        keypoints=high_confidence_keypoints
    )
    # Provisional human-review observations
    sample["review_notes"] = [
        "KP-00: Model prediction displaced toward goal structure; "
        "source annotation appears more consistent with rink marking.",
        "KP-04: Model prediction displaced toward southern boards; "
        "source annotation appears near outside of goalie pad.",
    ]

    sample["review_status"] = "human_flagged_provisional"

    dataset.add_sample(sample)

    print("\nFiftyOne dataset created:")
    print("Name:", dataset.name)
    print("Samples:", len(dataset))
    print("Source landmarks:", len(source_keypoints))
    print("Predicted landmarks:", len(predicted_keypoints))
    print("Persistent:", dataset.persistent)

    session = fo.launch_app(dataset)
    session.wait()


if __name__ == "__main__":
    main()
