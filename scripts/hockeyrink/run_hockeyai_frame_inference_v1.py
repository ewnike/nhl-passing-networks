from collections import Counter
from pathlib import Path

import cv2
from ultralytics import YOLO

video_path = Path.home() / "Downloads" / "segment-1776521076923_1_445.ts"

model_path = Path("local_artifacts/models/hockeyai/HockeyAI_model_weight.pt")

for path in (video_path, model_path):
    if not path.is_file():
        raise FileNotFoundError(path)

# Open original transport stream
cap = cv2.VideoCapture(str(video_path))

if not cap.isOpened():
    raise RuntimeError("Cannot open video")

# Select frame 75
frame_index = 75

cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)

success, frame = cap.read()

cap.release()

if not success:
    raise RuntimeError("Failed to decode frame 75")

print("Frame:", frame_index)
print("Frame dimensions:", frame.shape)
print("Segment-relative time:", frame_index / 25, "seconds")

# Load pretrained HockeyAI model
model = YOLO(str(model_path))

print("\nModel task:", model.task)
print("Model classes:", model.names)

# Run inference directly on the decoded frame
results = model.predict(
    source=frame,
    imgsz=1280,
    conf=0.15,
    device="cpu",
    save=False,
    verbose=False,
)

result = results[0]
# Generate a visualization in memory
annotated_frame = result.plot()
counts = Counter()

print("\nDetected objects:")
print("-" * 50)

for box in result.boxes:
    class_id = int(box.cls.item())
    confidence = float(box.conf.item())

    class_name = model.names[class_id]

    counts[class_name] += 1

    print(f"{class_name:12s} confidence={confidence:.4f}")

print("\nSummary:")

output_dir = Path(
    "local_artifacts/hockeyai_test/swiss_nl_2026_finals/G01/frame_inference_v1"
)

output_dir.mkdir(parents=True, exist_ok=True)

output_path = output_dir / "frame_0075_detections.jpg"

if output_path.exists():
    raise FileExistsError(f"Output already exists: {output_path}")

if not cv2.imwrite(str(output_path), annotated_frame):
    raise RuntimeError(f"Failed to save visualization: {output_path}")

print("\nDetection overlay saved:", output_path)

for name, count in sorted(counts.items()):
    print(f"{name:12s}: {count}")

print("\nTotal detections:", len(result.boxes))

print("\nOriginal TS file unchanged.")
print("Model weights unchanged.")
print("No experiment files written.")
