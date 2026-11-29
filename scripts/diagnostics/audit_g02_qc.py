#!/usr/bin/env python3
"""Read-only G02 identity QC completion and consistency audit.

Run from the nhl-passing-networks repository root, with NHL-FiftyOne-3.12:
    python -u scripts/diagnostics/audit_g02_qc.py

No exports, saved views, annotations, or datasets are created or modified.
"""

import json
from collections import Counter

import fiftyone as fo

DATASET = "swiss_nl_g02_identity_qc_20261119T072241_309058Z"
ORIGINAL_VERIFIED_TARGET = 1179
EXPECTED_SAMPLES = 840
ALLOWED_ACTIONS = {"confirm", "correct", "uncertain"}


def main():
    print("\nG02 — IDENTITY QC COMPLETION AUDIT (READ ONLY)")
    print("=" * 78)
    if not fo.dataset_exists(DATASET):
        raise SystemExit(f"STOP: QC dataset not found: {DATASET}")

    ds = fo.load_dataset(DATASET)
    ds.reload()

    statuses = Counter()
    final_actions = Counter()
    all_actions = Counter()
    qc_tags = Counter()
    classes = Counter()
    missing_review = []
    issues = []
    reviewed_originally_verified = set()
    seen_detection_ids = set()
    histories = 0
    training_approved = 0

    for sample in ds.iter_samples():
        labels = getattr(sample, "player_detections", None)
        if labels is None:
            issues.append(f"Missing player_detections: sample {sample.id}")
            continue
        for det in labels.detections:
            did = str(det.id)
            if did in seen_detection_ids:
                issues.append(f"Duplicate detection ID: {did}")
            seen_detection_ids.add(did)
            classes[str(det.label)] += 1
            current_status = str(getattr(det, "identity_status", None) or "missing")
            statuses[current_status] += 1
            current_id = getattr(det, "verified_player_id", None)
            training_approved += bool(getattr(det, "training_approved", False))
            for tag in det.tags or []:
                if str(tag).startswith("qc_"):
                    qc_tags[str(tag)] += 1

            raw = getattr(det, "qc_history_json", None)
            if not raw:
                if current_status in ("verified", "uncertain"):
                    missing_review.append(did)
                continue

            try:
                history = json.loads(raw)
                if not isinstance(history, list) or not history:
                    raise ValueError("QC history is not a nonempty list")
                for item in history:
                    action = item.get("action")
                    if action not in ALLOWED_ACTIONS:
                        raise ValueError(f"Unknown QC action: {action}")
                    all_actions[action] += 1
                before_first = history[0]["before"]
                last = history[-1]
                final = last["after"]
                if before_first.get("identity_status") != "verified":
                    raise ValueError("First QC decision did not begin with a verified identity")
                if final.get("identity_status") != current_status:
                    raise ValueError("Current identity status differs from last QC history entry")
                expected_id = final.get("verified_player_id")
                if (str(expected_id) if expected_id is not None else None) != (str(current_id) if current_id is not None else None):
                    raise ValueError("Current SIHF ID differs from last QC history entry")
                if current_status == "verified" and not current_id:
                    raise ValueError("Verified identity is missing SIHF player ID")
                if last.get("detection_id") and str(last["detection_id"]) != did:
                    raise ValueError("History references a different detection")
                if did in reviewed_originally_verified:
                    raise ValueError("Duplicate reviewed detection ID")
                reviewed_originally_verified.add(did)
                final_actions[last["action"]] += 1
                histories += len(history)
            except (ValueError, KeyError, TypeError) as exc:
                issues.append(f"{did}: {exc}")

    remaining = ORIGINAL_VERIFIED_TARGET - len(reviewed_originally_verified)
    print("Dataset:", ds.name)
    print("Image samples:", len(ds))
    print("Total player/goalie detections:", sum(classes.values()))
    print("Detection classes:", dict(sorted(classes.items())))

    print("\nIDENTITY STATUS COUNTS")
    for status, count in sorted(statuses.items()):
        print(f"  {status}: {count}")

    print("\nQC COVERAGE")
    print("Originally verified observations:", ORIGINAL_VERIFIED_TARGET)
    print("Originally verified with QC history:", len(reviewed_originally_verified))
    print("Remaining without QC history:", remaining)
    print(f"Coverage: {100 * len(reviewed_originally_verified) / ORIGINAL_VERIFIED_TARGET:.1f}%")
    print("Total history entries (including repeat reviews):", histories)

    print("\nFINAL QC DECISIONS (one per reviewed detection)")
    for action, count in sorted(final_actions.items()):
        print(f"  {action}: {count}")
    print("All QC actions including repeats:", dict(sorted(all_actions.items())))

    print("\nQC LABEL TAGS")
    for tag, count in sorted(qc_tags.items()):
        print(f"  {tag}: {count}")
    if not qc_tags:
        print("  None")

    print("\nINTEGRITY")
    print("Detections marked training_approved:", training_approved)
    print("Verified/uncertain detections lacking QC history:", len(missing_review))
    for did in missing_review[:30]:
        print("  UNREVIEWED:", did)
    if len(missing_review) > 30:
        print(f"  ... {len(missing_review) - 30} more")
    print("History inconsistencies:", len(issues))
    for issue in issues[:20]:
        print("  WARNING:", issue)

    print("\n" + "=" * 78)
    if (
        len(ds) == EXPECTED_SAMPLES
        and len(reviewed_originally_verified) == ORIGINAL_VERIFIED_TARGET
        and not missing_review
        and not issues
        and training_approved == 0
        and sum(final_actions.values()) == ORIGINAL_VERIFIED_TARGET
    ):
        print("STATUS: PASS — G02 QC REVIEW COVERAGE VERIFIED")
    else:
        print("STATUS: REVIEW REQUIRED — Examine counts above before exporting")
    print("READ-ONLY AUDIT COMPLETE — No annotations or images modified")


if __name__ == "__main__":
    main()
