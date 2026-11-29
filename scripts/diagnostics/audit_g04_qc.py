#!/usr/bin/env python3
"""Read-only completion/integrity audit for G04 FiftyOne identity-QC dataset.

Run from the NHL repository with the NHL-FiftyOne-3.12 environment.
No datasets, images, annotations, or output files are modified.
"""

import json
from collections import Counter

import fiftyone as fo

DATASET = "swiss_nl_g04_identity_qc_20261119T072241_309058Z"
EXPECTED_IMAGES = 840
EXPECTED_ORIGINALLY_VERIFIED = 1243


def normalize(value):
    return None if value is None else str(value)


def main():
    print("\nG04 — IDENTITY QC COMPLETION AUDIT (READ ONLY)")
    print("=" * 78)

    if not fo.dataset_exists(DATASET):
        raise SystemExit(f"STOP: QC dataset not found: {DATASET}")

    ds = fo.load_dataset(DATASET)
    ds.reload()

    status_counts = Counter()
    class_counts = Counter()
    final_actions = Counter()
    all_actions = Counter()
    qc_tags = Counter()

    original_verified_reviewed = 0
    history_entry_count = 0
    training_approved = 0
    missing_history = []
    inconsistencies = []
    seen_detection_ids = set()

    for sample in ds.iter_samples():
        container = getattr(sample, "player_detections", None)
        if container is None:
            inconsistencies.append(f"Missing player_detections: sample {sample.id}")
            continue

        for det in container.detections:
            did = str(det.id)
            if did in seen_detection_ids:
                inconsistencies.append(f"Duplicate detection ID: {did}")
            seen_detection_ids.add(did)

            status = getattr(det, "identity_status", None)
            status_counts[str(status) if status is not None else "missing"] += 1
            class_counts[det.label] += 1
            training_approved += int(getattr(det, "training_approved", False) is True)

            for tag in det.tags or []:
                if str(tag).startswith("qc_"):
                    qc_tags[str(tag)] += 1

            raw_history = getattr(det, "qc_history_json", None)
            if not raw_history:
                if status in ("verified", "uncertain"):
                    missing_history.append(did)
                continue

            try:
                history = json.loads(raw_history)
                if not isinstance(history, list) or not history:
                    raise ValueError("QC history must be a nonempty list")

                history_entry_count += len(history)
                for item in history:
                    all_actions[str(item.get("action", "unknown"))] += 1

                first_before = history[0].get("before", {})
                if first_before.get("identity_status") == "verified":
                    original_verified_reviewed += 1
                else:
                    inconsistencies.append(f"Unexpected initial QC status: {did}")

                last = history[-1]
                final_actions[str(last.get("action", "unknown"))] += 1
                after = last.get("after", {})
                if after.get("identity_status") != status:
                    inconsistencies.append(f"QC history status differs: {did}")
                if normalize(after.get("verified_player_id")) != normalize(
                    getattr(det, "verified_player_id", None)
                ):
                    inconsistencies.append(f"QC history player ID differs: {did}")
                if normalize(after.get("verified_team")) != normalize(
                    getattr(det, "verified_team", None)
                ):
                    inconsistencies.append(f"QC history team ID differs: {did}")
                if normalize(after.get("verified_jersey_number")) != normalize(
                    getattr(det, "verified_jersey_number", None)
                ):
                    inconsistencies.append(f"QC history jersey differs: {did}")

            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                inconsistencies.append(f"Invalid QC history for {did}: {exc}")

            if status == "verified" and not getattr(det, "verified_player_id", None):
                inconsistencies.append(f"Verified identity missing SIHF ID: {did}")

    remaining = EXPECTED_ORIGINALLY_VERIFIED - original_verified_reviewed

    print("Dataset:", ds.name)
    print("Image samples:", len(ds))
    print("Total player/goalie detections:", sum(class_counts.values()))
    print("Detection classes:", dict(class_counts))

    print("\nIDENTITY STATUS COUNTS")
    for status, count in sorted(status_counts.items()):
        print(f"  {status}: {count}")

    print("\nQC COVERAGE")
    print("Originally verified observations:", EXPECTED_ORIGINALLY_VERIFIED)
    print("Originally verified with QC history:", original_verified_reviewed)
    print("Remaining without QC history:", remaining)
    print(f"Coverage: {original_verified_reviewed / EXPECTED_ORIGINALLY_VERIFIED:.1%}")
    print("Total QC history entries (including repeats):", history_entry_count)

    print("\nFINAL QC DECISIONS (one per reviewed detection)")
    for action, count in sorted(final_actions.items()):
        print(f"  {action}: {count}")
    print("All QC actions including repeats:", dict(all_actions))

    print("\nQC LABEL TAGS")
    for tag, count in sorted(qc_tags.items()):
        print(f"  {tag}: {count}")

    print("\nINTEGRITY")
    print("Detections marked training_approved:", training_approved)
    print("Verified/uncertain detections lacking QC history:", len(missing_history))
    for did in missing_history[:25]:
        print("  UNREVIEWED:", did)
    if len(missing_history) > 25:
        print(f"  ... {len(missing_history) - 25} additional IDs")
    print("History inconsistencies:", len(inconsistencies))
    for message in inconsistencies[:25]:
        print("  WARNING:", message)
    if len(inconsistencies) > 25:
        print(f"  ... {len(inconsistencies) - 25} additional issues")

    # The reviewer previously flagged this detection as possibly misassigned #22.
    flagged_id = "6af7c5b85f085bcde80b9296"
    flagged = []
    for sample in ds.iter_samples():
        for det in sample.player_detections.detections:
            if str(det.id) != flagged_id:
                continue
            history_raw = getattr(det, "qc_history_json", None)
            try:
                history = json.loads(history_raw) if history_raw else []
                last = history[-1] if history else {}
            except (ValueError, TypeError):
                last = {}
            flagged.append((sample, det, last))

    print("\nPREVIOUSLY FLAGGED IDENTITY — MANUAL REVIEW")
    print("  Detection:", flagged_id)
    if len(flagged) == 1:
        sample, det, last = flagged[0]
        print("  Image:", sample.filepath)
        print("  Current player:", getattr(det, "verified_player_name", None))
        print("  Current jersey:", getattr(det, "verified_jersey_number", None))
        print("  Status:", getattr(det, "identity_status", None))
        print("  Last QC action:", last.get("action", "NO HISTORY"))
        print("  Review reason:", last.get("reason", ""))
        print("  Reminder: verify this crop visually if #22 remains in doubt.")
    else:
        inconsistencies.append(f"Flagged detection lookup returned {len(flagged)} records")
        print("  WARNING: Could not uniquely locate previously flagged crop")

    print("\n" + "=" * 78)
    if (
        len(ds) == EXPECTED_IMAGES
        and original_verified_reviewed == EXPECTED_ORIGINALLY_VERIFIED
        and sum(final_actions.values()) == EXPECTED_ORIGINALLY_VERIFIED
        and not missing_history
        and not inconsistencies
        and training_approved == 0
    ):
        print("STATUS: PASS — G04 QC REVIEW COVERAGE VERIFIED")
    else:
        print("STATUS: REVIEW REQUIRED — Check results before exporting")
        raise SystemExit(1)
    print("READ-ONLY AUDIT COMPLETE — No annotations or images modified")


if __name__ == "__main__":
    main()
