#!/usr/bin/env python3
"""G06 Exp04 jersey-number diagnostic: frozen hockey PARSeq on five reviewed boxes.

Read-only preflight:
  python scripts/reid/g06_exp04_hockey_parseq_five_boxes_v1.py preflight

Bounded inference; output in a NEW exclusive local_artifacts directory:
  python -u scripts/reid/g06_exp04_hockey_parseq_five_boxes_v1.py run

Uses the unchanged, safely loaded Koshkina/Elder hockey-fine-tuned PARSeq
checkpoint and original G04 inference code. Uses the same five cached G06 P1
player detections and 4% player-box padding as Experiment 04 frozen Re-ID.
Pillow JPEG decoding may differ slightly from the earlier OpenCV input.\nThe results are exploratory: labels for four of five probes are human reports,
only one is an independently verified anchor, and this is an oracle-informed
three-person shortlist. No auto jersey-region localization, no calibration,
no proposed end-to-end fusion accuracy. No retraining, no G07 image opening,
no changing source crops or original results.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.reid import g06_exp04_three_hcd_visual_v1 as earlier

ORIGINAL_LOADER = (
    Path.home()
    / "Downloads/G04_hockey_parseq_easy70_device_fix_v1_7/hockey_parseq_easy70_v1_7.py"
)
OUTPUT = ROOT / "local_artifacts/reid/G06_Exp04_hockey_parseq_five_boxes_v1"
ARCHIVED_REID_SUMMARY = (
    ROOT / "research/reid/archives/G06_Exp04_three_HCD_frozen_visual_v1/run_summary.json"
)

EXPECTED_TRACK_SHA256 = "ab611e8fd4c5d6a847767a9e1d174e7ff10c0eaebaecae97a7bd899a59713795"
EXPECTED_REID_SUMMARY_SHA256 = "d2e377241947d8c5cc4e3d1d629d916ba03aed02520f2d8045becec6c17402c3"
EXPECTED_HOCKEY_ORIGINAL_SHA256 = "5a31899866c092ff26b245898d1fb16ecaabcd091afaadeb6a9c056ca6c846e3"
EXPECTED_HOCKEY_INFERENCE_SHA256 = "dcdf2c4286b53e549dc79d5eea256f9676fde77c7594c9829984141f5c32d852"
EXPECTED_ROIS = {
    "upper_back": (0.07, 0.12, 0.93, 0.57),
    "center_torso": (0.15, 0.20, 0.85, 0.68),
    "broad_torso": (0.05, 0.09, 0.95, 0.75),
}
# Frozen three-identity shortlist is independent of the per-probe review labels.
CANDIDATE_NUMBERS = {num for num, name in earlier.PLAYERS.values()}


def require(test, message):
    if not test:
        raise SystemExit("STOP: " + message)


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for part in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def original_ocr_module():
    require(ORIGINAL_LOADER.is_file(), "Original G04 PARSeq loader missing: " + str(ORIGINAL_LOADER))
    spec = importlib.util.spec_from_file_location(
        "nhl_frozen_original_g04_hockey_parseq_v17", ORIGINAL_LOADER
    )
    require(spec is not None and spec.loader is not None, "Cannot inspect original PARSeq loader")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for key in (
        "MODEL", "RESEARCH", "PREPARED_CKPT", "PREPARED_MANIFEST",
        "get_model", "roi", "ROIS", "EXPECTED_CHECKPOINT_SHA256",
    ):
        require(hasattr(module, key), "Original PARSeq loader interface changed: " + key)
    require(module.ROIS == EXPECTED_ROIS, "Original G04 ROI coordinates changed")
    require(module.EXPECTED_CHECKPOINT_SHA256 == EXPECTED_HOCKEY_ORIGINAL_SHA256,
            "Original hockey checkpoint pin changed")
    return module


def source_review():
    require(Path.cwd().resolve() == ROOT, "Run from repository root")
    require(not OUTPUT.exists(), "Output already exists; no overwrite: " + str(OUTPUT))
    require(sha256(ARCHIVED_REID_SUMMARY) == EXPECTED_REID_SUMMARY_SHA256,
            "Archived frozen visual experiment summary changed")
    require(sha256(earlier.TRACKS) == EXPECTED_TRACK_SHA256,
            "G06 cached player boxes changed since visual experiment")
    require(earlier.FRAMES.is_dir(), "Source G06 10-FPS frames missing")
    with earlier.TRACKS.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    by_key = {}
    for r in rows:
        if r.get("detector_class") == "player":
            by_key.setdefault((r["track_uid"], int(r["source_frame_index"])), []).append(r)

    reviewed = []
    for frame, uid, reviewer_pid, status in earlier.CASES:
        matches = by_key.get((uid, frame), [])
        require(len(matches) == 1, f"Unexpected G06 box count for {uid} frame {frame}")
        row = matches[0]
        sample_index = (frame - 3660) // 3
        require(3660 + 3 * sample_index == frame and 0 <= sample_index < 320,
                "Frame outside verified source mapping")
        require(int(row["sample_frame_index"]) == sample_index,
                "Cached 10-FPS index mismatch")
        require(abs(float(row["source_video_time_seconds"]) -
                    (122 + sample_index / 10)) < 1e-4,
                "Cached video timestamp mismatch")
        filename = f"frame_{sample_index:06d}.jpg"
        require(row["image_filename"] == filename, "Cached frame file mismatch")
        frame_path = earlier.FRAMES / filename
        require(frame_path.is_file(), "Missing source G06 JPEG: " + str(frame_path))
        require(float(row["x2"]) > float(row["x1"]) and
                float(row["y2"]) > float(row["y1"]), "Invalid player box")
        reviewed.append({
            "frame": frame, "track": uid, "reviewer_pid": reviewer_pid,
            "review_status": status, "box": row, "image": frame_path,
            "frame_sha256": sha256(frame_path),
            "video_sec": float(row["source_video_time_seconds"]),
        })
    require(len(reviewed) == 5 and
            sum(r["review_status"] == "verified_anchor" for r in reviewed) == 1,
            "Expected five reviewed cases and one independently verified anchor")
    return reviewed


def preflight():
    reviewed = source_review()
    ocr = original_ocr_module()
    for path, expected, description in (
        (ocr.MODEL, EXPECTED_HOCKEY_ORIGINAL_SHA256, "Original hockey PARSeq"),
        (ocr.PREPARED_CKPT, EXPECTED_HOCKEY_INFERENCE_SHA256, "Safe inference-only PARSeq"),
    ):
        require(Path(path).is_file(), "Missing " + description + ": " + str(path))
        require(sha256(path) == expected, description + " SHA-256 mismatch")
    require(Path(ocr.PREPARED_MANIFEST).is_file(),
            "Safe checkpoint provenance manifest missing")
    manifest = json.loads(Path(ocr.PREPARED_MANIFEST).read_text(encoding="utf-8"))
    require(manifest.get("original_checkpoint_sha256") ==
            EXPECTED_HOCKEY_ORIGINAL_SHA256, "Original checkpoint provenance mismatch")
    require(manifest.get("converted_checkpoint_sha256") ==
            EXPECTED_HOCKEY_INFERENCE_SHA256, "Converted checkpoint provenance mismatch")
    require((Path(ocr.RESEARCH) / "str/parseq/strhub/models/parseq/system.py").is_file(),
            "Original Koshkina/Elder PARSeq source code missing")
    print("EXP04 HOCKEY PARSEQ FIVE-BOXES — READ-ONLY PREFLIGHT", flush=True)
    print("G06 reviewed source boxes: 5; source images: 5; timestamps and track SHA-256 PASS")
    print("Frozen hockey checkpoint + inference-only checkpoint: SHA-256 PASS")
    print("Original 3 G04 torso ROIs and original inference loader unchanged")
    print("Candidate jersey shortlist: " + ", ".join(sorted(CANDIDATE_NUMBERS)))
    print("Only the #96 frame 3810 label is independently verified; 4 other reviews exploratory")
    print("G07 image files accessed: NONE")
    print("Exclusive output available:", OUTPUT)
    return reviewed, ocr


def crop_player(frame_image, box):
    # Use Pillow, already available in the isolated PARSeq environment.
    # Preserve exactly the prior Exp04 4%-padded *box coordinates*. JPEG
    # decoders can differ slightly in RGB pixels; this is an exploratory OCR
    # pilot and not a claim of pixel-identical OpenCV/Pillow input.
    from PIL import Image

    with Image.open(frame_image) as im:
        frame = im.convert("RGB")
    w, h = frame.size
    x1, y1, x2, y2 = (float(box[k]) for k in ("x1", "y1", "x2", "y2"))
    pad = 0.04 * max(y2 - y1, x2 - x1)
    left, top = max(0, int(x1 - pad)), max(0, int(y1 - pad))
    right, bottom = min(w, int(x2 + pad)), min(h, int(y2 + pad))
    require(right - left >= 12 and bottom - top >= 15,
            "Reviewed player crop too small for original experiment")
    return frame.crop((left, top, right, bottom)), (left, top, right, bottom)


def write_exclusive_csv(path, rows):
    require(bool(rows), "Refusing to write empty data: " + path.name)
    with path.open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run():
    reviewed, ocr = preflight()
    # This is exactly the original strict, weights_only=True, CPU eval loader;
    # do not call the G04 70-image perform/preflight (G04 output exists).
    model, transform, torch, model_code = ocr.get_model(
        argparse.Namespace(checkpoint=ocr.MODEL, research=ocr.RESEARCH)
    )
    print("Frozen PARSeq loaded; scoring 5 selected G06 boxes x 3 torso regions on CPU",
          flush=True)
    roi_rows, probe_rows = [], []
    for rec in reviewed:
        crop, crop_box = crop_player(rec["image"], rec["box"])
        options = []
        for roi_name, fractions in EXPECTED_ROIS.items():
            view, coords = ocr.roi(crop, fractions)
            with torch.inference_mode():
                logits = model(transform(view).unsqueeze(0))
                decoded, probs = model.tokenizer.decode(logits.softmax(-1))
            raw = decoded[0].strip()
            probability = probs[0]
            confidence = float(
                probability.clamp(min=1e-8).log().mean().exp().item()
            ) if len(probability) else 0.0
            valid = raw if re.fullmatch(r"\d{1,2}", raw) else ""
            option = {
                "source_frame": rec["frame"], "track_uid": rec["track"],
                "video_second": f'{rec["video_sec"]:.1f}',
                "roi_variant": roi_name,
                "raw_decoding": raw, "digit_prediction": valid,
                "token_probability_geometric_mean": f"{confidence:.6f}",
                "within_three_candidate_shortlist": str(valid in CANDIDATE_NUMBERS).upper(),
                "roi_x1": coords[0], "roi_y1": coords[1],
                "roi_x2": coords[2], "roi_y2": coords[3],
                "crop_left": crop_box[0], "crop_top": crop_box[1],
                "crop_right": crop_box[2], "crop_bottom": crop_box[3],
                "source_frame_sha256": rec["frame_sha256"],
            }
            options.append(option)
            roi_rows.append(option)
        valid_options = [r for r in options if r["digit_prediction"]]
        best = max(
            valid_options,
            key=lambda r: float(r["token_probability_geometric_mean"])
        ) if valid_options else None
        # Diagnostic agreement only: this is NOT a deployable trust policy.
        frequency = {x["digit_prediction"]: sum(
            r["digit_prediction"] == x["digit_prediction"] for r in valid_options
        ) for x in valid_options}
        consensus = [num for num, count in frequency.items() if count >= 2]
        candidate_agreement = sorted(num for num in consensus if num in CANDIDATE_NUMBERS)
        probe = {
            "source_frame": rec["frame"], "track_uid": rec["track"],
            "video_second": f'{rec["video_sec"]:.1f}',
            "best_of_three_number": best["digit_prediction"] if best else "",
            "best_of_three_roi": best["roi_variant"] if best else "",
            "best_of_three_confidence": best["token_probability_geometric_mean"] if best else "",
            "best_number_in_three_candidate_shortlist":
                str(bool(best and best["digit_prediction"] in CANDIDATE_NUMBERS)).upper(),
            "two_roi_consensus_digits": ";".join(sorted(consensus)),
            "two_roi_consensus_shortlist_digits": ";".join(candidate_agreement),
            "no_valid_digit_prediction": str(not valid_options).upper(),
            "source_frame_sha256": rec["frame_sha256"],
        }
        probe_rows.append(probe)
        print(
            f'  frame {rec["frame"]} {rec["track"]}: '
            + ", ".join(
                f'{r["roi_variant"]}={r["digit_prediction"] or "UNKNOWN"}'
                f' ({r["token_probability_geometric_mean"]})'
                for r in options
            )
            + f'; best={probe["best_of_three_number"] or "UNKNOWN"}',
            flush=True,
        )

    # Scoring evidence attached ONLY AFTER the predictions above are computed.
    comparisons = []
    for rec, prediction in zip(reviewed, probe_rows):
        expected = earlier.PLAYERS[rec["reviewer_pid"]][0]
        best = prediction["best_of_three_number"]
        comparisons.append({
            "source_frame": rec["frame"], "track_uid": rec["track"],
            "reviewer_sihf_id": rec["reviewer_pid"],
            "reviewer_jersey_number": expected,
            "reviewer_evidence_status": rec["review_status"],
            "best_of_three_number": best,
            "exact_best_matches_review": str(best == expected).upper(),
            "two_roi_consensus_contains_review": str(
                expected in prediction["two_roi_consensus_shortlist_digits"].split(";")
            ).upper(),
            "diagnostic_only_not_identity_verification": "TRUE",
        })
    require(len(roi_rows) == 15 and len(probe_rows) == len(comparisons) == 5,
            "Unexpected source / output cardinality")
    # No source data or previous run is changed; do not re-run after output exists.
    OUTPUT.mkdir(parents=True, exist_ok=False)
    write_exclusive_csv(OUTPUT / "per_roi_predictions.csv", roi_rows)
    write_exclusive_csv(OUTPUT / "per_probe_predictions.csv", probe_rows)
    write_exclusive_csv(OUTPUT / "exploratory_human_comparison.csv", comparisons)
    summary = {
        "experiment": "G06_Exp04_hockey_parseq_five_boxes_v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "exploratory_frozen_jersey_ocr_of_five_preselected_G06_boxes",
        "original_g04_inference_code": str(ORIGINAL_LOADER),
        "original_g04_inference_code_sha256": sha256(ORIGINAL_LOADER),
        "original_model_code": str(model_code),
        "original_checkpoint_sha256": EXPECTED_HOCKEY_ORIGINAL_SHA256,
        "inference_checkpoint_sha256": EXPECTED_HOCKEY_INFERENCE_SHA256,
        "source_track_csv_sha256": EXPECTED_TRACK_SHA256,
        "source_frozen_visual_summary_sha256": EXPECTED_REID_SUMMARY_SHA256,
        "source_frames_sha256": {
            str(r["frame"]): r["frame_sha256"] for r in reviewed
        },
        "source_frames": [r["frame"] for r in reviewed],
        "n_player_boxes": 5, "n_roi_decodings": 15,
        "roi_policy": "original_fixed_upper_back_center_torso_broad_torso",
        "best_policy": "highest token-probability geometric mean among valid 1-2 digit strings",
        "candidate_shortlist": sorted(CANDIDATE_NUMBERS),
        "n_best_agree_with_human_reports": sum(
            r["exact_best_matches_review"] == "TRUE" for r in comparisons
        ),
        "n_best_agree_with_verified_anchor": sum(
            r["exact_best_matches_review"] == "TRUE" and
            r["reviewer_evidence_status"] == "verified_anchor"
            for r in comparisons
        ),
        "n_independently_verified_anchors": 1,
        "training_performed": False, "g07_image_files_accessed": False,
        "limitations": [
            "Only five preselected G06 observations, four labels are exploratory",
            "No validated jersey-number localization or legibility classifier",
            "OCR confidence not calibrated; high-confidence readings may be wrong",
            "Three-player identity shortlist known from an oracle-informed review",
            "Raw OCR may hallucinate digits on unreadable player regions",
            "No model fusion, no automatic track reconciliation, and no estimated deployment accuracy",
            "G07 image data untouched; no training, no original output overwrites",
        ],
    }
    with (OUTPUT / "run_summary.json").open("x", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
        f.write("\n")
    print("PASS: Saved 15 region predictions and 5 probe comparisons in exclusive output")
    print("Five-box OCR and visual Re-ID have NOT been fused. G07 untouched.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "run"))
    action = parser.parse_args().action
    if action == "preflight":
        preflight()
    else:
        run()


if __name__ == "__main__":
    main()
