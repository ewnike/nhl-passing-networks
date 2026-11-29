#!/usr/bin/env python3
"""
Analyze existing BoT-SORT tracking labels stored in AWS S3.

Read-only experiment:
- No S3 objects modified
- No local files created
- No model inference performed
- No existing datasets modified
"""

from collections import Counter, defaultdict
from pathlib import Path

import boto3


BUCKET = "ewnike-nhl-passing-networks-2026"

PREFIX = "runs/botsort/flo_clip_001_wide_botsort/labels/"

CLASS_NAMES = {
    0: "centriod",
    1: "faceoff",
    2: "goal",
    3: "goalie",
    4: "player",
    5: "puck",
    6: "referee",
}


def main():
    s3 = boto3.client("s3")

    tracks = defaultdict(list)
    frame_numbers = set()
    total_detections = 0

    paginator = s3.get_paginator("list_objects_v2")

    for page in paginator.paginate(
        Bucket=BUCKET,
        Prefix=PREFIX,
    ):
        for obj in page.get("Contents", []):
            key = obj["Key"]

            if not key.endswith(".txt"):
                continue

            filename = Path(key).name

            frame_number = int(filename.rsplit("_", 1)[-1].replace(".txt", ""))

            response = s3.get_object(
                Bucket=BUCKET,
                Key=key,
            )

            content = response["Body"].read().decode("utf-8")

            frame_numbers.add(frame_number)

            for line in content.splitlines():
                values = line.split()

                if len(values) != 6:
                    raise ValueError(f"Unexpected label format: {key}: {line}")

                class_id = int(values[0])
                track_id = int(values[5])

                tracks[track_id].append((frame_number, class_id))

                total_detections += 1

    if not frame_numbers:
        raise RuntimeError("No tracking labels found")

    print("\nBoT-SORT Tracking Analysis")
    print("=" * 65)

    print("Frames analyzed:", len(frame_numbers))
    print("First frame:", min(frame_numbers))
    print("Last frame:", max(frame_numbers))
    print("Total detections:", total_detections)
    print("Unique track IDs:", len(tracks))

    print("\nTrack Summary")
    print("-" * 65)

    for track_id in sorted(tracks):
        observations = tracks[track_id]

        frames = sorted({frame for frame, _ in observations})

        classes = Counter(class_id for _, class_id in observations)

        first_frame = frames[0]
        last_frame = frames[-1]

        span = last_frame - first_frame + 1
        missing_frames = span - len(frames)

        class_labels = [
            CLASS_NAMES.get(class_id, str(class_id)) for class_id in sorted(classes)
        ]

        print(
            f"Track {track_id:3d} | "
            f"{','.join(class_labels):16s} | "
            f"first={first_frame:3d} | "
            f"last={last_frame:3d} | "
            f"observed={len(frames):3d} | "
            f"missing={missing_frames:3d}"
        )

    print("\nRead-only analysis complete.")
    print("No S3 objects modified.")
    print("No local files written.")


if __name__ == "__main__":
    main()
