#!/usr/bin/env python3

"""
Experiment 06 — Stage 6C
South-Boards Player Identity Validation

Creates two synchronized contact sheets:

1. BoT-SORT annotated frames
2. Original unannotated frames

Frames: 0048–0061 inclusive

No model inference.
No tracking execution.
No existing experiment outputs modified.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE = Path("local_artifacts/flohockey/swiss_nl_2026_finals/G01")

TRACKING = Path(
    "local_artifacts/hockeyai_test/swiss_nl_2026_finals/G01/experiment_06/stage_6b"
)

ORIGINAL_DIR = BASE / "frames/P1_dense_09_12"
TRACKED_DIR = TRACKING / "annotated_frames"

OUTPUT_DIR = TRACKING / "identity_validation"

FRAME_IDS = list(range(48, 62))

# Original broadcast resolution: 1920 x 1080.
# Crop the lower portion while retaining enough
# horizontal context to follow the players.
#
# Coordinates: (left, top, right, bottom)
CROP = (400, 550, 1600, 1080)

COLS = 2

TILE_WIDTH = 1200
TILE_HEIGHT = 530
LABEL_HEIGHT = 45

FONT = ImageFont.load_default()


def create_sheet(source_dir, output_path, title):

    rows = (len(FRAME_IDS) + COLS - 1) // COLS

    sheet = Image.new(
        "RGB",
        (
            COLS * TILE_WIDTH,
            rows * (TILE_HEIGHT + LABEL_HEIGHT),
        ),
        "white",
    )

    draw = ImageDraw.Draw(sheet)

    for index, frame_number in enumerate(FRAME_IDS):
        filename = f"frame_{frame_number:04d}.jpg"
        path = source_dir / filename

        if not path.is_file():
            raise FileNotFoundError(path)

        with Image.open(path) as source:
            image = source.convert("RGB")

            if image.size != (1920, 1080):
                raise ValueError(f"Unexpected frame dimensions: {path}: {image.size}")

            image = image.crop(CROP)

        x = (index % COLS) * TILE_WIDTH
        y = (index // COLS) * (TILE_HEIGHT + LABEL_HEIGHT)

        sheet.paste(image, (x, y))

        draw.text(
            (x + 12, y + TILE_HEIGHT + 12),
            (f"Frame {frame_number:04d} | t={frame_number / 25:.2f}s"),
            fill="black",
            font=FONT,
        )

    if output_path.exists():
        raise FileExistsError(f"Output already exists: {output_path}")

    sheet.save(output_path, quality=95)

    print(f"{title}: {output_path}")


def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("\nEXPERIMENT 06 — STAGE 6C\nSOUTH-BOARDS IDENTITY VALIDATION\n" + "-" * 65)

    create_sheet(
        TRACKED_DIR,
        OUTPUT_DIR / "south_boards_tracking_contact_sheet.jpg",
        "Tracking contact sheet",
    )

    create_sheet(
        ORIGINAL_DIR,
        OUTPUT_DIR / "south_boards_original_contact_sheet.jpg",
        "Original contact sheet",
    )

    print("\nFrames:", len(FRAME_IDS))
    print("Frame range:", FRAME_IDS[0], "to", FRAME_IDS[-1])
    print("Crop:", CROP)
    print("No inference performed.")
    print("Existing tracking data unchanged.")


if __name__ == "__main__":
    main()
