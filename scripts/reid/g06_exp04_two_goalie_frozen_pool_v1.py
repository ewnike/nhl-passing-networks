#!/usr/bin/env python3
"""G06 V2 frozen goalkeeper identity test: full 45 candidates vs 2 actual goalies.

Use one unchanged gallery/embedding/scoring method; only the eligible
identities differ. Human SIHF labels select the *evaluation set* (not model
predictions). This is an ORACLE two-candidate test, not automatic detection of
who is on ice, and not an estimate of end-to-end deployed goalie recognition.

From the repository root, NHL-FiftyOne-3.12:
  python scripts/reid/g06_exp04_two_goalie_frozen_pool_v1.py preflight
  python -u scripts/reid/g06_exp04_two_goalie_frozen_pool_v1.py run

No retraining, no detector rerun, no original output edits, no G07 images.
Run creates a NEW exclusive directory with raw candidate scores and metrics.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.reid import reid_pk_batchhard_v2 as v2

CHECKPOINT = ROOT / "local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt"
SPLITS = ROOT / "local_artifacts/reid/triplet_baseline_v1"
BASELINE = ROOT / "scripts/reid/reid_triplet_baseline_v1.py"
ARCHIVE = Path.home() / "Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1"
OUT = ROOT / "local_artifacts/reid/G06_Exp04_two_goalie_frozen_pool_v1"

EXPECTED_CHECKPOINT_SHA256 = "e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809"
EXPECTED_ARCHIVE_MANIFEST_SHA256 = "c4760bcd303208cfa8f254fc629c14c0208db2f8be597393110a902b48ee24d8"
GOALIES = {
    "101791": ("FRI", "20", "Reto Berra", 23),
    "150983": ("HCD", "29", "Sandro Aeschlimann", 15),
}


def require(condition, message):
    if not condition:
        raise SystemExit("STOP: " + str(message))


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_csv_exclusive(path, records):
    require(bool(records), "Refuse empty output " + str(path))
    with path.open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(records)


def preflight():
    require(Path.cwd().resolve() == ROOT, "Run from repository root")
    require(not OUT.exists(), "Output directory already exists; no overwrite: " + str(OUT))
    require(CHECKPOINT.is_file(), "Frozen V2 checkpoint is missing")
    require(sha256(CHECKPOINT) == EXPECTED_CHECKPOINT_SHA256,
            "Frozen V2 checkpoint checksum changed")
    args = argparse.Namespace(baseline=BASELINE, splits=SPLITS, archive=ARCHIVE)
    splits, metadata, base = v2.load_inputs(args)
    require(metadata["archive_manifest_sha256"] == EXPECTED_ARCHIVE_MANIFEST_SHA256,
            "Original archive manifest changed")
    require({r["game_id"] for r in splits["val"]} == {"G06"}, "Validation not G06")
    require({r["game_id"] for r in splits["train"]} ==
            {"G01", "G02", "G03", "G04", "G05"}, "Unexpected training game")
    goalie_probes = [r for r in splits["val"] if r["sihf_player_id"] in GOALIES]
    goalie_counts = Counter(r["sihf_player_id"] for r in goalie_probes)
    require(len(goalie_probes) == 38, "Expected exactly 38 G06 goalie-identity crops")
    for pid, (team, num, name, expected) in GOALIES.items():
        require(goalie_counts[pid] == expected, f"G06 count changed for {name}")
        require(all(r["detection_class"] == "goalie" for r in goalie_probes
                    if r["sihf_player_id"] == pid),
                f"Original G06 detection-class mismatch for {name}")
    train_goalie_misclass = Counter(
        r["sihf_player_id"] for r in splits["train"]
        if r["sihf_player_id"] in GOALIES and r["detection_class"] != "goalie"
    )
    require(train_goalie_misclass == Counter({"101791": 2, "150983": 2}),
            "Known four training class/identity disagreements changed")

    print("G06 EXP04 — FROZEN TWO-GOALIE POOL PREFLIGHT (READ ONLY)", flush=True)
    print("Checkpoint SHA-256: PASS | G01-G05 training only | G06 validation only")
    print("G06 goalie identity probes: 38 (Berra 23, Aeschlimann 15)")
    print("Four original train class mismatches documented, not silently excluded")
    print("Same 45-class V2 image representation and gallery; no new model training")
    print("G07 image files accessed: NONE")
    print("Exclusive output available:", OUT)
    return splits, metadata, base, goalie_probes


def run():
    splits, metadata, base, goalie_probes = preflight()
    torch, nn, F, Dataset, DataLoader, models, transforms = v2.tensor_components()
    checkpoint = torch.load(CHECKPOINT, map_location="cpu", weights_only=True)
    for k in ("archive_manifest_sha256", "split_sha256"):
        require(checkpoint.get(k) == metadata[k], "Checkpoint split provenance mismatch: " + k)
    all_ids = sorted({r["sihf_player_id"] for r in splits["train"]})
    require(len(all_ids) == 45 and all_ids == checkpoint["train_player_ids"],
            "Frozen checkpoint player-ID ordering changed")
    require(set(GOALIES).issubset(all_ids), "A goalie is missing from 45-player gallery")
    cap = int(checkpoint["gallery_cap"])
    require(cap == 24, "Frozen gallery reference cap changed")
    gallery = base.gallery_rows(splits["train"], cap=cap)
    require(len(gallery) == 1045, "Expected frozen gallery size of 1,045 crops")
    reference_counts = Counter(r["sihf_player_id"] for r in gallery)
    require(all(reference_counts[pid] == 24 for pid in GOALIES),
            "One of the goalie reference galleries is incomplete")

    model = v2.make_reid_model(nn, F, models, len(all_ids), pretrained=False)
    model.load_state_dict(checkpoint["model_state_dict"], strict=True)
    device = v2.device_for(torch)
    model = model.to(device).eval()
    transform = v2.transforms_for(transforms, train=False)

    class Embedder(nn.Module):
        def __init__(self, core):
            super().__init__()
            self.core = core
        def forward(self, x):
            return self.core(x)[0]

    print(f"Computing {len(gallery)} frozen gallery and {len(goalie_probes)} goalie probe embeddings on {device}",
          flush=True)
    with torch.inference_mode():
        ref = base.embeddings_for_rows(
            gallery, ARCHIVE, Embedder(model), torch, DataLoader, Dataset, transform, device
        )
        probes = base.embeddings_for_rows(
            goalie_probes, ARCHIVE, Embedder(model), torch, DataLoader, Dataset, transform, device
        )
        ref = F.normalize(ref.float(), p=2, dim=1)
        probes = F.normalize(probes.float(), p=2, dim=1)
        by_pid = defaultdict(list)
        for j, r in enumerate(gallery):
            by_pid[r["sihf_player_id"]].append(j)
        ids = sorted(by_pid)
        centers = torch.stack([
            F.normalize(ref[by_pid[pid]].mean(0), p=2, dim=0) for pid in ids
        ])
        score_matrix = (probes @ centers.T).cpu().tolist()

    all_scores, review_rows = [], []
    totals = Counter()
    full_correct = Counter()
    two_correct = Counter()
    full_preds = Counter()
    two_preds = Counter()
    changes = Counter()
    for probe, scores in zip(goalie_probes, score_matrix):
        truth = probe["sihf_player_id"]
        all_ranks = sorted(range(len(ids)), key=lambda j: (-scores[j], ids[j]))
        two_ranks = sorted((ids.index(pid) for pid in GOALIES),
                           key=lambda j: (-scores[j], ids[j]))
        guess_all, guess_two = ids[all_ranks[0]], ids[two_ranks[0]]
        totals[truth] += 1
        full_correct[truth] += int(guess_all == truth)
        two_correct[truth] += int(guess_two == truth)
        full_preds[(truth, guess_all)] += 1
        two_preds[(truth, guess_two)] += 1
        changes[("all_correct", "two_correct") if guess_all == truth and guess_two == truth
                else ("all_wrong", "two_correct") if guess_two == truth
                else ("all_wrong", "two_wrong")] += 1

        for rank, j in enumerate(all_ranks, start=1):
            all_scores.append({
                "probe_detection_id": probe["detection_id"],
                "probe_sihf_id_for_scoring_only": truth,
                "candidate_sihf_id": ids[j],
                "full_gallery_rank": rank,
                "cosine_to_normalized_centroid": f"{scores[j]:.9f}",
            })
        berra_score = scores[ids.index("101791")]
        aesch_score = scores[ids.index("150983")]
        review_rows.append({
            "probe_detection_id": probe["detection_id"],
            "source_image": probe["source_image"], "source_crop": probe["crop_file"],
            "original_detection_class": probe["detection_class"],
            "true_sihf_id_for_scoring_only": truth,
            "all_45_top1": guess_all, "all_45_correct": str(guess_all == truth).upper(),
            "two_goalie_top1": guess_two, "two_goalie_correct": str(guess_two == truth).upper(),
            "true_id_full_gallery_rank": all_ranks.index(ids.index(truth)) + 1,
            "score_berra": f"{berra_score:.9f}",
            "score_aeschlimann": f"{aesch_score:.9f}",
            "correct_goalie_minus_other_score":
                f"{(berra_score - aesch_score if truth == '101791' else aesch_score - berra_score):.9f}",
        })
        # Don't use original detection class as an identity-pool filter.

    require(len(review_rows) == 38 and len(all_scores) == 38 * 45,
            "Unexpected frozen score counts")
    # Preserve no-op/source provenance before writing new files.
    OUT.mkdir(parents=True, exist_ok=False)
    write_csv_exclusive(OUT / "all_1710_candidate_centroid_scores.csv", all_scores)
    write_csv_exclusive(OUT / "goalie_identity_predictions.csv", review_rows)
    summary = {
        "experiment": "G06_Exp04_two_goalie_frozen_pool_v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "method": "Frozen V2 24-reference normalized centroid cosine; same vectors, two candidate pools",
        "checkpoint_sha256": sha256(CHECKPOINT),
        "archive_manifest_sha256": metadata["archive_manifest_sha256"],
        "train_split_sha256": sha256(SPLITS / "train.csv"),
        "val_split_sha256": sha256(SPLITS / "val.csv"),
        "gallery_crops": len(gallery), "gallery_player_ids": len(ids),
        "g06_goalie_probe_count": len(goalie_probes),
        "counts_by_goalie": dict(totals),
        "full45_top1_correct_by_goalie": dict(full_correct),
        "two_goalie_top1_correct_by_goalie": dict(two_correct),
        "full45_top1_correct_total": sum(full_correct.values()),
        "two_goalie_top1_correct_total": sum(two_correct.values()),
        "full45_confusions": [
            {"actual_id": a, "predicted_id": p, "n": n}
            for (a, p), n in sorted(full_preds.items())
        ],
        "two_goalie_confusions": [
            {"actual_id": a, "predicted_id": p, "n": n}
            for (a, p), n in sorted(two_preds.items())
        ],
        "g07_image_files_accessed": False,
        "limitations": [
            "Oracle restriction to the two known G06 starting goalies; not automatic",
            "Two candidate choice may exploit uniform/team signals, not prove physical recognition",
            "These 38 verified player IDs come from human-reviewed G06 crops",
            "Source goalie class has four known inconsistencies in TRAIN, preserved untouched",
            "Consecutive images of a player are not independent samples",
            "Not a retrained two-goalie model and not a deployed tracking accuracy estimate",
            "The original 45-ID V2 centroid score is different from Nov 27 top-three ref scoring",
            "No original sources/experiments modified; G07 untouched",
        ],
    }
    with (OUT / "summary.json").open("x", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
        f.write("\n")
    print("\nFROZEN V2 GOALIE IDENTITY DIAGNOSTIC (SAME 38 G06 IMAGES)")
    for pid in GOALIES:
        t = totals[pid]
        print(f"  {GOALIES[pid][2]}: 45-ID {full_correct[pid]}/{t}; 2-goalie {two_correct[pid]}/{t}")
    print(f"  TOTAL: 45-ID {sum(full_correct.values())}/38; "
          f"2-goalie {sum(two_correct.values())}/38")
    print("  Two-goalie choice is a MANUAL/ORACLE candidate-pool assumption, not deployment accuracy.")
    print("PASS: Saved 1,710 frozen per-candidate scores, 38 paired predictions, and provenance.")
    print("G07 image files accessed: NONE")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "run"))
    args = parser.parse_args()
    if args.action == "preflight":
        preflight()
    else:
        run()


if __name__ == "__main__":
    main()
