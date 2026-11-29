import csv
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import cv2
import torch
from ultralytics import YOLO

model_path = Path("local_artifacts/models/hockeyrink/HockeyRink.pt")

stem = "00be33b8-21ba-42f8-af6a-b47016027da6"

image_path = (
    Path("local_artifacts/hockeyrink_test/reference_set_2") / stem / f"{stem}.jpg"
)

annotation_path = image_path.with_suffix(".txt")

output_dir = image_path.parent / "pretrained_inference_v1"


def sha256_file(path):
    """Calculate SHA-256 without loading the entire file into memory."""

    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


for path in (model_path, image_path, annotation_path):
    if not path.is_file():
        raise FileNotFoundError(path)

print("Model:", model_path)
print("Image:", image_path)
print("Annotation:", annotation_path)
print("Output:", output_dir)

if output_dir.exists() and any(output_dir.iterdir()):
    raise FileExistsError(f"Output directory is not empty: {output_dir}")

# Load the pretrained HockeyRink model
print("\nLoading HockeyRink model...")

model = YOLO(str(model_path))

# Verify the expected model configuration
if model.task != "pose":
    raise ValueError(f"Expected pose model, found: {model.task}")

if list(model.model.kpt_shape) != [56, 3]:
    raise ValueError(f"Expected [56, 3] keypoints, found: {model.model.kpt_shape}")

print("Model task:", model.task)
print("Model classes:", model.names)
print("Keypoint shape:", model.model.kpt_shape)

# Run inference without saving files
print("\nRunning inference...")

results = model.predict(
    source=str(image_path),
    imgsz=640,
    conf=0.25,
    device="cpu",
    save=False,
    verbose=False,
)

# Verify the inference result
if len(results) != 1:
    raise RuntimeError(f"Expected one image result, found {len(results)}")

result = results[0]

if result.keypoints is None:
    raise RuntimeError("No keypoints returned")

if result.keypoints.data.shape != (1, 56, 3):
    raise RuntimeError(
        f"Unexpected keypoint tensor shape: {result.keypoints.data.shape}"
    )

print("Rink detections:", len(result.boxes))
print("Keypoint tensor shape:", result.keypoints.data.shape)

print("\nInference validation passed.")
print("No experiment files written.")

# Extract all 56 predicted keypoints
keypoints = result.keypoints.data[0].cpu().numpy()

height, width = result.orig_shape

# Prepare CSV rows
rows = []

for kp_id, (x, y, confidence) in enumerate(keypoints):
    rows.append(
        {
            "landmark_id": kp_id,
            "predicted_x_px": float(x),
            "predicted_y_px": float(y),
            "predicted_x_normalized": float(x / width),
            "predicted_y_normalized": float(y / height),
            "keypoint_confidence": float(confidence),
        }
    )

# Create the output directory if necessary
output_dir.mkdir(parents=True, exist_ok=True)

csv_path = output_dir / "predicted_keypoints.csv"

# Prevent accidental overwriting
with csv_path.open("x", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=rows[0].keys())

    writer.writeheader()
    writer.writerows(rows)

print(f"\nSaved {len(rows)} predicted keypoints:")
print(csv_path)

# ------------------------------------------------------------
# Preserve inference provenance and reproducibility metadata
# ------------------------------------------------------------

metadata = {
    "experiment": {
        "name": "hockeyrink_pretrained_inference_v1",
        "reference_set": "SHL_reference_set_2",
        "frame_id": stem,
        "created_utc": datetime.now(timezone.utc).isoformat(),
    },
    "model": {
        "checkpoint_path": str(model_path),
        "checkpoint_sha256": sha256_file(model_path),
        "architecture": "YOLOv8-Large Pose",
        "task": model.task,
        "class_names": model.names,
        "keypoint_shape": list(model.model.kpt_shape),
        "weights_updated": False,
    },
    "input": {
        "image_path": str(image_path),
        "image_sha256": sha256_file(image_path),
        "image_width_px": width,
        "image_height_px": height,
        "source_annotation_path": str(annotation_path),
        "source_annotation_sha256": sha256_file(annotation_path),
    },
    "inference": {
        "imgsz": 640,
        "conf": 0.25,
        "device": "cpu",
        "detections": len(result.boxes),
        "keypoints_per_detection": 56,
        "keypoint_components": 3,
        "prediction_source": "pretrained_HockeyRink_YOLO_pose_model",
        "homography_used": False,
    },
    "environment": {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "torch": torch.__version__,
        "ultralytics": version("ultralytics"),
        "opencv_python": cv2.__version__,
        "fiftyone": version("fiftyone"),
    },
    "artifacts": {
        "predicted_keypoints_csv": "predicted_keypoints.csv",
    },
}

metadata_path = output_dir / "inference_metadata.json"

with metadata_path.open("x") as file:
    json.dump(metadata, file, indent=2)

print("\nSaved inference metadata:")
print(metadata_path)
