#!/usr/bin/env python3
"""
Inventory HockeyRink training annotations.

Reads YOLO pose annotations directly from Dataset.zip.

Outputs:
    - annotation_coverage.csv

This script does not modify the source dataset.
"""

import csv
from pathlib import Path
from zipfile import ZipFile

ARCHIVE = Path(
    "local_artifacts/datasets/hockeyrink/Dataset.zip"
)

OUTPUT = Path(
    "local_artifacts/hockeyrink_test/"
    "annotation_coverage.csv"
)

records = []

with ZipFile(ARCHIVE) as archive:

    annotation_files = sorted(
        name
        for name in archive.namelist()
        if "/annotations/" in name
        and name.endswith(".txt")
        and not name.startswith("__MACOSX/")
        and not Path(name).name.startswith("._")
    )

    for filename in annotation_files:

        content = archive.read(filename).decode("utf-8")

        for row_index, line in enumerate(content.splitlines()):

            if not line.strip():
                continue

            values = line.split()

            if len(values) != 173:
                print(
                    "Unexpected annotation length:",
                    filename,
                    len(values),
                )
                continue

            keypoints = values[5:]

            visible_ids = []

            for landmark_id in range(56):

                offset = landmark_id * 3

                visibility = int(
                    float(keypoints[offset + 2])
                )

                if visibility > 0:
                    visible_ids.append(landmark_id)

            records.append({
                "annotation_file": filename,
                "row_index": row_index,
                "visible_count": len(visible_ids),
                "visible_ids": ",".join(
                    str(i) for i in visible_ids
                ),
            })

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

with OUTPUT.open("w", newline="") as file:

    writer = csv.DictWriter(
        file,
        fieldnames=[
            "annotation_file",
            "row_index",
            "visible_count",
            "visible_ids",
        ],
    )

    writer.writeheader()
    writer.writerows(records)

records.sort(
    key=lambda row: row["visible_count"],
    reverse=True,
)

print("\nTotal annotation rows:", len(records))

print("\nTop 15 annotations by landmark coverage:")

for row in records[:15]:
    print(
        f"{row['visible_count']:2d} landmarks | "
        f"{row['annotation_file']}"
    )

print("\nSaved:", OUTPUT)
