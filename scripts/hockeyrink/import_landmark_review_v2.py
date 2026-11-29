#!/usr/bin/env python3
"""Import version 2 human landmark reviews into FiftyOne."""

import json
from pathlib import Path

import fiftyone as fo


DATASET_NAME = "nhl_hockeyrink_pretrained_inference_v1"

STEM = "00be33b8-21ba-42f8-af6a-b47016027da6"

REVIEW_PATH = (
    Path("local_artifacts/hockeyrink_test/reference_set_2")
    / STEM
    / "pretrained_inference_v1"
    / "landmark_review_v2.json"
)


def main():
    # Validate the portable review record
    if not REVIEW_PATH.is_file():
        raise FileNotFoundError(REVIEW_PATH)

    data = json.loads(REVIEW_PATH.read_text())

    if data["frame_id"] != STEM:
        raise ValueError("Review frame ID mismatch")

    if data["review_version"] != 2:
        raise ValueError("Expected review version 2")

    reviews = data["landmark_reviews"]
    ids = [int(review["landmark_id"]) for review in reviews]

    if len(reviews) != 3 or set(ids) != {0, 4, 5}:
        raise ValueError("Unexpected landmark review records")

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate landmark IDs")

    # Load existing dataset; never recreate it
    if DATASET_NAME not in fo.list_datasets():
        raise RuntimeError(f"Dataset not found: {DATASET_NAME}")

    dataset = fo.load_dataset(DATASET_NAME)

    if len(dataset) != 1:
        raise RuntimeError("Expected exactly one sample")

    sample = dataset.first()

    if sample["frame_id"] != STEM:
        raise ValueError("FiftyOne sample frame ID mismatch")

    # Protect the original review history
    if "landmark_review_v2" in sample.field_names:
        raise RuntimeError("landmark_review_v2 already exists. No changes made.")

    # Store structured review records as FiftyOne dynamic documents
    structured_reviews = [fo.DynamicEmbeddedDocument(**review) for review in reviews]

    sample["landmark_review_v2"] = structured_reviews
    sample.save()

    print("\nLandmark Review V2 imported successfully.")
    print("Dataset:", dataset.name)
    print("Frame:", STEM)
    print("Review records:", len(structured_reviews))
    print("Landmark IDs:", sorted(ids))
    print("Original review_notes preserved.")
    print("Source annotations and predictions unchanged.")


if __name__ == "__main__":
    main()
