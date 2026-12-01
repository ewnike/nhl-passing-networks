#!/usr/bin/env python3
"""G06 T10:0005 frame-level identity evidence registry (additive).

Use:
  python scripts/reid/g06_t10_0005_time_aware_registry_v1.py preflight
  python scripts/reid/g06_t10_0005_time_aware_registry_v1.py run

Loads cached tracking, color-gate, official roster, manually reviewed lineup,
and the human verification note. Never executes a detector, Re-ID model, or
imports FiftyOne. G07 is not referenced. Outputs only two new versioned files
under docs/reid/.  The ORIGINAL tracking ID is never edited.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

TRACK = "T10:0005"
ANCHOR_SOURCE_FRAMES = (3801, 3804, 3807, 3810, 3813)
EXPECTED_TRACK_SHA = "ab611e8fd4c5d6a847767a9e1d174e7ff10c0eaebaecae97a7bd899a59713795"
TARGET_TEAM_ID = "101151"
TARGET_JERSEY = "96"
SOURCE_FPS = 30
OUTPUT = Path("docs/reid/G06_T10_0005_time_aware_identity_observations_v1.csv")
SUMMARY = Path("docs/reid/G06_T10_0005_time_aware_identity_observations_v1_summary.json")

TRACKS = Path("local_artifacts/reid/G06_P1_cached_player_tracklets_v1/track_observations.csv")
GATE = Path("local_artifacts/reid/G06_P1_T10_0005_color_gate_v1/frame_decisions.csv")
GATE_SUMMARY = Path("local_artifacts/reid/G06_P1_T10_0005_color_gate_v1/audit_summary.json")
NOTE = Path("docs/reid/G06_T10_0005_anchor_human_verification_2026-11-30.md")
ROSTER = Path("data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv")
LINEUPS = Path("data/pilots/G06_P1/G06_P1_candidate_matchup_intervals_v3.csv")


def require(condition, message):
    if not condition:
        raise SystemExit("STOP: " + message)


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build():
    paths = (TRACKS, GATE, GATE_SUMMARY, NOTE, ROSTER, LINEUPS)
    for path in paths:
        require(path.is_file(), f"Missing required source: {path}")
    for path in (OUTPUT, SUMMARY):
        require(not path.exists(), f"Output exists; original not overwritten: {path}")

    tracking_hash = sha256(TRACKS)
    require(tracking_hash == EXPECTED_TRACK_SHA,
            "Cached tracking CSV checksum does not match prior experiment")
    gate_summary = json.loads(GATE_SUMMARY.read_text(encoding="utf-8"))
    require(gate_summary.get("baseline_track_uid") == TRACK, "Wrong gate track")
    require(abs(float(gate_summary["first_color_conflict_film_seconds"]) - 127.6) < 1e-6,
            "First conflict time changed")
    require(gate_summary.get("any_identity_reassignment") is False,
            "Original gate summary was unexpectedly changed")
    require(gate_summary.get("source_sha256", {}).get(str(TRACKS)) == tracking_hash,
            "Gate was generated from different tracking source")

    note = NOTE.read_text(encoding="utf-8")
    require("HCD #96" in note and "HUMAN_VERIFIED" in note,
            "Original researcher verification note missing required anchor claim")
    for fid in ANCHOR_SOURCE_FRAMES:
        require(str(fid) in note, f"Verification note does not mention frame {fid}")

    players = [r for r in read_csv(ROSTER)
               if r["research_game_id"] == "G06"
               and r["team_id"] == TARGET_TEAM_ID
               and r["player_jersey"].strip() == TARGET_JERSEY
               and r["dressed"].strip().upper() == "TRUE"]
    require(len(players) == 1, "G06 HCD #96 is not a unique dressed roster entry")
    target_player_id = players[0]["player_id"].strip()
    require(target_player_id == "154648", "HCD #96 SIHF ID differs from verified roster")

    track_rows = [r for r in read_csv(TRACKS)
                  if r.get("game") == "G06" and r.get("period") in ("1", "P1")
                  and r.get("track_uid") == TRACK]
    require(len(track_rows) == 153, f"Expected 153 observed rows, found {len(track_rows)}")
    track_by_sample = {}
    for r in track_rows:
        idx = int(r["sample_frame_index"])
        require(idx not in track_by_sample, f"Duplicate target track observation sample {idx}")
        require(abs(int(r["source_frame_index"]) / SOURCE_FPS -
                    float(r["source_video_time_seconds"])) < 0.05,
                f"Inconsistent source frame / video time at sample {idx}")
        track_by_sample[idx] = r
    require({int(r["source_frame_index"]) for r in track_rows}.issuperset(ANCHOR_SOURCE_FRAMES),
            "One or more verified anchor frames are absent from the track")

    gates = read_csv(GATE)
    require(len(gates) == 41, f"Expected 41 gate timestamps; found {len(gates)}")
    gate_by_sample = {}
    for row in gates:
        idx = int(row["sample_frame_index"])
        require(idx not in gate_by_sample, f"Duplicate color-gate sample {idx}")
        require(row["original_track_uid"] == TRACK, "Foreign track in gate decisions")
        require(abs(float(row["source_video_time_seconds"]) - (122 + idx / 10)) < 0.001,
                "Source time and sample index disagree")
        require((row["baseline_observed"].strip().lower() == "true") == (idx in track_by_sample),
                f"Gate presence disagrees with original tracking at sample {idx}")
        gate_by_sample[idx] = row
    require(set(gate_by_sample) == set(range(40, 81)), "Color-gate window changed")
    require(sum(g["state"] == "CONFLICT" for g in gates) == 25,
            "Expected 25 conflict/hold decisions")
    require(sum(g["decision"] == "COLOR_CONFLICT_HOLD" for g in gates) == 1,
            "Expected exactly one first color conflict trigger")
    require(sum(g["baseline_observed"].strip().lower() == "false" for g in gates) == 3,
            "Expected three missing target observations within gate window")

    intervals = read_csv(LINEUPS)
    require(len(intervals) == 24, "G06 on-ice oracle interval count changed")

    def on_ice_oracle(video_sec):
        elapsed = video_sec - 3.0  # ONLY first live segment, before first whistle
        if elapsed < 0 or elapsed >= 151:
            return "NOT_CLOCK_ALIGNED"
        found = [row for row in intervals
                 if int(row["start_elapsed_sec"]) <= elapsed < int(row["end_elapsed_sec"])]
        require(len(found) == 1, f"Manual interval ambiguity at {video_sec}")
        item = found[0]
        if item["status"] != "candidate_5v5_from_manual_log":
            return "UNKNOWN_MANUAL_INTERVAL"
        skater_numbers = (item["HCD_forward_jerseys"] + " " + item["HCD_defense_jerseys"]).split()
        return "ON_ICE_MANUAL_ORACLE" if "#96" in skater_numbers else "OFF_ICE_MANUAL_ORACLE"

    rows = []
    for idx in sorted(set(track_by_sample) | set(gate_by_sample)):
        observation = track_by_sample.get(idx)
        gate = gate_by_sample.get(idx)
        t = float(observation["source_video_time_seconds"]) if observation else float(gate["source_video_time_seconds"])
        source_frame = int(observation["source_frame_index"]) if observation else round(t * SOURCE_FPS)
        is_anchor = source_frame in ANCHOR_SOURCE_FRAMES
        held = bool(gate and gate["state"] == "CONFLICT")
        if is_anchor:
            status, player_id = "HUMAN_VERIFIED", target_player_id
            visibility = "VISIBLE_VERIFIED_IN_TRACK_BOX"
            evidence = str(NOTE)
        elif held:
            status, player_id = "IDENTITY_HELD_UNASSIGNED", ""
            visibility = "UNKNOWN_FOR_HCD96"
            evidence = str(GATE)
        else:
            status, player_id = "UNASSIGNED", ""
            visibility = "UNKNOWN_FOR_HCD96"
            evidence = ""
        rows.append({
            "game": "G06", "period": "1", "track_namespace": "T10",
            "track_uid": TRACK,
            "sample_frame_index": idx,
            "source_frame_index": source_frame,
            "source_video_time_seconds": f"{t:.3f}",
            "raw_detection_observed": "YES" if observation else "NO",
            "raw_detector_class": observation["detector_class"] if observation else "",
            "raw_detector_confidence": observation["confidence"] if observation else "",
            "raw_bbox_x1": observation["x1"] if observation else "",
            "raw_bbox_y1": observation["y1"] if observation else "",
            "raw_bbox_x2": observation["x2"] if observation else "",
            "raw_bbox_y2": observation["y2"] if observation else "",
            "verified_sihf_player_id": player_id,
            "verified_team": "HCD" if player_id else "",
            "verified_jersey_number": TARGET_JERSEY if player_id else "",
            "identity_status": status,
            "identity_evidence_path": evidence,
            "color_gate_state": gate["state"] if gate else "",
            "color_gate_decision": gate["decision"] if gate else "",
            "camera_visibility_of_hcd96": visibility,
            "on_ice_status_of_hcd96": on_ice_oracle(t),
            "on_ice_status_source": str(LINEUPS),
            "on_ice_status_is_oracle": "YES",
        })

    counts = Counter(r["identity_status"] for r in rows)
    require(len(rows) == 156, f"Expected 156 registry rows (153 detections + 3 gaps), found {len(rows)}")
    require(counts["HUMAN_VERIFIED"] == 5, "Five verified anchor rows not preserved")
    require(counts["IDENTITY_HELD_UNASSIGNED"] == 25, "Conflict HOLD rows do not match")
    require(sum(r["raw_detection_observed"] == "NO" for r in rows) == 3,
            "Expected exactly three missing target rows")
    require(all(r["verified_sihf_player_id"] == "" for r in rows
                if r["identity_status"] != "HUMAN_VERIFIED"),
            "A permanent identity was assigned outside verified anchors")
    require(all(r["on_ice_status_of_hcd96"] == "ON_ICE_MANUAL_ORACLE" for r in rows),
            "Manual G06 lineup did not place HCD #96 on ice throughout this test")
    summary = {
        "experiment": "G06_T10_0005_time_aware_identity_observations_v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "G06 P1 T10:0005 only; source video 122-137.7 seconds",
        "target_player": {"team": "HCD", "jersey": 96,
                          "sihf_id": target_player_id},
        "rows_total": len(rows),
        "raw_observed_rows": 153,
        "missing_observations_in_gate_window": 3,
        "verified_anchor_frames": list(ANCHOR_SOURCE_FRAMES),
        "identity_status_counts": dict(counts),
        "first_conflict_video_seconds": 127.6,
        "identity_reassignments": 0,
        "note": "HUMAN_VERIFIED is limited to five anchors. Gate HOLD prevents any propagation. "
                "Manual on-ice oracle is independent context, NOT predicted by camera visibility. "
                "No #96 reacquisition or post-collision #77 identity is asserted.",
        "input_sha256": {str(p): sha256(p) for p in paths},
        "output_csv_path": str(OUTPUT),
        "original_data_modified": False,
        "g07_opened": False,
    }
    return rows, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "run"))
    args = parser.parse_args()
    rows, summary = build()
    print("G06 T10:0005 — TIME-AWARE IDENTITY REGISTRY V1")
    print("=" * 66)
    print("Original observed track boxes: 153")
    print("Missing observations preserved: 3")
    print("Verified HCD #96 anchor frames: 5")
    print("Held identity observations (including gaps): 25")
    print("Other observations: 126")
    print("Manual-on-ice oracle: #96 on ice for every scoped timestamp")
    print("Verified SIHF assignment anywhere outside anchors: NO")
    print("Identity reassigned: NO")
    if args.action == "preflight":
        print("STATUS: PASS — no files created; G07 untouched")
        print("Future CSV:", OUTPUT)
        return
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    # Both paths were confirmed absent by build(); use exclusive write mode.
    with OUTPUT.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary["output_csv_sha256"] = sha256(OUTPUT)
    with SUMMARY.open("x", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
        handle.write("\n")
    print("STATUS: PASS — versioned registry created")
    print("CSV:", OUTPUT)
    print("Summary:", SUMMARY)
    print("Original data/model/FiftyOne unchanged. G07 untouched.")


if __name__ == "__main__":
    main()
