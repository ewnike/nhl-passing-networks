#!/usr/bin/env python3

"""
Experiment 06 — Stage 6A
HockeyAI Multi-Frame Object Detection

Runs pretrained HockeyAI inference on 75 consecutive
G01 broadcast frames.

Preserves:
    Bounding boxes
    Class IDs and names
    Confidence scores
    Bounding-box center
    Bottom-center position
    Frame-relative timestamps

Does not perform tracking.
Does not estimate homographies.
Does not modify source frames or model weights.
"""

import argparse
import csv
import json
import time
from collections import Counter
from pathlib import Path

import cv2
from ultralytics import YOLO

BASE = Path("local_artifacts/flohockey/swiss_nl_2026_finals/G01")

DEFAULT_MODEL = Path("local_artifacts/models/hockeyai/HockeyAI_model_weight.pt")

DEFAULT_FRAMES = BASE / "frames/P1_dense_09_12"

DEFAULT_OUTPUT = Path(
    "local_artifacts/hockeyai_test/swiss_nl_2026_finals/G01/experiment_06/stage_6a"
)


def parse_args():

    parser = argparse.ArgumentParser(description=__doc__)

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
        "--confidence",
        type=float,
        default=0.15,
    )

    parser.add_argument(
        "--imgsz",
        type=int,
        default=1280,
    )

    parser.add_argument(
        "--fps",
        type=float,
        default=25.0,
    )

    parser.add_argument(
        "--device",
        default="cpu",
    )

    return parser.parse_args()


def main():

    args = parse_args()

    if not args.model.is_file():
        raise FileNotFoundError(args.model)

    if not args.input_dir.is_dir():
        raise FileNotFoundError(args.input_dir)

    if not 0 <= args.confidence <= 1:
        raise ValueError("Confidence must be between 0 and 1")

    if args.fps <= 0:
        raise ValueError("FPS must be positive")

    frames = sorted(args.input_dir.glob("frame_*.jpg"))

    if not frames:
        raise RuntimeError("No frames found")

    print("\nEXPERIMENT 06 — STAGE 6A")
    print("HOCKEYAI MULTI-FRAME DETECTION")
    print("-" * 65)

    print("Frames:", len(frames))
    print("Model:", args.model)
    print("Confidence:", args.confidence)
    print("Image size:", args.imgsz)
    print("Device:", args.device)

    model = YOLO(str(args.model))

    output_frames = args.output_dir / "annotated_frames"

    args.output_dir.mkdir(parents=True, exist_ok=True)
    output_frames.mkdir(parents=True, exist_ok=True)

    records = []
    summaries = []

    total_counts = Counter()

    start_time = time.perf_counter()

    for frame_index, frame_path in enumerate(frames):
        image = cv2.imread(str(frame_path))

        if image is None:
            raise RuntimeError(f"Cannot read {frame_path}")

        results = model.predict(
            source=image,
            imgsz=args.imgsz,
            conf=args.confidence,
            device=args.device,
            save=False,
            verbose=False,
        )

        result = results[0]

        detections = []

        frame_counts = Counter()

        for box in result.boxes:
            class_id = int(box.cls.item())

            confidence = float(box.conf.item())

            class_name = model.names[class_id]

            x1, y1, x2, y2 = [float(value) for value in box.xyxy[0].tolist()]

            center_x = (x1 + x2) / 2
            center_y = (y1 + y2) / 2

            bottom_center_x = center_x
            bottom_center_y = y2

            detections.append(
                {
                    "class_id": class_id,
                    "class_name": class_name,
                    "confidence": confidence,
                    "bbox_xyxy": [x1, y1, x2, y2],
                    "bbox_center": [center_x, center_y],
                    "bbox_bottom_center": [
                        bottom_center_x,
                        bottom_center_y,
                    ],
                }
            )

            frame_counts[class_name] += 1
            total_counts[class_name] += 1

        records.append(
            {
                "frame": frame_path.name,
                "frame_index": frame_index,
                "time_seconds": frame_index / args.fps,
                "image_width": image.shape[1],
                "image_height": image.shape[0],
                "detections": detections,
            }
        )

        summary = {
            "frame": frame_path.name,
            "frame_index": frame_index,
            "time_seconds": frame_index / args.fps,
            "total_detections": len(detections),
        }

        for class_name in model.names.values():
            summary[class_name] = frame_counts[class_name]

        summaries.append(summary)

        annotated = result.plot()

        output_path = output_frames / frame_path.name

        if not cv2.imwrite(str(output_path), annotated):
            raise RuntimeError(f"Cannot save annotated frame: {output_path}")

        print(
            f"[{frame_index + 1:02d}/{len(frames)}] "
            f"{frame_path.name}: "
            f"{len(detections)} detections"
        )

    elapsed = time.perf_counter() - start_time

    output_json = args.output_dir / "detections.json"

    output_json.write_text(json.dumps(records, indent=2) + "\n")

    output_csv = args.output_dir / "detection_summary.csv"

    with output_csv.open("w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(summaries[0].keys()),
            lineterminator="\n",
        )

        writer.writeheader()
        writer.writerows(summaries)

    inference_summary = {
        "experiment": "06",
        "stage": "6A",
        "model": str(args.model),
        "frames_processed": len(frames),
        "total_detections": sum(total_counts.values()),
        "class_counts": dict(total_counts),
        "elapsed_seconds": elapsed,
        "seconds_per_frame": elapsed / len(frames),
        "confidence_threshold": args.confidence,
        "image_size": args.imgsz,
        "fps": args.fps,
        "device": args.device,
    }

    output_summary = args.output_dir / "inference_summary.json"

    output_summary.write_text(json.dumps(inference_summary, indent=2) + "\n")

    print("\nEXPERIMENT 06 — DETECTION SUMMARY")
    print("-" * 65)

    print("Frames processed:", len(frames))
    print("Total detections:", sum(total_counts.values()))

    print("\nDetections by class:")

    for class_name, count in sorted(total_counts.items()):
        print(f"  {class_name:12s}: {count}")

    print("\nElapsed seconds:", f"{elapsed:.2f}")
    print("Seconds per frame:", f"{elapsed / len(frames):.3f}")

    print("\nSaved:")
    print(output_json)
    print(output_csv)
    print(output_summary)
    print(output_frames)


if __name__ == "__main__":
    main()
