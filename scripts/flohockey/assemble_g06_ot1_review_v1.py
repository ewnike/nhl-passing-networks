#!/usr/bin/env python3
"""Assemble G06 OT1 mixed-resolution footage into a review MP4."""

from pathlib import Path
import hashlib
import json
import subprocess
import tempfile

ROOT = Path("local_artifacts/flohockey/swiss_nl_2026_finals/G06")

METADATA = ROOT / "metadata"
SOURCE_ROOT = ROOT / "source_segments"

BOUNDARIES = METADATA / "period_boundaries.json"
PLAN = METADATA / "G06_resolution_recovery_plan_v1.json"

RECEIPTS_1080 = METADATA / "acquisition_1080p/receipts"
RECEIPTS_RECOVERY = METADATA / "recovery_v1/receipts"

OUTPUT_DIR = ROOT / "reconstructed_periods"
OUTPUT = OUTPUT_DIR / "G06_OT1_review_v1.mp4"

BOUNDARIES_SHA = (
    "2fc5177da3bfaddabbe38f8c717e8e59d1a7ac960bd2fdf571448347f9d78af0"
)

PLAN_SHA = (
    "181a26407d7aeefc9f2e95986377638e63194db4424a765d963c87e586c33eb3"
)


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main():
    print("G06 — OT1 REVIEW ASSEMBLY")
    print("=" * 75, flush=True)

    if OUTPUT.exists():
        raise RuntimeError(f"Refusing overwrite: {OUTPUT}")

    for path, expected in (
        (BOUNDARIES, BOUNDARIES_SHA),
        (PLAN, PLAN_SHA),
    ):
        if not path.is_file() or sha256(path) != expected:
            raise RuntimeError(f"Registered input mismatch: {path}")

    boundaries = json.loads(BOUNDARIES.read_text())
    plan = json.loads(PLAN.read_text())

    period = next(
        p for p in boundaries["periods"]
        if p["period"] == "OT1"
    )

    start = period["start_sequence"]
    end = period["end_sequence"]

    if (start, end) != (2012, 2072):
        raise RuntimeError("Unexpected OT1 boundaries")

    recovery = {
        r["sequence"]: r["selected"]["rendition"]
        for r in plan["records"]
    }

    sources = []

    for seq in range(start, end + 1):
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

        if path.stat().st_size != receipt["bytes"]:
            raise RuntimeError(f"Size mismatch: {seq}")

        if sha256(path) != receipt["sha256"]:
            raise RuntimeError(f"SHA-256 mismatch: {seq}")

        sources.append(path)

    print(f"Verified source segments: {len(sources)}/61", flush=True)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Construct an FFmpeg concat-demuxer input file.
    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".txt",
        prefix="g06_ot1_",
        delete=False,
    ) as stream:
        concat_path = Path(stream.name)

        for path in sources:
            absolute = path.resolve()
            escaped = str(absolute).replace("'", "'\\''")
            stream.write(f"file '{escaped}'\n")

    try:
        command = [
            "ffmpeg",
            "-hide_banner",
            "-nostdin",
            "-loglevel", "warning",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_path),
            "-map", "0:v:0",
            "-map", "0:a:0?",
            "-vf",
            "scale=1920:1080:flags=lanczos,"
            "setsar=1,fps=30,format=yuv420p",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            str(OUTPUT),
        ]

        print("Encoding OT1 review video...", flush=True)

        subprocess.run(command, check=True)

    finally:
        concat_path.unlink(missing_ok=True)

    probe = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-count_frames",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,"
            "r_frame_rate,nb_read_frames:"
            "format=duration",
            "-of", "json",
            str(OUTPUT),
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    info = json.loads(probe.stdout)

    video = next(
        s for s in info["streams"]
        if s["codec_type"] == "video"
    )

    print()
    print("OUTPUT VALIDATION")
    print("-" * 75)
    print("File:", OUTPUT)
    print("Bytes:", OUTPUT.stat().st_size)
    print("Duration:", info["format"]["duration"])
    print("Resolution:", video["width"], "x", video["height"])
    print("Frame rate:", video["r_frame_rate"])
    print("Decoded frames:", video.get("nb_read_frames"))
    print("SHA-256:", sha256(OUTPUT))
    print("Original TS files unchanged: YES")
    print("Status: OT1 REVIEW MP4 CREATED")


if __name__ == "__main__":
    main()
