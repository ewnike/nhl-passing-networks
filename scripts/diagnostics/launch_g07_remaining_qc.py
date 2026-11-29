#!/usr/bin/env python3
"""Read-only launcher for G07 identity QC observations lacking review history.

Run in the NHL-FiftyOne-3.12 environment from the NHL repo root.
Does not add, remove, or change samples, labels, or tags.
"""
import json

import fiftyone as fo

DATASET_NAME = "swiss_nl_g07_identity_qc_20261119T072241_309058Z"
EXPECTED_TOTAL_IMAGES = 1140
ORIGINAL_VERIFIED_TARGET = 1269
EXPECTED_MISSING = {
    "6afd4608c56f1c4780d10b81",
    "6afd4608c56f1c4780d10e82",
    "6afd4608c56f1c4780d110ab",
    "6afe5afbb68818941055d535",
}


def main():
    print("\nG07 — OPEN REMAINING IDENTITY QC CROPS")
    print("=" * 72)
    if not fo.dataset_exists(DATASET_NAME):
        raise SystemExit("STOP: G07 QC dataset not found. No changes made.")

    ds = fo.load_dataset(DATASET_NAME)
    ds.reload()
    if len(ds) != EXPECTED_TOTAL_IMAGES:
        raise SystemExit(
            f"STOP: Expected {EXPECTED_TOTAL_IMAGES} image samples; found {len(ds)}."
        )

    # Only count originally verified observations, using their recorded QC
    # history or their still-verified status. Never infer missing status from
    # crop ordering or from the count of visible patches.
    missing = []
    histories_reviewed = set()
    for sample in ds.iter_samples():
        labels = getattr(sample, "player_detections", None)
        if labels is None:
            continue
        for det in labels.detections:
            det_id = str(det.id)
            raw_history = getattr(det, "qc_history_json", None)
            if raw_history:
                try:
                    history = json.loads(raw_history)
                except (TypeError, json.JSONDecodeError) as exc:
                    raise SystemExit(f"STOP: Invalid QC history for {det_id}: {exc}")
                if not isinstance(history, list) or not history:
                    raise SystemExit(f"STOP: Empty/invalid QC history for {det_id}")
                if history[0].get("before", {}).get("identity_status") == "verified":
                    histories_reviewed.add(det_id)
            elif getattr(det, "identity_status", None) == "verified":
                missing.append((det_id, sample.filepath, det))

    missing_ids = {item[0] for item in missing}
    print("Originally verified target:", ORIGINAL_VERIFIED_TARGET)
    print("Originally verified with QC history:", len(histories_reviewed))
    print("Verified identities lacking QC history:", len(missing))
    for det_id, filepath, det in sorted(missing):
        print(f"  {det_id} | {filepath.split('/')[-1]} | {getattr(det, 'verified_player_name', None)}")

    # This launcher targets the exact audit previously reported. If anything
    # has changed since then, stop and request a fresh audit instead.
    if missing_ids != EXPECTED_MISSING:
        raise SystemExit(
            "STOP: Unreviewed detection IDs differ from the previous G07 audit. "
            "Rerun audit_g07_qc.py before launching."
        )
    if len(histories_reviewed) + len(missing) != ORIGINAL_VERIFIED_TARGET:
        raise SystemExit("STOP: Original verified observation coverage doesn't reconcile.")

    patches = ds.to_patches("player_detections").select(sorted(missing_ids))
    if len(patches) != len(missing_ids):
        raise SystemExit("STOP: Patch selection count mismatch.")

    print("\nPatches selected:", len(patches))
    print("Use: G07 QC: Review or Correct Identity")
    print("Only the independent G07 QC copy is opened.")
    print("No annotations modified by this launcher.")
    session = fo.launch_app(
        view=patches,
        address="127.0.0.1",
        port=5151,
    )
    print("\nOpen http://localhost:5151 and keep this terminal running.")
    session.wait()


if __name__ == "__main__":
    main()
