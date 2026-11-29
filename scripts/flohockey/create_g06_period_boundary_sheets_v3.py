#!/usr/bin/env python3
"""Create G06 high-resolution period-boundary inspection sheets."""

from pathlib import Path
from PIL import Image, ImageDraw
import hashlib
import io
import json
import math
import subprocess

ROOT = Path("local_artifacts/flohockey/swiss_nl_2026_finals/G06")

PLAN = ROOT / "metadata/G06_resolution_recovery_plan_v1.json"
SOURCE_ROOT = ROOT / "source_segments"

RECEIPTS_1080 = ROOT / "metadata/acquisition_1080p/receipts"
RECEIPTS_RECOVERY = ROOT / "metadata/recovery_v1/receipts"

OUTPUT = ROOT / "inspection/period_boundaries_v3"

EXPECTED_PLAN_SHA = (
    "181a26407d7aeefc9f2e95986377638e63194db4424a765d963c87e586c33eb3"
)

WINDOWS = {
    "P1_start": (499, 507),
    "P1_end": (811, 835),
    "P2_start": (1047, 1055),
    "P2_end": (1341, 1355),
    "P3_start": (1523, 1533),
    "P3_end": (1909, 1931),
    "OT1_start": (2009, 2015),
    "OT1_end": (2067, 2081),
}

SAMPLE_OFFSETS = (1, 3, 5)

FIRST_SEQUENCE = 267

THUMB_W = 480
THUMB_H = 270
LABEL_H = 52

COLUMNS = 3
PAD = 12


def sha256(path):
    h = hashlib.sha256()

    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)

    return h.hexdigest()


if not PLAN.is_file() or sha256(PLAN) != EXPECTED_PLAN_SHA:
    raise RuntimeError("Recovery plan missing or changed")

plan = json.loads(PLAN.read_text())

recovery = {
    record["sequence"]: record["selected"]["rendition"]
    for record in plan["records"]
}


def resolve(seq):
    rendition = recovery.get(seq, "1080p")

    if rendition == "1080p":
        receipt_path = RECEIPTS_1080 / f"{seq}.json"
    else:
        receipt_path = (
            RECEIPTS_RECOVERY / rendition / f"{seq}.json"
        )

    if not receipt_path.is_file():
        raise RuntimeError(f"Missing receipt: {seq}")

    receipt = json.loads(receipt_path.read_text())

    if (
        receipt["sequence"] != seq
        or receipt["rendition"] != rendition
    ):
        raise RuntimeError(f"Receipt mismatch: {seq}")

    path = SOURCE_ROOT / rendition / receipt["filename"]

    if not path.is_file():
        raise RuntimeError(f"Missing source: {seq}")

    if sha256(path) != receipt["sha256"]:
        raise RuntimeError(f"SHA-256 mismatch: {seq}")

    return path, rendition


def extract_frame(path, offset):
    # Output seeking: decode from the beginning of the TS segment.
    command = [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-loglevel", "error",
        "-i", str(path),
        "-ss", str(offset),
        "-frames:v", "1",
        "-f", "image2pipe",
        "-vcodec", "png",
        "-",
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        check=True,
    )

    if not result.stdout:
        raise RuntimeError(
            f"No frame extracted: {path}, offset={offset}"
        )

    return Image.open(
        io.BytesIO(result.stdout)
    ).convert("RGB")


def timestamp(seq, offset):
    elapsed = (seq - FIRST_SEQUENCE) * 6 + offset

    hours, remainder = divmod(elapsed, 3600)
    minutes, seconds = divmod(remainder, 60)

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


# Preflight: refuse overwriting any previously created sheet.
for name in WINDOWS:
    destination = OUTPUT / f"G06_{name}_v3.jpg"

    if destination.exists():
        raise RuntimeError(
            f"Refusing overwrite: {destination}"
        )

OUTPUT.mkdir(parents=True, exist_ok=True)

print("G06 — FINAL PERIOD BOUNDARY CONTACT SHEETS")
print("=" * 75)

total_frames = 0

for name, (start, end) in WINDOWS.items():
    samples = [
        (seq, offset)
        for seq in range(start, end + 1)
        for offset in SAMPLE_OFFSETS
    ]

    rows = math.ceil(len(samples) / COLUMNS)

    cell_w = THUMB_W + PAD
    cell_h = THUMB_H + LABEL_H + PAD

    sheet = Image.new(
        "RGB",
        (
            COLUMNS * cell_w + PAD,
            rows * cell_h + PAD,
        ),
        "white",
    )

    draw = ImageDraw.Draw(sheet)

    print()
    print(name)
    print("-" * 50)

    for index, (seq, offset) in enumerate(samples):
        path, rendition = resolve(seq)

        frame = extract_frame(path, offset)
        frame.thumbnail((THUMB_W, THUMB_H))

        col = index % COLUMNS
        row = index // COLUMNS

        x = PAD + col * cell_w
        y = PAD + row * cell_h

        sheet.paste(frame, (x, y))

        draw.text(
            (x + 5, y + THUMB_H + 5),
            f"Seq {seq} +{offset}s | {timestamp(seq, offset)}",
            fill="black",
        )

        draw.text(
            (x + 5, y + THUMB_H + 27),
            f"Source: {rendition}",
            fill="black",
        )

        total_frames += 1

    destination = OUTPUT / f"G06_{name}_v3.jpg"

    with destination.open("xb") as stream:
        sheet.save(stream, format="JPEG", quality=92)

    print("Sequences:", start, "through", end)
    print("Frames:", len(samples))
    print("Output:", destination.name)
    print("SHA-256:", sha256(destination))

print()
print("=" * 75)
print("Total extracted inspection frames:", total_frames)
print("Original source files unchanged: YES")
print("Status: PASS — FINAL G06 BOUNDARY SHEETS CREATED")
