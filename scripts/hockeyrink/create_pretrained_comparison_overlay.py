import argparse
import csv
import json
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np

stem = "00be33b8-21ba-42f8-af6a-b47016027da6"

frame_dir = Path("local_artifacts/hockeyrink_test/reference_set_2") / stem

image_path = frame_dir / f"{stem}.jpg"

output_dir = frame_dir / "pretrained_inference_v1"

comparison_path = output_dir / "annotation_comparison.csv"


def main():
    image = cv2.imread(str(image_path))

    if image is None:
        raise FileNotFoundError(image_path)

    with comparison_path.open(newline="") as file:
        rows = list(csv.DictReader(file))

    overlay = image.copy()

    for row in rows:
        # Only compare landmarks present in source annotations
        if int(row["source_visibility"]) == 0:
            continue

        landmark_id = int(row["landmark_id"])

        actual = (
            round(float(row["annotated_x_px"])),
            round(float(row["annotated_y_px"])),
        )

        predicted = (
            round(float(row["predicted_x_px"])),
            round(float(row["predicted_y_px"])),
        )

        error = float(row["localization_error_px"])

        # Yellow connector: localization difference
        cv2.line(
            overlay,
            actual,
            predicted,
            (0, 255, 255),
            2,
        )

        # Green circle: original HockeyRink annotation
        cv2.circle(
            overlay,
            actual,
            7,
            (0, 255, 0),
            2,
        )

        # Blue cross: pretrained HockeyRink prediction
        cv2.drawMarker(
            overlay,
            predicted,
            (255, 0, 0),
            markerType=cv2.MARKER_CROSS,
            markerSize=16,
            thickness=2,
        )

        # Landmark ID and localization difference
        cv2.putText(
            overlay,
            f"KP-{landmark_id:02d}: {error:.1f}px",
            (actual[0] + 8, actual[1] - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (255, 255, 255),
            1,
        )

    output_path = output_dir / "model_vs_annotation_overlay.jpg"

    # Exclusive creation: refuse to overwrite an existing image
    if output_path.exists():
        raise FileExistsError(output_path)

    if not cv2.imwrite(str(output_path), overlay):
        raise RuntimeError(f"Failed to save overlay: {output_path}")

    print("Overlay saved:", output_path)
    print("Original annotations unchanged.")
    print("Pretrained predictions unchanged.")
    print("Physical dictionary unchanged.")


if __name__ == "__main__":
    main()
