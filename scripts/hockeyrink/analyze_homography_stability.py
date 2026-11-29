#!/usr/bin/env python3
"""
Experiment 2: Homography leave-one-out stability analysis.

Uses the residual CSV produced by Experiment 1.

For each landmark:
    1. Exclude that landmark.
    2. Fit a homography using the remaining landmarks.
    3. Project the excluded landmark.
    4. Measure its held-out reprojection error.

Outputs:
    - loocv_results.csv
    - loocv_summary.json
"""

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--input",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--output",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--threshold",
        type=float,
        default=5.0,
    )

    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    with args.input.open(newline="") as file:
        rows = list(csv.DictReader(file))

    if len(rows) < 5:
        raise ValueError(
            "At least five landmarks are required for LOOCV."
        )

    ids = [int(row["landmark_id"]) for row in rows]

    physical = np.array(
        [
            [float(row["physical_x"]), float(row["physical_y"])]
            for row in rows
        ],
        dtype=np.float32,
    )

    pixels = np.array(
        [
            [float(row["annotated_x"]), float(row["annotated_y"])]
            for row in rows
        ],
        dtype=np.float32,
    )

    results = []

    for excluded_index, landmark_id in enumerate(ids):

        training_mask = np.ones(len(ids), dtype=bool)
        training_mask[excluded_index] = False

        training_physical = physical[training_mask]
        training_pixels = pixels[training_mask]

        H, inlier_mask = cv2.findHomography(
            training_physical,
            training_pixels,
            method=cv2.RANSAC,
            ransacReprojThreshold=args.threshold,
        )

        if H is None or inlier_mask is None:
            results.append({
                "landmark_id": landmark_id,
                "status": "FAILED",
                "held_out_error_px": None,
                "training_inliers": 0,
            })
            continue

        held_out_physical = physical[
            excluded_index
        ].reshape(1, 1, 2)

        projected = cv2.perspectiveTransform(
            held_out_physical,
            H,
        ).reshape(2)

        actual = pixels[excluded_index]

        error = float(
            np.linalg.norm(projected - actual)
        )

        results.append({
            "landmark_id": landmark_id,
            "status": "SUCCESS",
            "held_out_error_px": error,
            "training_inliers": int(inlier_mask.sum()),
        })

    output_csv = args.output / "loocv_results.csv"

    with output_csv.open("w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "landmark_id",
                "status",
                "held_out_error_px",
                "training_inliers",
            ],
        )
        writer.writeheader()
        writer.writerows(results)

    valid_errors = [
        row["held_out_error_px"]
        for row in results
        if row["status"] == "SUCCESS"
    ]

    summary = {
        "total_landmarks": len(ids),
        "successful_iterations": len(valid_errors),
        "failed_iterations": len(ids) - len(valid_errors),
        "mean_held_out_error_px": (
            float(np.mean(valid_errors))
            if valid_errors else None
        ),
        "median_held_out_error_px": (
            float(np.median(valid_errors))
            if valid_errors else None
        ),
        "max_held_out_error_px": (
            float(np.max(valid_errors))
            if valid_errors else None
        ),
        "ransac_threshold_px": args.threshold,
    }

    (args.output / "loocv_summary.json").write_text(
        json.dumps(summary, indent=2)
    )

    print("\nExperiment 2 — Homography Stability")
    print(json.dumps(summary, indent=2))

    print("\nHeld-out errors:")

    for row in results:
        if row["status"] == "SUCCESS":
            print(
                f"Landmark {row['landmark_id']:02d}: "
                f"{row['held_out_error_px']:.2f} px "
                f"({row['training_inliers']} training inliers)"
            )
        else:
            print(f"Landmark {row['landmark_id']:02d}: FAILED")

    print("\nResults saved to:", args.output)


if __name__ == "__main__":
    main()
