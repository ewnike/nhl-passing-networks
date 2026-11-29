#!/usr/bin/env python3
"""G06 P3 frame-accurate, resumable reconstruction."""

from pathlib import Path
import hashlib
import json
import subprocess
import sys

ROOT = Path("local_artifacts/flohockey/swiss_nl_2026_finals/G06")
PLAN = ROOT / "metadata/G06_resolution_recovery_plan_v1.json"

EXPECTED_PLAN_SHA = (
    "181a26407d7aeefc9f2e95986377638e63194db4424a765d963c87e586c33eb3"
)

BOUNDARIES = ROOT / "metadata/period_boundaries.json"

EXPECTED_BOUNDARIES_SHA = (
    "2fc5177da3bfaddabbe38f8c717e8e59d1a7ac960bd2fdf571448347f9d78af0"
)

SOURCE = ROOT / "source_segments"
RECEIPTS_1080 = ROOT / "metadata/acquisition_1080p/receipts"
RECEIPTS_RECOVERY = ROOT / "metadata/recovery_v1/receipts"

WORK = ROOT / "experiments/p3_normalized_v1"
OUTPUT = ROOT / "reconstructed_periods/G06_P3_normalized_v1.mp4"

START = 1528
END = 1830
EXPECTED_SEGMENTS = 303
EXPECTED_FRAMES = 54540


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run(command):
    subprocess.run(command, check=True)


def probe(path):
    result = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-count_frames",
            "-show_entries",
            "stream=codec_type,codec_name,nb_read_frames,"
            "duration,width,height,r_frame_rate,"
            "sample_rate,channels",
            "-of", "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)["streams"]


def get_stream(path, kind):
    return next(
        s for s in probe(path)
        if s["codec_type"] == kind
    )


def validate_video(path, expected_frames):
    v = get_stream(path, "video")

    if int(v["nb_read_frames"]) != expected_frames:
        raise RuntimeError(
            f"Frame count mismatch: {path}"
        )

    if (v["width"], v["height"]) != (1920, 1080):
        raise RuntimeError(
            f"Resolution mismatch: {path}"
        )

    if v["r_frame_rate"] != "30/1":
        raise RuntimeError(
            f"Frame rate mismatch: {path}"
        )


def validate_audio(path):
    a = get_stream(path, "audio")

    if (
        a["codec_name"] != "aac"
        or a["sample_rate"] != "48000"
        or a["channels"] != 2
    ):
        raise RuntimeError(
            f"Audio format mismatch: {path}"
        )


def normalize_video(source, destination):
    run([
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-loglevel", "error",
        "-i", str(source),
        "-map", "0:v:0",
        "-vf",
        "scale=1920:1080:flags=lanczos,"
        "setsar=1,format=yuv420p,"
        "setpts=N/(30*TB)",
        "-frames:v", "180",
        "-fps_mode", "passthrough",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-an",
        str(destination),
    ])


def normalize_audio(source, destination):
    run([
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-loglevel", "error",
        "-i", str(source),
        "-map", "0:a:0",
        "-af",
        "aresample=48000:async=0,"
        "asetpts=PTS-STARTPTS",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "48000",
        "-ac", "2",
        str(destination),
    ])


def concat_files(paths, list_path, output_path, stream_type):
    if output_path.exists():
        print(f"Existing joined file: {output_path}")
        return

    if list_path.exists():
        raise RuntimeError(
            f"Refusing to overwrite concat list: {list_path}"
        )

    with list_path.open("x") as stream:
        for path in paths:
            stream.write(f"file '{path.resolve()}'\n")

    command = [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-loglevel", "error",
        "-f", "concat",
        "-safe", "0",
        "-i", str(list_path),
    ]

    if stream_type == "video":
        command += ["-c:v", "copy", "-an"]
    else:
        command += ["-c:a", "copy"]

    command.append(str(output_path))
    run(command)


print("G06 — P3 FRAME-ACCURATE RECONSTRUCTION V1")
print("=" * 75)

if sha256(PLAN) != EXPECTED_PLAN_SHA:
    raise RuntimeError("Recovery plan checksum mismatch")

if sha256(BOUNDARIES) != EXPECTED_BOUNDARIES_SHA:
    raise RuntimeError("Period-boundary manifest checksum mismatch")

if OUTPUT.exists():
    raise RuntimeError(f"Refusing overwrite: {OUTPUT}")

plan = json.loads(PLAN.read_text())

recovery = {
    record["sequence"]: record["selected"]["rendition"]
    for record in plan["records"]
}

sources = []

for seq in range(START, END + 1):
    rendition = recovery.get(seq, "1080p")

    receipt_dir = (
        RECEIPTS_1080
        if rendition == "1080p"
        else RECEIPTS_RECOVERY / rendition
    )

    receipt = json.loads(
        (receipt_dir / f"{seq}.json").read_text()
    )

    source = SOURCE / rendition / receipt["filename"]

    if not source.is_file():
        raise RuntimeError(f"Missing source: {seq}")

    if sha256(source) != receipt["sha256"]:
        raise RuntimeError(f"Source checksum mismatch: {seq}")

    sources.append((seq, rendition, source))

if len(sources) != EXPECTED_SEGMENTS:
    raise RuntimeError("Unexpected source segment count")

print(f"Verified source segments: {len(sources)}/{EXPECTED_SEGMENTS}")

WORK.mkdir(parents=True, exist_ok=True)
OUTPUT.parent.mkdir(parents=True, exist_ok=True)

video_files = []
audio_files = []

for index, (seq, rendition, source) in enumerate(sources, 1):
    video = WORK / f"seq_{seq}_video.mp4"
    audio = WORK / f"seq_{seq}_audio.m4a"

    # Existing intermediates are validated before reuse.
    if video.exists():
        validate_video(video, 180)
    else:
        normalize_video(source, video)
        validate_video(video, 180)

    if audio.exists():
        validate_audio(audio)
    else:
        normalize_audio(source, audio)
        validate_audio(audio)

    video_files.append(video)
    audio_files.append(audio)

    print(
        f"Validated {index:03d}/{EXPECTED_SEGMENTS}: "
        f"seq={seq}, rendition={rendition}",
        flush=True,
    )

video_list = WORK / "video_concat.txt"
audio_list = WORK / "audio_concat.txt"

joined_video = WORK / "P3_video_joined.mp4"
joined_audio = WORK / "P3_audio_joined.m4a"

print()
print("Joining normalized video...")

concat_files(
    video_files,
    video_list,
    joined_video,
    "video",
)

validate_video(joined_video, EXPECTED_FRAMES)

print("Joined video frames:", EXPECTED_FRAMES)

print("Joining normalized audio...")

concat_files(
    audio_files,
    audio_list,
    joined_audio,
    "audio",
)

validate_audio(joined_audio)

print("Combining final audio/video...")

run([
    "ffmpeg",
    "-hide_banner",
    "-nostdin",
    "-loglevel", "error",
    "-i", str(joined_video),
    "-i", str(joined_audio),
    "-map", "0:v:0",
    "-map", "1:a:0",
    "-c", "copy",
    "-movflags", "+faststart",
    str(OUTPUT),
])

validate_video(OUTPUT, EXPECTED_FRAMES)
validate_audio(OUTPUT)

v = get_stream(OUTPUT, "video")
a = get_stream(OUTPUT, "audio")

video_duration = float(v["duration"])
audio_duration = float(a["duration"])

print()
print("FINAL P3 VALIDATION")
print("-" * 75)

print("Output:", OUTPUT)
print("Bytes:", OUTPUT.stat().st_size)
print("Frames:", v["nb_read_frames"])
print("Expected frames:", EXPECTED_FRAMES)
print("Video duration:", video_duration)
print("Audio duration:", audio_duration)
print(
    "A/V duration difference:",
    round(abs(video_duration - audio_duration), 6),
)
print("Resolution:", v["width"], "x", v["height"])
print("Frame rate:", v["r_frame_rate"])
print("SHA-256:", sha256(OUTPUT))

if abs(video_duration - 1818.0) > 0.1:
    raise RuntimeError("Unexpected video duration")

if abs(video_duration - audio_duration) > 0.5:
    raise RuntimeError("Audio/video duration discrepancy")

print()
print("Status: PASS — G06 P3 NORMALIZED V1 CREATED")
print("Original MPEG-TS files unchanged: YES")
