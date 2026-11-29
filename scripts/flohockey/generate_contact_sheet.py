#!/usr/bin/env python3

"""
Generate a contact sheet from numbered video frames.

Example:
python scripts/flohockey/generate_contact_sheet.py \
    --input-dir path/to/frames \
    --start 60 \
    --end 74 \
    --columns 3 \
    --output path/to/contact_sheet.jpg
"""

import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw


def parse_args():
    parser = argparse.ArgumentParser()

    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int)
    parser.add_argument("--columns", type=int, default=3)
    parser.add_argument("--thumb-width", type=int, default=640)

    return parser.parse_args()


def main():
    args = parse_args()

    if args.columns < 1 or args.thumb_width < 1:
        raise ValueError("Columns and thumbnail width must be positive.")

    files = sorted(args.input_dir.glob("frame_*.jpg"))

    selected = [
        file
        for file in files
        if args.start <= int(file.stem.split("_")[-1])
        and (args.end is None or int(file.stem.split("_")[-1]) <= args.end)
    ]

    if not selected:
        raise RuntimeError("No matching frames found.")

    thumb_w = args.thumb_width
    thumb_h = round(thumb_w * 9 / 16)
    label_h = 35

    rows = math.ceil(len(selected) / args.columns)

    sheet = Image.new(
        "RGB",
        (
            args.columns * thumb_w,
            rows * (thumb_h + label_h),
        ),
        "white",
    )

    draw = ImageDraw.Draw(sheet)

    for index, file in enumerate(selected):
        with Image.open(file) as source:
            image = source.convert("RGB")
            image.thumbnail(
                (thumb_w, thumb_h),
                Image.Resampling.LANCZOS,
            )

        col = index % args.columns
        row = index // args.columns

        x = col * thumb_w
        y = row * (thumb_h + label_h)

        sheet.paste(image, (x, y))

        draw.text(
            (x + 10, y + thumb_h + 8),
            file.name,
            fill="black",
        )

    args.output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    sheet.save(args.output, quality=95)

    print(f"Created: {args.output}")
    print(f"Frames: {len(selected)}")


if __name__ == "__main__":
    main()
