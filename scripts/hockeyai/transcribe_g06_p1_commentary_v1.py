"""
G06 P1 — Full-Period Commentary Transcription v1

Uses the synchronized standalone period audio.
Preserves original audio, video, and research datasets.

Outputs:
  transcript_segments.csv
  transcript_manifest.json

No existing outputs are overwritten.
"""

import csv
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel


ROOT = Path(
    "local_artifacts/flohockey/"
    "swiss_nl_2026_finals/G06"
)

AUDIO = (
    ROOT / "experiments/p1_normalized_v1/"
    "P1_audio_joined.m4a"
)

VIDEO = (
    ROOT / "reconstructed_periods/"
    "G06_P1_normalized_v1.mp4"
)

OUTPUT = (
    ROOT / "transcriptions/"
    "G06_P1_commentary_transcription_v1"
)

MODEL_NAME = "small"


def sha256(path):
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for chunk in iter(
            lambda: stream.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def decode_audio(path):
    command = [
        "ffmpeg",
        "-v", "error",
        "-i", str(path),
        "-vn",
        "-ac", "1",
        "-ar", "16000",
        "-f", "f32le",
        "pipe:1",
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        check=True,
    )

    audio = np.frombuffer(
        result.stdout,
        dtype="<f4",
    ).copy()

    if len(audio) == 0:
        raise RuntimeError("Decoded audio is empty")

    return audio


def main():
    print("\nG06 P1 — FULL-PERIOD COMMENTARY TRANSCRIPTION")
    print("=" * 75)

    for path in (AUDIO, VIDEO):
        if not path.is_file():
            raise FileNotFoundError(path)

    if OUTPUT.exists() or OUTPUT.is_symlink():
        raise RuntimeError(
            f"Refusing to overwrite existing output: {OUTPUT}"
        )

    print("Audio:", AUDIO)
    print("Video:", VIDEO)

    print("\nCalculating source checksums...")
    audio_sha256 = sha256(AUDIO)
    video_sha256 = sha256(VIDEO)

    print("Audio SHA-256:", audio_sha256)
    print("Video SHA-256:", video_sha256)

    print("\nDecoding audio...")
    audio = decode_audio(AUDIO)

    duration_seconds = len(audio) / 16000

    print(
        "Decoded audio duration:",
        round(duration_seconds, 3),
        "seconds",
    )

    print("\nLoading Whisper model...")
    model = WhisperModel(
        MODEL_NAME,
        device="cpu",
        compute_type="int8",
    )

    print("\nTranscribing G06 P1...")
    segments, info = model.transcribe(
        audio,
        beam_size=5,
        vad_filter=True,
    )

    rows = []

    for index, segment in enumerate(segments, start=1):
        rows.append({
            "segment_id": index,
            "game_id": "G06",
            "period": "P1",
            "audio_start_seconds": round(
                float(segment.start), 3
            ),
            "audio_end_seconds": round(
                float(segment.end), 3
            ),
            "text": segment.text.strip(),
            "language": info.language,
        })

        if index % 100 == 0:
            print(
                f"Processed {index} transcript segments..."
            )

    if not rows:
        raise RuntimeError(
            "No transcript segments detected"
        )

    # Create output only after successful transcription.
    OUTPUT.mkdir(parents=True, exist_ok=False)

    csv_path = OUTPUT / "transcript_segments.csv"
    manifest_path = OUTPUT / "transcript_manifest.json"

    with csv_path.open(
        "x", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=list(rows[0].keys()),
        )
        writer.writeheader()
        writer.writerows(rows)

    manifest = {
        "operation": "full_period_commentary_transcription",
        "version": "v1",
        "created_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "game_id": "G06",
        "period": "P1",
        "source_audio": str(AUDIO),
        "source_audio_sha256": audio_sha256,
        "source_video": str(VIDEO),
        "source_video_sha256": video_sha256,
        "audio_duration_seconds": round(
            duration_seconds, 3
        ),
        "model": MODEL_NAME,
        "device": "cpu",
        "compute_type": "int8",
        "beam_size": 5,
        "vad_filter": True,
        "detected_language": info.language,
        "language_probability": (
            info.language_probability
        ),
        "segments": len(rows),
        "transcript_csv": str(csv_path),
        "transcript_csv_sha256": sha256(csv_path),
        "audio_video_sync": (
            "three-point content audit passed"
        ),
        "audio_video_sync_points_seconds": [
            60, 1080, 2040
        ],
        "game_clock_alignment": "pending",
        "original_artifacts_modified": False,
    }

    with manifest_path.open(
        "x", encoding="utf-8"
    ) as stream:
        json.dump(
            manifest,
            stream,
            indent=2,
            ensure_ascii=False,
        )
        stream.write("\n")

    print("\nTRANSCRIPTION COMPLETE")
    print("=" * 75)
    print("Detected language:", info.language)
    print("Segments:", len(rows))
    print("CSV:", csv_path)
    print("CSV SHA-256:", sha256(csv_path))
    print("Manifest:", manifest_path)
    print("Manifest SHA-256:", sha256(manifest_path))
    print("Original artifacts: UNCHANGED")
    print("\nSTATUS: PASS")


if __name__ == "__main__":
    main()
