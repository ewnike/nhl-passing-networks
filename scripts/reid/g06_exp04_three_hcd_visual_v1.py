#!/usr/bin/env python3
"""G06 Experiment 04: five reviewed skater boxes versus 72 frozen G01-G05 references.

Exploratory, human-selected three-identity shortlist; NOT a blind Re-ID accuracy
estimate or validated hockey-prior fusion. One probe crop per reviewed box.
Replicates the Nov-27 rollout's mean-of-best-three individual gallery cosines,
not centroid matching. Prediction never uses the human review identity label.

Usage (from repository root):
  python scripts/reid/g06_exp04_three_hcd_visual_v1.py preflight
  python -u scripts/reid/g06_exp04_three_hcd_visual_v1.py run

No retraining, no new detector/tracker execution, no G07 image access, and no
changes to originals. Run writes a NEW exclusive directory; no overwrites.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.reid import reid_pk_batchhard_v2 as v2
SPLITS = ROOT / "local_artifacts/reid/triplet_baseline_v1"
CHECKPOINT = ROOT / "local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt"
TRACKS = ROOT / "local_artifacts/reid/G06_P1_cached_player_tracklets_v1/track_observations.csv"
FRAMES = ROOT / "local_artifacts/possession_probe_G06_P1_puck_10fps_v1/frames"
ARCHIVE = Path.home() / "Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1"
BASELINE = ROOT / "scripts/reid/reid_triplet_baseline_v1.py"
SEED = ROOT / "research/reid/archives/G06_blind_identity_rollout_v1/inputs/seed_0202.json"
OUT = ROOT / "local_artifacts/reid/G06_Exp04_three_HCD_frozen_visual_v1"

EXPECTED_CK = "e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809"
EXPECTED_ARCHIVE = "c4760bcd303208cfa8f254fc629c14c0208db2f8be597393110a902b48ee24d8"

PLAYERS = {
    "316457": ("21", "Julian Parree"),
    "312365": ("36", "Simon Knak"),
    "154648": ("96", "Chris Egli"),
}
# Labels are for POST-PREDICTION evaluation only; they do not influence scoring.
CASES = (
    (3810, "T10:0005", "154648", "verified_anchor"),
    (3828, "T10:0004", "316457", "human_reported_single_frame"),
    (3855, "T10:0053", "312365", "human_reported_single_frame"),
    (3861, "T10:0059", "154648", "human_reported_reacquisition_candidate"),
    (3891, "T10:0070", "312365", "human_reported_single_frame"),
)


def require(condition, why):
    if not condition:
        raise RuntimeError("STOP: " + why)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for part in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def mean_top3(seq):
    values = sorted((float(x) for x in seq), reverse=True)
    require(bool(values), "Empty player reference similarities")
    return sum(values[:3]) / min(3, len(values))


def write_csv_exclusive(path, rows, columns):
    with path.open("x", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def preflight():
    require(Path.cwd().resolve() == ROOT, "Run from repository root")
    require(not OUT.exists(), "Output already exists; will not overwrite: " + str(OUT))
    for path in (CHECKPOINT, TRACKS, BASELINE, SEED):
        require(path.is_file(), "Missing prerequisite: " + str(path))
    require(FRAMES.is_dir(), "Missing G06 10-FPS frame directory")
    require(ARCHIVE.is_dir(), "Missing protected source-crop archive")
    require(sha(CHECKPOINT) == EXPECTED_CK, "Frozen checkpoint SHA-256 mismatch")

    # This loader verifies the frozen archive and split metadata. It reads
    # test.csv metadata ONLY; it does NOT open G07 image files.
    args = argparse.Namespace(baseline=BASELINE, splits=SPLITS, archive=ARCHIVE)
    splits, summary, base = v2.load_inputs(args)
    require(summary["archive_manifest_sha256"] == EXPECTED_ARCHIVE,
            "Protected reference archive manifest changed")
    require(set(r["game_id"] for r in splits["train"]) ==
            {"G01", "G02", "G03", "G04", "G05"}, "Train contains non-training games")
    require(set(r["game_id"] for r in splits["val"]) == {"G06"},
            "Validation split is not G06")
    gallery = base.gallery_rows(splits["train"], cap=24)
    selected = [r for r in gallery if r["sihf_player_id"] in PLAYERS]
    counts = Counter(r["sihf_player_id"] for r in selected)
    require(all(counts[pid] == 24 for pid in PLAYERS) and len(selected) == 72,
            "Expected 24 distinct gallery rows for each of three HCD players")
    for r in selected:
        require(r["game_id"] in {"G01", "G02", "G03", "G04", "G05"},
                "G06/G07 crop in gallery!")
        path = (ARCHIVE / r["crop_file"]).resolve()
        require(path.is_relative_to(ARCHIVE.resolve()) and path.is_file(),
                "Missing or unsafe reference crop path")
        if r.get("sha256"):
            require(sha(path) == r["sha256"], "Reference image hash mismatch: " + str(path))

    seed = json.loads(SEED.read_text(encoding="utf-8"))
    require(set(["21", "36", "96"]).issubset(set(seed["HCD"])),
            "Expected all three HCD identities present in frozen 02:02 seed")
    with TRACKS.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    by_key = {}
    for r in rows:
        if r.get("detector_class") != "player":
            continue
        k = (r["track_uid"], int(r["source_frame_index"]))
        by_key.setdefault(k, []).append(r)
    review = []
    for frame, uid, human_pid, status in CASES:
        matches = by_key.get((uid, frame), [])
        require(len(matches) == 1, f"Expected exactly one detection: {uid} frame {frame}")
        row = matches[0]
        fi = (frame - 3660) // 3
        require(3660 + 3 * fi == frame and 0 <= fi < 320,
                "Source frame not on the verified 10-FPS grid")
        require(int(row["sample_frame_index"]) == fi and
                abs(float(row["source_video_time_seconds"]) - (122 + fi / 10)) < 1e-4,
                "Cached track time does not match source frame")
        require(row["image_filename"] == f"frame_{fi:06d}.jpg",
                "Cached source image name mismatch")
        img = FRAMES / f"frame_{fi:06d}.jpg"
        require(img.is_file(), "Missing G06 frame " + str(img))
        require(float(row["x2"]) > float(row["x1"]) and
                float(row["y2"]) > float(row["y1"]), "Invalid bounding box")
        review.append(dict(frame=frame, track=uid, human_pid=human_pid,
                           human_status=status, row=row, frame_image=img))
    require(abs(mean_top3([0.1, 0.3, 0.2, 0.4]) - 0.3) < 1e-12,
            "Top-three scoring self-test failed")
    print("EXP04 THREE-HCD FROZEN VISUAL — READ-ONLY PREFLIGHT")
    print("Checkpoint SHA-256: PASS")
    print("G01–G05 reference crops: 72; SHA-256 verified")
    print("G06 reviewed detections: 5; source images: 5; source 10-FPS mapping PASS")
    print("HCD #21/#36/#96 share initial seed; line/color cues cannot rerank these three")
    print("G07 image files accessed: NONE")
    print("Output available:", OUT)
    return splits, summary, base, selected, review


def run():
    splits, summary, base, selected, review = preflight()
    import cv2
    import torch
    from PIL import Image

    t, nn, F, Dataset, DataLoader, models, transforms = v2.tensor_components()
    checkpoint = t.load(CHECKPOINT, map_location="cpu", weights_only=True)
    require(checkpoint["archive_manifest_sha256"] == summary["archive_manifest_sha256"]
            and checkpoint["split_sha256"] == summary["split_sha256"],
            "Checkpoint provenance does not match frozen split")
    ids = sorted({r["sihf_player_id"] for r in splits["train"]})
    require(ids == checkpoint["train_player_ids"], "Train identity indexing changed")
    require(int(checkpoint["gallery_cap"]) == 24, "Unexpected frozen gallery cap")
    model = v2.make_reid_model(nn, F, models, len(ids), pretrained=False)
    model.load_state_dict(checkpoint["model_state_dict"], strict=True)
    device = v2.device_for(t)
    model = model.to(device).eval()
    transform = v2.transforms_for(transforms, train=False)

    class Embedder(nn.Module):
        def __init__(self, net):
            super().__init__()
            self.net = net
        def forward(self, x):
            return self.net(x)[0]

    print("Computing 72 reference and 5 probe embeddings on", device, flush=True)
    with t.inference_mode():
        ref_vectors = base.embeddings_for_rows(
            selected, ARCHIVE, Embedder(model), t, DataLoader, Dataset,
            transform, device)
        ref_vectors = F.normalize(ref_vectors.float().to(device), p=2, dim=1)
        probe_vectors = []
        for rec in review:
            image = cv2.imread(str(rec["frame_image"]))
            require(image is not None, "G06 frame unreadable: " + str(rec["frame_image"]))
            h, w = image.shape[:2]
            r = rec["row"]
            x1, y1, x2, y2 = (float(r[k]) for k in ("x1", "y1", "x2", "y2"))
            pad = .04 * max(y2 - y1, x2 - x1)
            left, top = max(0, int(x1 - pad)), max(0, int(y1 - pad))
            right, bottom = min(w, int(x2 + pad)), min(h, int(y2 + pad))
            require(right - left >= 12 and bottom - top >= 15,
                    "Probe crop too small: " + rec["track"])
            crop = Image.fromarray(cv2.cvtColor(
                image[top:bottom, left:right], cv2.COLOR_BGR2RGB))
            probe_vectors.append(transform(crop))
        probe_embeddings = model(t.stack(probe_vectors).to(device))[0]
        probe_embeddings = F.normalize(probe_embeddings.float(), p=2, dim=1)
        similarities = (probe_embeddings @ ref_vectors.T).cpu().tolist()

    full_rows, rank_rows, case_rows = [], [], []
    for i, (rec, sim_row) in enumerate(zip(review, similarities)):
        per_player = {}
        for pid in PLAYERS:
            indices = [j for j, ref in enumerate(selected) if ref["sihf_player_id"] == pid]
            per_player[pid] = mean_top3(sim_row[j] for j in indices)
        ranks = sorted(PLAYERS, key=lambda pid: (-per_player[pid], pid))
        truth = rec["human_pid"]
        for j, ref in enumerate(selected):
            full_rows.append(dict(probe_source_frame=rec["frame"],
                probe_track_uid=rec["track"], reference_sihf_id=ref["sihf_player_id"],
                reference_game=ref["game_id"], reference_detection_id=ref["detection_id"],
                reference_crop_file=ref["crop_file"], cosine_similarity=f"{sim_row[j]:.9f}"))
        for rank, pid in enumerate(ranks, start=1):
            rank_rows.append(dict(probe_source_frame=rec["frame"],
                probe_track_uid=rec["track"], proposed_rank=rank,
                candidate_sihf_id=pid, candidate_jersey=PLAYERS[pid][0],
                visual_mean_of_top3=f"{per_player[pid]:.9f}"))
        case_rows.append(dict(probe_source_frame=rec["frame"],
            probe_track_uid=rec["track"], reviewer_sihf_id=truth,
            reviewer_evidence_status=rec["human_status"],
            visual_top1_sihf_id=ranks[0], reviewed_identity_rank=ranks.index(truth) + 1,
            visual_top1_agrees_with_review=str(ranks[0] == truth).upper()))
        print(f"frame {rec['frame']} {rec['track']} reviewer {PLAYERS[truth][0]} "
              f"({rec['human_status']}) -> visual "
              + ", ".join(f"#{PLAYERS[pid][0]}:{per_player[pid]:.4f}" for pid in ranks),
              flush=True)

    # Predictions are completed in memory before any reviewer labels are scored.
    require(len(full_rows) == 360 and len(rank_rows) == 15 and len(case_rows) == 5,
            "Unexpected scoring output shapes")
    OUT.mkdir(parents=True, exist_ok=False)
    write_csv_exclusive(OUT / "all_360_probe_gallery_cosines.csv", full_rows, list(full_rows[0]))
    write_csv_exclusive(OUT / "three_player_visual_rankings.csv", rank_rows, list(rank_rows[0]))
    write_csv_exclusive(OUT / "exploratory_human_review_comparison.csv",
                        case_rows, list(case_rows[0]))
    report = {
        "experiment": "G06_Exp04_three_HCD_frozen_visual_v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "exploratory_reviewer_selected_three_identity_visual_comparison_only",
        "checkpoint_sha256": sha(CHECKPOINT),
        "reference_archive_manifest_sha256": EXPECTED_ARCHIVE,
        "train_split_sha256": sha(SPLITS / "train.csv"),
        "original_track_csv_sha256": sha(TRACKS),
        "original_seed_sha256": sha(SEED),
        "n_reference_crops": 72, "n_G06_probe_crops": 5,
        "n_saved_cosine_values": 360, "n_rank_rows": 15,
        "scoring": "single G06 probe crop vs each G01-G05 ref; mean top three individual-crop cosine similarities per identity",
        "scores_not_probabilities": True,
        "reviewer_anchor_agreement": sum(
            r["visual_top1_agrees_with_review"] == "TRUE"
            for r in case_rows if r["reviewer_evidence_status"] == "verified_anchor"),
        "n_verified_anchor": 1,
        "n_other_reviewed_probes": 4,
        "g07_image_files_accessed": False,
        "limitations": [
            "Human-selected three-player shortlist, not blind 38-player evaluation",
            "Only one previously inspected independently verified anchor",
            "Other four human single-frame labels are exploratory, not continuity-certified",
            "The #96 candidate at 128.7s is not an established automatic track stitch",
            "Three players share the seed line and are all HCD; seed, color and line-presence priors cannot separate them",
            "This study does NOT test shift-aware fusion or automatic substitution detection",
            "Full gallery and probe similarity arrays from Nov 27 were not previously persisted",
            "No model retraining, detector/tracker inference, or modification of historical outputs",
        ],
    }
    with (OUT / "run_summary.json").open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print("PASS: 360 cosine values and 15 candidate ranks saved to new versioned folder")
    print("EXP04 fusion improvement: NOT TESTED. G07 untouched.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("preflight", "run"))
    args = p.parse_args()
    if args.action == "preflight":
        preflight()
    else:
        run()


if __name__ == "__main__":
    main()
