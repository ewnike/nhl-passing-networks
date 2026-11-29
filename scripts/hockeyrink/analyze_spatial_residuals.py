#!/usr/bin/env python3
"""
Analyze spatial reprojection errors in HockeyRink annotations.

Inputs:
    - Original HockeyRink training image
    - YOLO pose annotation file
    - Markdown landmark dictionary

Outputs:
    - landmark_residuals.csv
    - homography_matrix.npy
    - homography_matrix.json
    - reprojection_overlay.jpg
    - residuals_vs_distance.png
    - run_summary.json

The script estimates a homography using RANSAC and measures
how well physical rink landmarks correspond to annotated
image positions.
"""

import argparse
import csv
import json
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np


def load_landmark_dictionary(path):
    """Read numeric landmark coordinates from a Markdown table."""

    landmarks = {}

    for line in path.read_text().splitlines():
        if not line.startswith("|"):
            continue

        columns = [part.strip() for part in line.strip("|").split("|")]

        if len(columns) < 4:
            continue

        try:
            landmark_id = int(columns[0])
            x = float(columns[2])
            y = float(columns[3])
        except ValueError:
            continue

        if landmark_id in landmarks:
            raise ValueError(f"Duplicate landmark ID: {landmark_id}")

        landmarks[landmark_id] = {
            "name": columns[1],
            "x": x,
            "y": y,
        }

    if len(landmarks) != 56:
        raise ValueError(
            f"Expected 56 landmarks, found {len(landmarks)}"
        )

    return landmarks


def load_yolo_annotations(path, width, height):
    """Read visible keypoints from YOLO pose annotations."""

    lines = [line for line in path.read_text().splitlines() if line.strip()]

    if len(lines) != 1:
        raise ValueError(
            f"Expected one rink annotation, found {len(lines)}"
        )

    values = lines[0].split()

    if len(values) != 173:
        raise ValueError(
            f"Expected 173 annotation fields, found {len(values)}"
        )

    keypoints = values[5:]

    annotations = {}

    for landmark_id in range(56):
        offset = landmark_id * 3

        x = float(keypoints[offset])
        y = float(keypoints[offset + 1])
        visibility = int(float(keypoints[offset + 2]))

        if visibility == 0:
            continue

        annotations[landmark_id] = {
            "x": x * width,
            "y": y * height,
            "visibility": visibility,
        }

    return annotations


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--annotation", type=Path, required=True)
    parser.add_argument(
        "--dictionary",
        type=Path,
        default=Path("docs/hockeyrink/hockeyrink_keypoints.md"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("local_artifacts/hockeyrink_test/spatial_residuals"),
    )
    parser.add_argument("--threshold", type=float, default=5.0)

    args = parser.parse_args()

    args.output.mkdir(parents=True, exist_ok=True)

    image = cv2.imread(str(args.image))

    if image is None:
        raise FileNotFoundError(args.image)

    height, width = image.shape[:2]

    landmarks = load_landmark_dictionary(args.dictionary)
    annotations = load_yolo_annotations(
        args.annotation, width, height
    )

    ids = sorted(set(landmarks) & set(annotations))

    if len(ids) < 4:
        raise ValueError(
            f"Need at least four correspondences; found {len(ids)}"
        )

    physical = np.array(
        [[landmarks[i]["x"], landmarks[i]["y"]] for i in ids],
        dtype=np.float32,
    )

    pixels = np.array(
        [[annotations[i]["x"], annotations[i]["y"]] for i in ids],
        dtype=np.float32,
    )

    H, mask = cv2.findHomography(
        physical,
        pixels,
        method=cv2.RANSAC,
        ransacReprojThreshold=args.threshold,
    )

    if H is None:
        raise RuntimeError("Homography estimation failed")

    projected = cv2.perspectiveTransform(
        physical.reshape(-1, 1, 2), H
    ).reshape(-1, 2)

    errors = np.linalg.norm(projected - pixels, axis=1)

    center = np.array([width / 2, height / 2])
    distances = np.linalg.norm(pixels - center, axis=1)

    accepted = mask.ravel().astype(bool)

    rows = []

    for index, landmark_id in enumerate(ids):
        rows.append({
            "landmark_id": landmark_id,
            "landmark_name": landmarks[landmark_id]["name"],
            "physical_x": float(physical[index, 0]),
            "physical_y": float(physical[index, 1]),
            "annotated_x": float(pixels[index, 0]),
            "annotated_y": float(pixels[index, 1]),
            "projected_x": float(projected[index, 0]),
            "projected_y": float(projected[index, 1]),
            "reprojection_error_px": float(errors[index]),
            "distance_from_center_px": float(distances[index]),
            "ransac_inlier": bool(accepted[index]),
        })

    # Save CSV
    csv_path = args.output / "landmark_residuals.csv"

    with csv_path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    # Save homography
    np.save(args.output / "homography_matrix.npy", H)

    (args.output / "homography_matrix.json").write_text(
        json.dumps({"H": H.tolist()}, indent=2)
    )

    # Generate overlay
    overlay = image.copy()

    for index, landmark_id in enumerate(ids):
        actual = tuple(np.round(pixels[index]).astype(int))
        predicted = tuple(np.round(projected[index]).astype(int))

        cv2.circle(overlay, actual, 7, (0, 255, 0), 2)

        cv2.drawMarker(
            overlay,
            predicted,
            (0, 0, 255),
            markerType=cv2.MARKER_CROSS,
            markerSize=16,
            thickness=2,
        )

        cv2.line(
            overlay,
            actual,
            predicted,
            (0, 255, 255),
            2,
        )

        cv2.putText(
            overlay,
            f"{landmark_id}: {errors[index]:.1f}px",
            (actual[0] + 8, actual[1] - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (255, 255, 255),
            1,
        )

    cv2.imwrite(
        str(args.output / "reprojection_overlay.jpg"),
        overlay,
    )

    # Plot spatial residuals
    plt.figure(figsize=(9, 6))

    plt.scatter(
        distances[accepted],
        errors[accepted],
        label="RANSAC inliers",
    )

    plt.scatter(
        distances[~accepted],
        errors[~accepted],
        label="RANSAC outliers",
    )

    plt.xlabel("Distance from image center (pixels)")
    plt.ylabel("Reprojection error (pixels)")
    plt.title("HockeyRink Spatial Reprojection Errors")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        args.output / "residuals_vs_distance.png",
        dpi=150,
    )

    plt.close()

    summary = {
        "image": str(args.image),
        "annotation": str(args.annotation),
        "dictionary": str(args.dictionary),
        "ransac_threshold_px": args.threshold,
        "total_correspondences": len(ids),
        "inliers": int(accepted.sum()),
        "outliers": int((~accepted).sum()),
        "mean_error_all_px": float(errors.mean()),
        "mean_error_inliers_px": float(errors[accepted].mean()),
        "median_error_all_px": float(np.median(errors)),
    }

    (args.output / "run_summary.json").write_text(
        json.dumps(summary, indent=2)
    )

    print("\nSpatial residual analysis complete")
    print(json.dumps(summary, indent=2))
    print("\nResults saved to:", args.output)


if __name__ == "__main__":
    main()
