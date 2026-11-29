#!/usr/bin/env python3

"""
G01 Experiment 1 — Image-to-Rink Homography

Input:
    HockeyRink.pt inference detections.json
    frame_0010.jpg

Coordinate system:
    IIHF 60 m x 30 m
    Origin: center ice
    X: west (-) to east (+)
    Y: south (-) to north (+)

Outputs:
    homography.json
    landmark_residuals.csv
    homography_overlay.jpg

This experiment evaluates one frame.
It does not establish full-game calibration.
"""

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np

DEFAULT_BASE = Path("local_artifacts/flohockey/swiss_nl_2026_finals/G01")

# Physical coordinates from our documented
# HockeyRink 56-keypoint IIHF landmark dictionary.
#
# These are experiment-specific correspondences,
# not a replacement for the full dictionary.

RINK_POINTS = {
    20: (-7.65, 15.00),
    22: (-6.00, 7.00),
    23: (-6.00, -7.00),
    24: (0.00, 15.00),
    25: (0.00, 4.50),
    26: (0.00, 0.00),
    27: (0.00, -4.50),
    32: (6.00, 7.00),
}


def parse_args():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--frame",
        default="frame_0010.jpg",
    )

    parser.add_argument(
        "--confidence",
        type=float,
        default=0.80,
    )

    parser.add_argument(
        "--ransac-threshold",
        type=float,
        default=5.0,
        help="RANSAC reprojection threshold in image pixels",
    )

    parser.add_argument(
        "--base-dir",
        type=Path,
        default=DEFAULT_BASE,
    )

    return parser.parse_args()


def load_frame_predictions(path, frame_name):

    with path.open() as f:
        data = json.load(f)

    for frame in data:
        if frame["frame"] == frame_name:
            return frame

    raise ValueError(f"Frame not found in detections: {frame_name}")


def project_points(points, matrix):

    points = np.asarray(
        points,
        dtype=np.float64,
    ).reshape(-1, 1, 2)

    transformed = cv2.perspectiveTransform(
        points,
        matrix,
    )

    return transformed.reshape(-1, 2)


def main():

    args = parse_args()

    detections_path = args.base_dir / "rink_keypoint_pilot" / "detections.json"

    frame_path = args.base_dir / "frames" / "P1_pilot" / args.frame

    output_dir = args.base_dir / "homography_experiment_01"

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    frame_data = load_frame_predictions(
        detections_path,
        args.frame,
    )

    if frame_data["detections"] != 1:
        raise RuntimeError("Expected exactly one rink detection.")

    predictions = frame_data["keypoints"][0]["points"]

    image_points = []
    rink_points = []
    selected = []

    for point in predictions:
        kp = point["index"]

        if kp not in RINK_POINTS:
            continue

        confidence = point.get(
            "confidence",
            0.0,
        )

        if confidence < args.confidence:
            continue

        x = float(point["x"])
        y = float(point["y"])

        image_points.append([x, y])
        rink_points.append(RINK_POINTS[kp])

        selected.append(
            {
                "kp": kp,
                "confidence": confidence,
                "image_x": x,
                "image_y": y,
                "rink_x": RINK_POINTS[kp][0],
                "rink_y": RINK_POINTS[kp][1],
            }
        )

    if len(selected) < 4:
        raise RuntimeError("Insufficient keypoints for homography.")

    image_points = np.asarray(
        image_points,
        dtype=np.float64,
    )

    rink_points = np.asarray(
        rink_points,
        dtype=np.float64,
    )

    # Estimate rink -> image so the RANSAC
    # threshold is measured in pixels.

    H_rink_to_image, mask = cv2.findHomography(
        rink_points,
        image_points,
        method=cv2.RANSAC,
        ransacReprojThreshold=args.ransac_threshold,
    )

    if H_rink_to_image is None:
        raise RuntimeError("Homography estimation failed.")

    inliers = mask.ravel().astype(bool)

    if int(inliers.sum()) < 4:
        raise RuntimeError("Fewer than four RANSAC inliers.")

    # Invert to obtain image -> rink.

    H_image_to_rink = np.linalg.inv(H_rink_to_image)

    H_image_to_rink /= H_image_to_rink[2, 2]

    projected_image = project_points(
        rink_points,
        H_rink_to_image,
    )

    residuals = np.linalg.norm(
        projected_image - image_points,
        axis=1,
    )

    rows = []

    for index, item in enumerate(selected):
        row = {
            **item,
            "inlier": bool(inliers[index]),
            "projected_image_x": float(projected_image[index, 0]),
            "projected_image_y": float(projected_image[index, 1]),
            "residual_pixels": float(residuals[index]),
        }

        rows.append(row)

    inlier_residuals = residuals[inliers]

    summary = {
        "experiment": "G01_homography_01",
        "frame": args.frame,
        "coordinate_reference": ("docs/hockeyrink/hockeyrink_keypoints.md"),
        "confidence_threshold": args.confidence,
        "ransac_threshold_pixels": args.ransac_threshold,
        "candidate_landmarks": len(selected),
        "ransac_inliers": int(inliers.sum()),
        "ransac_outliers": int((~inliers).sum()),
        "inlier_mean_error_pixels": float(inlier_residuals.mean()),
        "inlier_median_error_pixels": float(np.median(inlier_residuals)),
        "inlier_max_error_pixels": float(inlier_residuals.max()),
        "H_rink_to_image": (H_rink_to_image.tolist()),
        "H_image_to_rink": (H_image_to_rink.tolist()),
        "landmarks": rows,
    }

    output_json = output_dir / "homography.json"

    with output_json.open("w") as f:
        json.dump(
            summary,
            f,
            indent=2,
        )

    output_csv = output_dir / "landmark_residuals.csv"

    with output_csv.open(
        "w",
        newline="",
    ) as f:
        writer = csv.DictWriter(
            f,
            fieldnames=list(rows[0].keys()),
        )

        writer.writeheader()
        writer.writerows(rows)

    # Annotate the original broadcast frame.

    image = cv2.imread(str(frame_path))

    if image is None:
        raise RuntimeError(f"Unable to load frame: {frame_path}")

    for row in rows:
        observed = (
            int(round(row["image_x"])),
            int(round(row["image_y"])),
        )

        projected = (
            int(round(row["projected_image_x"])),
            int(round(row["projected_image_y"])),
        )

        color = (0, 255, 0) if row["inlier"] else (0, 0, 255)

        # Observed model prediction.
        cv2.circle(
            image,
            observed,
            7,
            color,
            -1,
        )

        # Reprojected rink landmark.
        cv2.drawMarker(
            image,
            projected,
            (255, 255, 0),
            cv2.MARKER_CROSS,
            18,
            2,
        )

        cv2.line(
            image,
            observed,
            projected,
            (255, 255, 255),
            2,
        )

        cv2.putText(
            image,
            f"KP-{row['kp']}",
            (
                observed[0] + 10,
                observed[1] - 10,
            ),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            color,
            2,
        )

    output_image = output_dir / "homography_overlay.jpg"

    if not cv2.imwrite(
        str(output_image),
        image,
    ):
        raise RuntimeError(f"Failed to save: {output_image}")

    print("\nG01 HOMOGRAPHY EXPERIMENT")
    print("------------------------")

    print(f"Candidate landmarks: {len(selected)}")

    print(f"RANSAC inliers: {inliers.sum()}")

    print(f"Mean inlier error: {inlier_residuals.mean():.3f} px")

    print(f"Median inlier error: {np.median(inlier_residuals):.3f} px")

    print(f"Maximum inlier error: {inlier_residuals.max():.3f} px")

    print("\nImage-to-rink homography:")

    print(H_image_to_rink)

    print("\nOutputs:")
    print(output_json)
    print(output_csv)
    print(output_image)


if __name__ == "__main__":
    main()
