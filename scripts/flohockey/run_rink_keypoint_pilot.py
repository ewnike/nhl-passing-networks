#!/usr/bin/env python3

"""
Run HockeyRink.pt inference on the Game 1 Period 1 pilot frames.

Outputs:
    annotated_frames/
    detections.json
    inference_summary.json

This is an initial model evaluation, not a homography pipeline.
"""

import argparse
import json
import time
from pathlib import Path

from ultralytics import YOLO

DEFAULT_MODEL = Path("local_artifacts/models/hockeyrink/HockeyRink.pt")

DEFAULT_FRAMES = Path(
    "local_artifacts/flohockey/swiss_nl_2026_finals/G01/frames/P1_pilot"
)

DEFAULT_OUTPUT = Path(
    "local_artifacts/flohockey/swiss_nl_2026_finals/G01/rink_keypoint_pilot"
)


def parse_args():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--model",
        type=Path,
        default=DEFAULT_MODEL,
    )

    parser.add_argument(
        "--input-dir",
        type=Path,
        default=DEFAULT_FRAMES,
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT,
    )

    parser.add_argument(
        "--conf",
        type=float,
        default=0.25,
    )

    return parser.parse_args()


def main():

    args = parse_args()

    if not args.model.is_file():
        raise FileNotFoundError(f"Model not found: {args.model}")

    frames = sorted(args.input_dir.glob("frame_*.jpg"))

    if not frames:
        raise RuntimeError(f"No frames found in {args.input_dir}")

    args.output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    annotated_dir = args.output_dir / "annotated_frames"

    annotated_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(f"Loading model: {args.model}")

    model = YOLO(str(args.model))

    detections = []

    start_time = time.perf_counter()

    for index, frame_path in enumerate(frames, start=1):
        results = model.predict(
            source=str(frame_path),
            conf=args.conf,
            verbose=False,
        )

        result = results[0]

        frame_data = {
            "frame": frame_path.name,
            "detections": 0,
            "keypoints": [],
        }

        if result.keypoints is not None:
            keypoints = result.keypoints

            if keypoints.xy is not None:
                xy = keypoints.xy.cpu().numpy()

                frame_data["detections"] = len(xy)

                confidence = None

                if keypoints.conf is not None:
                    confidence = keypoints.conf.cpu().numpy()

                for detection_index, points in enumerate(xy):
                    detection = {
                        "detection_index": detection_index,
                        "points": [],
                    }

                    for point_index, point in enumerate(points):
                        point_data = {
                            "index": point_index,
                            "x": float(point[0]),
                            "y": float(point[1]),
                        }

                        if confidence is not None:
                            point_data["confidence"] = float(
                                confidence[detection_index][point_index]
                            )

                        detection["points"].append(point_data)

                    frame_data["keypoints"].append(detection)

        annotated = result.plot()

        output_image = annotated_dir / frame_path.name

        import cv2

        if not cv2.imwrite(str(output_image), annotated):
            raise RuntimeError(f"Failed to write annotated image: {output_image}")

        detections.append(frame_data)

        print(
            f"[{index}/{len(frames)}] "
            f"{frame_path.name}: "
            f"{frame_data['detections']} detections"
        )

    elapsed = time.perf_counter() - start_time

    summary = {
        "model": str(args.model),
        "frames_processed": len(frames),
        "total_detections": sum(item["detections"] for item in detections),
        "frames_with_detections": sum(item["detections"] > 0 for item in detections),
        "elapsed_seconds": elapsed,
        "seconds_per_frame": elapsed / len(frames),
        "confidence_threshold": args.conf,
    }

    detections_path = args.output_dir / "detections.json"

    with detections_path.open("w") as file:
        json.dump(detections, file, indent=2)

    summary_path = args.output_dir / "inference_summary.json"

    with summary_path.open("w") as file:
        json.dump(summary, file, indent=2)

    print("\nInference complete.")
    print(json.dumps(summary, indent=2))
    print(f"\nResults: {args.output_dir}")


if __name__ == "__main__":
    main()
