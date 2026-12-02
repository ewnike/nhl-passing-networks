#!/usr/bin/env python3
"""Create a visual audit contact sheet from the ALREADY SAVED G06 PARSeq run.

No model loading, OCR inference, retraining, or G07 access. Uses Pillow only.
Read-only with respect to existing artifacts and source images; creates ONE
new, exclusive diagnostic folder with contact_sheet.png and provenance.json.

From repo root, with the dedicated PARSeq environment:
  ~/Downloads/NHL-Jersey-PARSeq-v1/.venv/bin/python \
    scripts/reid/g06_exp04_parseq_contact_sheet_v1.py
"""
from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "local_artifacts/reid/G06_Exp04_hockey_parseq_five_boxes_v1"
FRAMES = ROOT / "local_artifacts/possession_probe_G06_P1_puck_10fps_v1/frames"
OUT = ROOT / "local_artifacts/reid/G06_Exp04_hockey_parseq_contact_sheet_v1"
CASES = [
    (3810, "T10:0005", "#96 verified anchor"),
    (3828, "T10:0004", "#21 human-reported"),
    (3855, "T10:0053", "#36 human-reported"),
    (3861, "T10:0059", "#96 candidate (unverified stitch)"),
    (3891, "T10:0070", "#36 human-reported"),
]
VARIANTS = ("upper_back", "center_torso", "broad_torso")


def require(ok, message):
    if not ok:
        raise SystemExit("STOP: " + message)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda: f.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def csv_rows(path):
    require(path.is_file(), "Missing preserved OCR output: " + str(path))
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def place(canvas, img, origin, size, Image):
    # Fit inside a fixed cell without obscuring image/crop content.
    scaled = img.copy()
    scaled.thumbnail(size, Image.Resampling.NEAREST)
    x, y = origin
    canvas.paste(scaled, (x + (size[0] - scaled.width) // 2,
                          y + (size[1] - scaled.height) // 2))


def run():
    require(Path.cwd().resolve() == ROOT, "Run from repository root")
    require(not OUT.exists(), "Diagnostic destination exists; never overwrite: " + str(OUT))
    from PIL import Image, ImageDraw, ImageFont

    roi_file = INPUT / "per_roi_predictions.csv"
    probe_file = INPUT / "per_probe_predictions.csv"
    summary_file = INPUT / "run_summary.json"
    for p in (roi_file, probe_file, summary_file):
        require(p.is_file(), "Missing existing Experiment 04 output: " + str(p))
    summary = json.loads(summary_file.read_text(encoding="utf-8"))
    require(summary.get("experiment") == "G06_Exp04_hockey_parseq_five_boxes_v1",
            "Unexpected source experiment")
    roi_rows = csv_rows(roi_file)
    probes = csv_rows(probe_file)
    require(len(roi_rows) == 15 and len(probes) == 5, "Expected 15 ROI rows and 5 probes")

    grouped = defaultdict(dict)
    for row in roi_rows:
        key = (int(row["source_frame"]), row["track_uid"])
        require(row["roi_variant"] not in grouped[key], "Duplicate ROI for " + str(key))
        grouped[key][row["roi_variant"]] = row
    probe_by = {(int(r["source_frame"]), r["track_uid"]): r for r in probes}
    keys = {(frame, uid) for frame, uid, _ in CASES}
    require(set(grouped) == keys and set(probe_by) == keys, "Saved OCR case IDs changed")
    require(all(set(grouped[key]) == set(VARIANTS) for key in keys),
            "Missing preserved ROI proposal")

    # Full video thumbnail + exact source player crop + each ROI.
    col_widths = [430, 260, 260, 260, 260]
    lefts = [25]
    for width in col_widths[:-1]:
        lefts.append(lefts[-1] + width + 12)
    row_height = 315
    top = 90
    width = lefts[-1] + col_widths[-1] + 25
    height = top + len(CASES) * row_height + 35
    canvas = Image.new("RGB", (width, height), (248, 248, 248))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=19)
    small = ImageFont.load_default(size=15)
    draw.text((25, 15), "G06 P1 | frozen hockey PARSeq | five-box visual audit",
              fill=(15, 15, 15), font=font)
    draw.text((25, 46), "Human review labels are EVALUATION ONLY; inspect whether jersey number is visible.",
              fill=(50, 50, 50), font=small)
    inputs = {"roi_predictions": digest(roi_file),
              "probe_predictions": digest(probe_file),
              "run_summary": digest(summary_file)}
    source_hashes = {}

    for i, (frame, uid, reviewer) in enumerate(CASES):
        key = (frame, uid)
        items = grouped[key]
        first = items["upper_back"]
        fi = (frame - 3660) // 3
        require(3660 + 3 * fi == frame, "Unexpected source frame index")
        path = FRAMES / f"frame_{fi:06d}.jpg"
        require(path.is_file(), "Missing source frame " + str(path))
        source_hash = digest(path)
        require(all(r["source_frame_sha256"] == source_hash for r in items.values()),
                "Source JPEG differs from pinned OCR inference input: " + str(path))
        source_hashes[str(frame)] = source_hash

        with Image.open(path) as original:
            source = original.convert("RGB")
        # Reuse the preserved coordinate output, not a newly calculated crop.
        cl, ct, cr, cb = [int(first[x]) for x in
                          ("crop_left", "crop_top", "crop_right", "crop_bottom")]
        require(0 <= cl < cr <= source.width and 0 <= ct < cb <= source.height,
                "Invalid saved full-frame player crop")
        person = source.crop((cl, ct, cr, cb))
        marked = source.copy()
        md = ImageDraw.Draw(marked)
        md.rectangle((cl, ct, cr - 1, cb - 1), outline=(240, 45, 25), width=7)
        images = [marked, person]
        headings = ["Source frame / player box", "Player crop"]
        for variant in VARIANTS:
            r = items[variant]
            coords = [int(r[x]) for x in ("roi_x1", "roi_y1", "roi_x2", "roi_y2")]
            require(0 <= coords[0] < coords[2] <= person.width and
                    0 <= coords[1] < coords[3] <= person.height,
                    "Invalid saved number ROI coordinates: " + variant)
            images.append(person.crop(tuple(coords)))
            headings.append(variant + " -> " +
                            (r["digit_prediction"] or "UNKNOWN") +
                            " (" + r["token_probability_geometric_mean"] + ")")
        y = top + i * row_height
        best = probe_by[key]
        draw.text((25, y), f"Frame {frame} / {uid} | {reviewer} | best="
                  + (best["best_of_three_number"] or "UNKNOWN"),
                  fill=(25, 25, 25), font=font)
        for j, (name, image) in enumerate(zip(headings, images)):
            x = lefts[j]
            draw.text((x, y + 31), name, fill=(35, 35, 35), font=small)
            draw.rectangle((x, y + 57, x + col_widths[j] - 1, y + 284),
                           outline=(195, 195, 195), width=1)
            place(canvas, image, (x + 5, y + 62),
                  (col_widths[j] - 10, 217), Image)

    # Create the new folder only after all source validations and images succeed.
    OUT.mkdir(parents=True, exist_ok=False)
    destination = OUT / "contact_sheet.png"
    canvas.save(destination, format="PNG")
    meta = {
        "experiment": "G06_Exp04_hockey_parseq_contact_sheet_v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_ocr_run": str(INPUT.relative_to(ROOT)),
        "input_sha256": inputs, "source_image_sha256": source_hashes,
        "output_png_sha256": digest(destination),
        "frames": [x[0] for x in CASES],
        "note": "Source JPEG, original boxed player, and three exact stored ROI crops. No model inference. Human labels are review only. G07 untouched.",
    }
    with (OUT / "provenance.json").open("x", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
        f.write("\n")
    print("PASS: Visual audit contact sheet written; OCR was NOT rerun.")
    print("PNG:", destination)
    print("PNG SHA-256:", meta["output_png_sha256"])
    print("G07 untouched; original outputs unchanged.")
    print("To view on macOS: open " + str(destination))


if __name__ == "__main__":
    run()
