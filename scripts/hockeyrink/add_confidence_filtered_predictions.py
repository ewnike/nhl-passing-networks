#!/usr/bin/env python3
"""
Add confidence-filtered HockeyRink predictions to an existing
FiftyOne dataset.

Preserves:
- Original HockeyRink source annotations
- All 56 pretrained predictions
- Existing review notes
- Original CSV files
- Physical rink landmark dictionary
"""

import csv
from pathlib import Path

import fiftyone as fo

DATASET_NAME = "nhl_hockeyrink_pretrained_inference_v1"

STEM = "00be33b8-21ba-42f8-af6a-b47016027da6"

EXPERIMENT_DIR = (
    Path("local_artifacts/hockeyrink_test/reference_set_2")
    / STEM
    / "pretrained_inference_v1"
)

COMPARISON_PATH = EXPERIMENT_DIR / "annotation_comparison.csv"

CONFIDENCE_THRESHOLD = 0.50


def main():

    # Load the existing dataset
    if DATASET_NAME not in fo.list_datasets():
        raise RuntimeError(f"Dataset does not exist: {DATASET_NAME}")

    dataset = fo.load_dataset(DATASET_NAME)

    if len(dataset) != 1:
        raise RuntimeError(f"Expected one sample, found {len(dataset)}")

    sample = dataset.first()

    # Prevent overwriting an existing filtered layer
    if "predictions_high_confidence" in sample.field_names:
        raise RuntimeError("Filtered predictions already exist. No changes made.")

    if not COMPARISON_PATH.is_file():
        raise FileNotFoundError(COMPARISON_PATH)

    with COMPARISON_PATH.open(newline="") as file:
        rows = list(csv.DictReader(file))

    if len(rows) != 56:
        raise ValueError(f"Expected 56 prediction records, found {len(rows)}")

    # Confirm that the original layers are present
    for field in ("source_annotations", "pretrained_predictions"):
        if field not in sample.field_names:
            raise RuntimeError(f"Required field missing: {field}")

    # Use the actual image dimensions
    import cv2

    image = cv2.imread(sample.filepath)

    if image is None:
        raise FileNotFoundError(sample.filepath)

    height, width = image.shape[:2]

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

    # Add only the new filtered layer
    sample["predictions_high_confidence"] = fo.Keypoints(
        keypoints=high_confidence_keypoints
    )

    sample["prediction_display_threshold"] = CONFIDENCE_THRESHOLD

    sample.save()

    print("\nConfidence-filtered layer added.")
    print("Dataset:", dataset.name)
    print("Threshold:", CONFIDENCE_THRESHOLD)
    print("High-confidence landmarks:", len(high_confidence_keypoints))
    print("Original source annotations preserved.")
    print("All raw pretrained predictions preserved.")

    session = fo.launch_app(dataset)
    session.wait()


if __name__ == "__main__":
    main()
