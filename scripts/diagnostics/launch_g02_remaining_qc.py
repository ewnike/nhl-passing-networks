#!/usr/bin/env python3
"""Read-only launch of G02 verified player patches without QC history.

Use from the NHL repository root with the NHL-FiftyOne-3.12 environment.
This script only builds a FiftyOne view and launches the App. QC changes
occur only if you intentionally run the existing G02 QC review operator.
"""

from pathlib import Path
import fiftyone as fo

DATASET_NAME = "swiss_nl_g02_identity_qc_20261119T072241_309058Z"
EXPECTED_ORIGINAL_VERIFIED = 1179


def main():
    print("\nG02 — UNREVIEWED QC OBSERVATIONS")
    print("=" * 72)

    if not fo.dataset_exists(DATASET_NAME):
        raise SystemExit(f"STOP: QC dataset missing: {DATASET_NAME}")

    dataset = fo.load_dataset(DATASET_NAME)
    dataset.reload()
    if not dataset.persistent or len(dataset) != 840:
        raise SystemExit("STOP: Unexpected G02 QC dataset; no view launched")

    missing = []
    history_count = 0
    for sample in dataset.iter_samples():
        container = getattr(sample, "player_detections", None)
        if container is None:
            continue
        for det in container.detections:
            status = getattr(det, "identity_status", None)
            history = getattr(det, "qc_history_json", None)
            if history:
                history_count += 1
            elif status == "verified":
                missing.append({
                    "id": str(det.id),
                    "name": getattr(det, "verified_player_name", None),
                    "jersey": getattr(det, "verified_jersey_number", None),
                    "image": Path(sample.filepath).name,
                })

    print("Dataset:", DATASET_NAME)
    print("Image samples:", len(dataset))
    print("Original verified review target:", EXPECTED_ORIGINAL_VERIFIED)
    print("Currently verified crops with no QC history:", len(missing))
    for record in missing:
        print(
            f"  {record['id']} | {record['name']} "
            f"#{record['jersey']} | {record['image']}"
        )

    if not missing:
        print("\nNo remaining verified crops without QC history.")
        print("Run scripts/diagnostics/audit_g02_qc.py to confirm completion.")
        return

    # Verified for this installation during G01 QC: patch sample IDs match
    # the original Detection IDs, so .select() isolates these exact boxes.
    view = (
        dataset.to_patches("player_detections")
        .select([record["id"] for record in missing])
        .sort_by("player_detections.verified_player_id")
    )

    if len(view) != len(missing):
        raise SystemExit(
            "STOP: Patch-to-detection selection count mismatch; "
            "nothing was modified"
        )

    print("\nPatches selected:", len(view))
    print("Original G02 dataset: UNCHANGED")
    print("QC dataset: UNCHANGED by this launch")
    print("Operator: G02 QC: Review or Correct Identity")
    print("\nOpen http://127.0.0.1:5151 and keep this terminal open.")
    session = fo.launch_app(
        view=view,
        address="127.0.0.1",
        port=5151,
    )
    session.wait()


if __name__ == "__main__":
    main()
