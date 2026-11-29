#!/usr/bin/env python3

from pathlib import Path
import hashlib
import json
import subprocess
import sys

ROOT = Path(
    "local_artifacts/flohockey/swiss_nl_2026_finals/G06"
)

PLAN = ROOT / "metadata/G06_resolution_recovery_plan_v1.json"

EXPECTED_PLAN_SHA = (
    "181a26407d7aeefc9f2e95986377638e63194db4424a765d963c87e586c33eb3"
)

SOURCE = ROOT / "source_segments"
RECEIPTS_1080 = ROOT / "metadata/acquisition_1080p/receipts"
RECEIPTS_RECOVERY = ROOT / "metadata/recovery_v1/receipts"

WORK = ROOT / "experiments/ot1_normalized_v2"
OUTPUT = (
    ROOT / "reconstructed_periods/G06_OT1_normalized_v2.mp4"
)

SEQUENCES = range(2012, 2073)
EXPECTED_FRAMES = 10980


def sha256(path):
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for block in iter(
            lambda: stream.read(1024 * 1024),
            b"",
        ):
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


def video_stream(path):
    return next(
        stream
        for stream in probe(path)
        if stream["codec_type"] == "video"
    )


def audio_stream(path):
    return next(
        stream
        for stream in probe(path)
        if stream["codec_type"] == "audio"
    )


def refuse_overwrite(path):
    if path.exists():
        raise RuntimeError(f"Refusing overwrite: {path}")


print("G06 — OT1 FRAME-ACCURATE RECONSTRUCTION V2")
print("=" * 75)

if sha256(PLAN) != EXPECTED_PLAN_SHA:
    raise RuntimeError("Recovery plan SHA-256 mismatch")

plan = json.loads(PLAN.read_text())

recovery = {
    record["sequence"]: record["selected"]["rendition"]
    for record in plan["records"]
}

sources = []

for seq in SEQUENCES:
    rendition = recovery.get(seq, "1080p")

    receipt_dir = (
        RECEIPTS_1080
        if rendition == "1080p"
        else RECEIPTS_RECOVERY / rendition
    )

    receipt_path = receipt_dir / f"{seq}.json"
    receipt = json.loads(receipt_path.read_text())

    source = SOURCE / rendition / receipt["filename"]

    if not source.is_file():
        raise RuntimeError(f"Missing source: {seq}")

    if sha256(source) != receipt["sha256"]:
        raise RuntimeError(f"Source SHA-256 mismatch: {seq}")

    sources.append((seq, rendition, source))

print(f"Verified original source segments: {len(sources)}/61")

refuse_overwrite(OUTPUT)
refuse_overwrite(WORK)

WORK.mkdir(parents=True)

video_files = []
audio_files = []

for index, (seq, rendition, source) in enumerate(sources, 1):

    video = WORK / f"seq_{seq}_video.mp4"
    audio = WORK / f"seq_{seq}_audio.m4a"

    refuse_overwrite(video)
    refuse_overwrite(audio)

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
        str(video),
    ])

    frames = int(video_stream(video)["nb_read_frames"])

    if frames != 180:
        raise RuntimeError(
            f"Sequence {seq}: expected 180 frames, got {frames}"
        )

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
        str(audio),
    ])

    a = audio_stream(audio)

    if (
        a["codec_name"] != "aac"
        or a["sample_rate"] != "48000"
        or a["channels"] != 2
    ):
        raise RuntimeError(
            f"Sequence {seq}: unexpected normalized audio"
        )

    video_files.append(video)
    audio_files.append(audio)

    print(
        f"Normalized {index:02d}/61: "
        f"seq={seq}, resolution={rendition}, "
        f"frames={frames}",
        flush=True,
    )


def create_concat_list(paths, destination):
    refuse_overwrite(destination)

    with destination.open("x") as stream:
        for path in paths:
            stream.write(f"file '{path.resolve()}'\n")


video_list = WORK / "video_concat.txt"
audio_list = WORK / "audio_concat.txt"

create_concat_list(video_files, video_list)
create_concat_list(audio_files, audio_list)

joined_video = WORK / "OT1_video_joined.mp4"
joined_audio = WORK / "OT1_audio_joined.m4a"

refuse_overwrite(joined_video)
refuse_overwrite(joined_audio)

print()
print("Concatenating normalized video...")

run([
    "ffmpeg",
    "-hide_banner",
    "-nostdin",
    "-loglevel", "error",
    "-f", "concat",
    "-safe", "0",
    "-i", str(video_list),
    "-c:v", "copy",
    "-an",
    str(joined_video),
])

joined_frames = int(
    video_stream(joined_video)["nb_read_frames"]
)

if joined_frames != EXPECTED_FRAMES:
    raise RuntimeError(
        f"Joined video frame mismatch: {joined_frames}"
    )

print(f"Joined video frames: {joined_frames}")

print("Concatenating normalized audio...")

run([
    "ffmpeg",
    "-hide_banner",
    "-nostdin",
    "-loglevel", "error",
    "-f", "concat",
    "-safe", "0",
    "-i", str(audio_list),
    "-c:a", "copy",
    str(joined_audio),
])

print("Combining audio and video...")

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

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

streams = probe(OUTPUT)

v = next(
    s for s in streams
    if s["codec_type"] == "video"
)

a = next(
    s for s in streams
    if s["codec_type"] == "audio"
)

frames = int(v["nb_read_frames"])
video_duration = float(v["duration"])
audio_duration = float(a["duration"])

print()
print("FINAL OT1 VALIDATION")
print("-" * 75)

print("Output:", OUTPUT)
print("Bytes:", OUTPUT.stat().st_size)
print("Video frames:", frames)
print("Expected frames:", EXPECTED_FRAMES)
print("Video duration:", video_duration)
print("Audio duration:", audio_duration)
print(
    "A/V duration difference:",
    round(abs(video_duration - audio_duration), 6),
)
print("Resolution:", v["width"], "x", v["height"])
print("Frame rate:", v["r_frame_rate"])
print("Audio:", a["codec_name"], a["sample_rate"], a["channels"])
print("SHA-256:", sha256(OUTPUT))

if frames != EXPECTED_FRAMES:
    raise RuntimeError("Final video frame count mismatch")

if (v["width"], v["height"]) != (1920, 1080):
    raise RuntimeError("Final resolution mismatch")

if v["r_frame_rate"] != "30/1":
    raise RuntimeError("Final frame rate mismatch")

if abs(video_duration - audio_duration) > 0.25:
    raise RuntimeError("Final audio/video duration mismatch")

print()
print("Original source files unchanged: YES")
print("Status: PASS — OT1 NORMALIZED V2 CREATED")
