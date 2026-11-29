"""
G04 Identity Quality Review — Contact Sheets

PURPOSE
-------
Generate contact sheets for Fribourg #86 and #93 to visually
inspect potential player-identity labeling errors.

INPUT
-----
Persistent FiftyOne dataset:
swiss_nl_g04_player_image_review_pilot_v1

OUTPUT
------
local_artifacts/quality_review/G04/
    fribourg_95_contact_sheet.jpg
    fribourg_97_contact_sheet.jpg
    fribourg_95_97_review_index.csv

SAFETY
------
Read-only access to FiftyOne.
Does not modify identities, bounding boxes, or source images.
"""

import csv
from pathlib import Path

import fiftyone as fo
from PIL import Image, ImageDraw, ImageFont

DATASET = "swiss_nl_g04_player_image_review_pilot_v1"

OUTPUT = Path("local_artifacts/quality_review/G04")
OUTPUT.mkdir(parents=True, exist_ok=True)

TARGETS = {
    95: "De la Rose Jacob",
    97: "Marchon Nathan",
}

TEAM_ID = "103138"

COLUMNS = 5
CELL_WIDTH = 220
CELL_HEIGHT = 260
IMAGE_HEIGHT = 220

dataset = fo.load_dataset(DATASET)

observations = {jersey: [] for jersey in TARGETS}

for sample in dataset:
    for detection in sample.player_detections.detections:

        if getattr(detection, "identity_status", None) != "verified":
            continue

        if str(getattr(detection, "verified_team", "")) != TEAM_ID:
            continue

        jersey = getattr(detection, "verified_jersey_number", None)

        if jersey is None:
            continue

        jersey = int(jersey)

        if jersey not in TARGETS:
            continue

        observations[jersey].append({
            "sample_id": sample.id,
            "detection_id": detection.id,
            "filepath": sample.filepath,
            "period": sample.period,
            "frame": sample.source_frame_index_approx,
            "bbox": detection.bounding_box,
        })

index_rows = []

for jersey, records in observations.items():

    records.sort(key=lambda r: (r["period"], r["frame"]))

    rows = (len(records) + COLUMNS - 1) // COLUMNS

    sheet = Image.new(
        "RGB",
        (COLUMNS * CELL_WIDTH, rows * CELL_HEIGHT),
        "white",
    )

    draw = ImageDraw.Draw(sheet)

    for index, record in enumerate(records, start=1):

        image = Image.open(record["filepath"]).convert("RGB")

        width, height = image.size

        x, y, w, h = record["bbox"]

        x1 = max(0, int(x * width))
        y1 = max(0, int(y * height))
        x2 = min(width, int((x + w) * width))
        y2 = min(height, int((y + h) * height))

        crop = image.crop((x1, y1, x2, y2))

        crop.thumbnail((CELL_WIDTH - 12, IMAGE_HEIGHT - 12))

        col = (index - 1) % COLUMNS
        row = (index - 1) // COLUMNS

        left = col * CELL_WIDTH
        top = row * CELL_HEIGHT

        paste_x = left + (CELL_WIDTH - crop.width) // 2
        paste_y = top + (IMAGE_HEIGHT - crop.height) // 2

        sheet.paste(crop, (paste_x, paste_y))

        label = f"#{jersey} | {index:03d} | P{record['period']}"

        draw.text(
            (left + 8, top + IMAGE_HEIGHT + 5),
            label,
            fill="black",
        )

        draw.text(
            (left + 8, top + IMAGE_HEIGHT + 22),
            f"Frame {record['frame']}",
            fill="black",
        )

        index_rows.append({
            "jersey": jersey,
            "player": TARGETS[jersey],
            "review_number": index,
            "period": record["period"],
            "frame": record["frame"],
            "sample_id": record["sample_id"],
            "detection_id": record["detection_id"],
            "filepath": record["filepath"],
        })

    output_path = OUTPUT / f"fribourg_{jersey}_contact_sheet.jpg"

    sheet.save(output_path, quality=95)

    print(
        f"Fribourg #{jersey}: "
        f"{len(records)} crops saved to {output_path}"
    )

index_path = OUTPUT / "fribourg_95_97_review_index.csv"

with index_path.open("w", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=[
            "jersey",
            "player",
            "review_number",
            "period",
            "frame",
            "sample_id",
            "detection_id",
            "filepath",
        ],
    )
    writer.writeheader()
    writer.writerows(index_rows)

print("\nG04 CONTACT SHEET GENERATION: PASS")
print("Total crops:", len(index_rows))
print("Review index:", index_path)
