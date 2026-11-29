#!/usr/bin/env python3

"""
Experiment 02 — Projected Rink Geometry Validation

Projects IIHF rink geometry onto a broadcast frame using
the homography calculated in Experiment 01.

Does not rerun YOLO or estimate a new homography.

Outputs:
    projected_rink_geometry.jpg
    geometry_projection_metadata.json
"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

DEFAULT_BASE = Path("local_artifacts/flohockey/swiss_nl_2026_finals/G01")


def parse_args():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--base-dir",
        type=Path,
        default=DEFAULT_BASE,
    )

    parser.add_argument(
        "--frame",
        default="frame_0010.jpg",
    )

    return parser.parse_args()


def project_points(points, H):
    """Project physical rink coordinates into image pixels."""

    points = np.asarray(
        points,
        dtype=np.float64,
    ).reshape(-1, 1, 2)

    projected = cv2.perspectiveTransform(
        points,
        H,
    )

    return projected.reshape(-1, 2)


def draw_rink_line(image, H, x_position, color, label):
    """Draw a projected line spanning the rink width."""

    rink_points = [
        [x_position, -15.0],
        [x_position, +15.0],
    ]

    projected = project_points(rink_points, H)

    p1 = tuple(np.round(projected[0]).astype(int))

    p2 = tuple(np.round(projected[1]).astype(int))

    cv2.line(
        image,
        p1,
        p2,
        color,
        3,
        cv2.LINE_AA,
    )

    midpoint = (
        (p1[0] + p2[0]) // 2,
        (p1[1] + p2[1]) // 2,
    )

    cv2.putText(
        image,
        label,
        midpoint,
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        color,
        2,
        cv2.LINE_AA,
    )


def draw_center_circle(image, H):
    """Project the physical center faceoff circle."""

    angles = np.linspace(
        0,
        2 * np.pi,
        181,
    )

    circle = np.column_stack(
        [
            4.5 * np.cos(angles),
            4.5 * np.sin(angles),
        ]
    )

    projected = project_points(circle, H)

    polygon = np.round(projected).astype(np.int32)

    cv2.polylines(
        image,
        [polygon],
        isClosed=True,
        color=(0, 255, 255),
        thickness=3,
        lineType=cv2.LINE_AA,
    )


def draw_faceoff_dots(image, H):
    """Project the four neutral-zone faceoff dots."""

    rink_points = [
        (-6.0, +7.0),
        (-6.0, -7.0),
        (+6.0, +7.0),
        (+6.0, -7.0),
    ]

    projected = project_points(
        rink_points,
        H,
    )

    for index, point in enumerate(projected):
        center = tuple(np.round(point).astype(int))

        cv2.circle(
            image,
            center,
            9,
            (255, 0, 255),
            -1,
        )

        cv2.putText(
            image,
            f"FO-{index + 1}",
            (center[0] + 12, center[1] - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 0, 255),
            2,
        )


def main():

    args = parse_args()

    experiment_01 = args.base_dir / "homography_experiment_01" / "homography.json"

    frame_path = args.base_dir / "frames" / "P1_pilot" / args.frame

    output_dir = args.base_dir / "homography_experiment_02"

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    with experiment_01.open() as file:
        previous = json.load(file)

    if previous["frame"] != args.frame:
        raise ValueError("Homography frame does not match input frame.")

    H = np.asarray(
        previous["H_rink_to_image"],
        dtype=np.float64,
    )

    image = cv2.imread(str(frame_path))

    if image is None:
        raise FileNotFoundError(f"Cannot read frame: {frame_path}")

    # OpenCV colors are BGR.

    draw_rink_line(
        image,
        H,
        -7.65,
        (255, 0, 0),
        "WEST BLUE",
    )

    draw_rink_line(
        image,
        H,
        0.0,
        (0, 0, 255),
        "CENTER RED",
    )

    draw_rink_line(
        image,
        H,
        +7.65,
        (255, 0, 0),
        "EAST BLUE",
    )

    draw_center_circle(
        image,
        H,
    )

    draw_faceoff_dots(
        image,
        H,
    )

    output_image = output_dir / "projected_rink_geometry.jpg"

    if not cv2.imwrite(
        str(output_image),
        image,
    ):
        raise RuntimeError(f"Failed to write {output_image}")

    metadata = {
        "experiment": "G01_homography_02",
        "frame": args.frame,
        "source_homography": str(experiment_01),
        "coordinate_system": "IIHF 60m x 30m",
        "blue_line_positions_m": [-7.65, +7.65],
        "center_line_x_m": 0.0,
        "center_circle_radius_m": 4.5,
        "neutral_zone_faceoff_dots_m": [
            [-6.0, +7.0],
            [-6.0, -7.0],
            [+6.0, +7.0],
            [+6.0, -7.0],
        ],
        "validation_status": "pending_visual_inspection",
    }

    metadata_path = output_dir / "geometry_projection_metadata.json"

    with metadata_path.open("w") as file:
        json.dump(
            metadata,
            file,
            indent=2,
        )

    print("\nEXPERIMENT 02 COMPLETE")
    print("----------------------")
    print(f"Frame: {args.frame}")
    print(f"Source homography: {experiment_01}")
    print(f"Output image: {output_image}")
    print(f"Metadata: {metadata_path}")
    print("\nStatus: Pending visual inspection")


if __name__ == "__main__":
    main()
