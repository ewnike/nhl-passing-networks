#!/usr/bin/env python3
"""G06 Experiment 04: frozen 45-way Re-ID audit for FRI #22 Christoph Bertschy.

The purpose is to inspect appearance generalization to G06's FRI blue uniform
given G01-G05 grey/black FRI appearances reported by the researcher.
Uses the UNCHANGED V2 normalized 24-reference-centroid scorer; compares:
  A: original 45 training identities (operationally unconstrained baseline)
  B: all FRI training identities (oracle TEAM candidate filter, NOT deployable)

No training, no detector/tracker rerun, no oracle shift events, no G07 JPEGs.
This evaluates the 27 existing human-reviewed G06 VAL crops; the human-verified
G06 track S000:6 from 3-13 sec is separate evidence and is NOT assumed to map
automatically to these 27 crop records. Validation labels are scoring only.

From repo root, in the established NHL-FiftyOne-3.12 Python environment:
  python scripts/reid/g06_exp04_fri22_frozen_gallery_v1.py preflight
  python -u scripts/reid/g06_exp04_fri22_frozen_gallery_v1.py run

Run writes only a NEW, exclusive versioned directory; historical results
and original images are never modified. Scores are cosine values, NOT calibrated
identity probabilities. No improvement claim is possible from this case alone.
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
ARCHIVE = (
    Path.home()
    / "Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1"
)
OUT = ROOT / "local_artifacts/reid/G06_Exp04_FRI22_frozen_centroid_v1"

EXPECTED_MODEL_SHA256 = "e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809"
EXPECTED_ARCHIVE_SHA256 = "c4760bcd303208cfa8f254fc629c14c0208db2f8be597393110a902b48ee24d8"
PLAYER = "150352"
TEAM = "103138"
TRAIN_COUNT = 159
VALIDATION_COUNT = 27
GAMES = ("G01", "G02", "G03", "G04", "G05")


def require(ok, why):
    if not ok:
        raise SystemExit("STOP: " + why)


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def require_verified_image(row):
    rel = Path(row["crop_file"])
    require(not rel.is_absolute() and ".." not in rel.parts,
            "Unsafe source crop path: " + str(rel))
    image = (ARCHIVE / rel).resolve()
    require(image.is_relative_to(ARCHIVE.resolve()) and image.is_file(),
            "Source verified crop not found: " + str(image))
    require(row.get("sha256") and sha256(image) == row["sha256"],
            "Source crop hash changed: " + str(image))


def csv_exclusive(path, rows):
    require(bool(rows), "No output rows to write")
    with path.open("x", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def preflight():
    require(Path.cwd().resolve() == ROOT, "Run from repository root")
    require(not OUT.exists(), "Output exists, refusing overwrite: " + str(OUT))
    require(CHECKPOINT.is_file() and sha256(CHECKPOINT) == EXPECTED_MODEL_SHA256,
            "Frozen model checkpoint missing or SHA-256 differs")
    args = argparse.Namespace(baseline=BASELINE, splits=SPLITS, archive=ARCHIVE)
    splits, summary, base = v2.load_inputs(args)
    require(summary["archive_manifest_sha256"] == EXPECTED_ARCHIVE_SHA256,
            "Immutable source archive provenance changed")
    require({r["game_id"] for r in splits["train"]} == set(GAMES),
            "Train split includes unexpected games")
    require({r["game_id"] for r in splits["val"]} == {"G06"},
            "Validation split must contain G06 only")
    require({r["game_id"] for r in splits["test"]} == {"G07"},
            "Protected G07 test split declaration changed")
    train = [r for r in splits["train"] if r["sihf_player_id"] == PLAYER]
    probes = [r for r in splits["val"] if r["sihf_player_id"] == PLAYER]
    require(len(train) == TRAIN_COUNT and len(probes) == VALIDATION_COUNT,
            "Unexpected FRI #22 train/validation counts")
    require(all(r["team_id"] == TEAM and r["jersey_number"] == "22"
                for r in train + probes), "FRI #22 roster identity inconsistent")
    require(len({r["detection_id"] for r in probes}) == VALIDATION_COUNT,
            "Duplicate FRI #22 G06 validation detections")
    for row in probes:
        require_verified_image(row)
    gallery = base.gallery_rows(splits["train"], cap=24)
    require(len(gallery) == 1045, "Original 45-ID reference gallery changed")
    refs = [r for r in gallery if r["sihf_player_id"] == PLAYER]
    require(len(refs) == 24, "Expected 24 FRI #22 gallery reference images")
    for row in refs:
        require_verified_image(row)
    counts = Counter(r["game_id"] for r in train)
    print("G06 EXP04 — FRI #22 FROZEN RE-ID PREFLIGHT (READ ONLY)", flush=True)
    print("Checkpoint SHA-256: PASS | full gallery: 1045 crops, 45 identities")
    print("FRI #22 G01-G05 training crops:", len(train), "| by game:", dict(sorted(counts.items())))
    print("FRI #22 selected gallery crops:", len(refs), "| SHA-256 verified")
    print("FRI #22 G06 evaluation crops:", len(probes), "| SHA-256 verified")
    print("FRI G06 blue uniform was not represented for FRI in G01-G05 per researcher's game review")
    print("No camera-view or number-readability labels inferred from this CSV")
    print("G07 image files accessed: NONE")
    print("Exclusive output available:", OUT)
    return splits, summary, base, gallery, probes, counts


def run():
    splits, summary, base, gallery, probes, train_counts = preflight()
    torch, nn, F, Dataset, DataLoader, models, transforms = v2.tensor_components()
    checkpoint = torch.load(CHECKPOINT, map_location="cpu", weights_only=True)
    for field in ("archive_manifest_sha256", "split_sha256"):
        require(checkpoint.get(field) == summary[field],
                "Checkpoint split/archive provenance mismatch: " + field)
    ids = sorted({r["sihf_player_id"] for r in splits["train"]})
    require(checkpoint["train_player_ids"] == ids and len(ids) == 45,
            "Frozen player indexing changed")
    require(int(checkpoint["gallery_cap"]) == 24,
            "Frozen gallery cap is not 24")
    teams = {}
    names = {}
    for row in splits["train"]:
        pid = row["sihf_player_id"]
        team = row["team_id"]
        require(pid not in teams or teams[pid] == team, "Player has conflicting team IDs")
        teams[pid] = team
        names[pid] = row["player_name"]
    require(teams[PLAYER] == TEAM, "FRI #22 team differs from source")
    own_team_indices = [i for i, pid in enumerate(ids) if teams[pid] == TEAM]
    require(PLAYER in [ids[i] for i in own_team_indices],
            "FRI #22 missing from same-team gallery")

    model = v2.make_reid_model(nn, F, models, len(ids), pretrained=False)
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

    print("Computing 1045 frozen reference embeddings and 27 G06 Bertschy probe embeddings on",
          device, flush=True)
    with torch.inference_mode():
        g = base.embeddings_for_rows(
            gallery, ARCHIVE, Embedder(model), torch, DataLoader, Dataset, transform, device
        )
        p = base.embeddings_for_rows(
            probes, ARCHIVE, Embedder(model), torch, DataLoader, Dataset, transform, device
        )
        g = F.normalize(g.float(), p=2, dim=1)
        p = F.normalize(p.float(), p=2, dim=1)
        index_by_id = defaultdict(list)
        for i, row in enumerate(gallery):
            index_by_id[row["sihf_player_id"]].append(i)
        require(set(index_by_id) == set(ids), "Gallery identity set changed")
        centroid = torch.stack([
            F.normalize(g[index_by_id[pid]].mean(0), p=2, dim=0)
            for pid in ids
        ])
        scores = (p @ centroid.T).cpu().tolist()

    details, candidates = [], []
    counts = Counter()
    all_45_predictions = Counter()
    all_45_confused_team = Counter()
    correct = ids.index(PLAYER)
    for probe, s in zip(probes, scores):
        ranked = sorted(range(len(ids)), key=lambda i: (-s[i], ids[i]))
        ranked_fri = sorted(own_team_indices, key=lambda i: (-s[i], ids[i]))
        top_all, top_fri = ids[ranked[0]], ids[ranked_fri[0]]
        margin = float(s[correct]) - float(s[ranked[0] if ranked[0] != correct else ranked[1]])
        counts["all_top1"] += (top_all == PLAYER)
        counts["all_top5"] += (correct in ranked[:5])
        counts["fri_top1"] += (top_fri == PLAYER)
        counts["fri_top5"] += (correct in ranked_fri[:5])
        counts["all_wrong_as_hcd"] += int(top_all != PLAYER and teams[top_all] != TEAM)
        all_45_predictions[top_all] += 1
        all_45_confused_team[teams[top_all]] += 1
        for rank, j in enumerate(ranked, 1):
            candidates.append({
                "probe_detection_id":probe["detection_id"],
                "candidate_sihf_id":ids[j],
                "candidate_team_id":teams[ids[j]],
                "rank_all_45":rank,
                "cosine_to_normalized_24_ref_centroid":f"{s[j]:.9f}",
            })
        details.append({
            "probe_detection_id":probe["detection_id"],
            "source_image":probe["source_image"],
            "source_crop_file":probe["crop_file"],
            "probe_class":probe["detection_class"],
            "probe_period":probe["period"],
            "human_sihf_id_for_scoring_only":PLAYER,
            "full45_top1":top_all,
            "full45_top1_name":names[top_all],
            "full45_top1_team":teams[top_all],
            "full45_correct":str(top_all==PLAYER).upper(),
            "full45_true_id_rank":ranked.index(correct)+1,
            "full45_true_id_top5":str(correct in ranked[:5]).upper(),
            "FRI_oracle_team_top1":top_fri,
            "FRI_oracle_team_correct":str(top_fri==PLAYER).upper(),
            "FRI_oracle_team_true_id_rank":ranked_fri.index(correct)+1,
            "FRI_oracle_team_true_id_top5":str(correct in ranked_fri[:5]).upper(),
            "score_bertschy":f"{s[correct]:.9f}",
            "strongest_alternative_score":f"{max(s[j] for j in range(len(ids)) if j != correct):.9f}",
            "true_id_vs_best_other_margin":f"{margin:.9f}",
        })
    require(len(details) == 27 and len(candidates) == 27*45,
            "Unexpected output row counts")
    # One new exclusive folder; no modifications to source splits/crops/model.
    OUT.mkdir(parents=True, exist_ok=False)
    csv_exclusive(OUT / "all_1215_full_gallery_cosines.csv", candidates)
    csv_exclusive(OUT / "FRI22_G06_per_crop_rankings.csv", details)
    summary_out = {
        "experiment":"G06_Exp04_FRI22_frozen_centroid_v1",
        "created_utc":datetime.now(timezone.utc).isoformat(),
        "status":"development_test_on_27_previously_human_reviewed_G06_FRI22_crops",
        "checkpoint_sha256":EXPECTED_MODEL_SHA256,
        "archive_manifest_sha256":EXPECTED_ARCHIVE_SHA256,
        "train_split_sha256":sha256(SPLITS/"train.csv"),
        "val_split_sha256":sha256(SPLITS/"val.csv"),
        "train_crop_count_bertschy":TRAIN_COUNT,
        "train_by_game":dict(sorted(train_counts.items())),
        "gallery_total":len(gallery),
        "gallery_bertschy_crops":24,
        "gallery_id_count":len(ids),
        "n_G06_queries":len(probes),
        "scoring":"V2 normalized 24-reference centroid cosine, NOT Nov-27 mean-top-three",
        "full45_top1_correct":counts["all_top1"],
        "full45_top5_contains_true":counts["all_top5"],
        "FRI_oracle_team_top1_correct":counts["fri_top1"],
        "FRI_oracle_team_top5_contains_true":counts["fri_top5"],
        "full45_wrong_and_predicted_HCD":counts["all_wrong_as_hcd"],
        "top_full45_predictions": [
            {"sihf_player_id":pid,"name":names[pid],"n":n}
            for pid,n in all_45_predictions.most_common()
        ],
        "G07_image_files_opened":False,
        "limitations":[
            "FRI team restriction uses known true team, an oracle not a live classifier",
            "Only one 27-crop human-labeled identity on G06; no population accuracy claim",
            "Training 159 crops do not automatically prove variation across camera views",
            "G06 Bertschy #22 uniform blue not observed in FRI G01-G05 per researcher's game descriptions",
            "Crop-level results may be correlated; labels primarily verified using visible jersey numbers",
            "Verified 3–13 second G06 track S000:6 is separate and not assumed identical to each G06 sample",
            "No training, no detector inference, no label changes, and no G07 image access",
        ],
    }
    with (OUT/"summary.json").open("x",encoding="utf-8") as f:
        json.dump(summary_out,f,indent=2)
        f.write("\n")
    print("\nG06 — FRI #22 BERTSCHY FROZEN V2 IDENTITY DIAGNOSTIC")
    print(f"  Unrestricted 45-player top1: {counts['all_top1']}/27")
    print(f"  Unrestricted 45-player top5: {counts['all_top5']}/27")
    print(f"  FRI-only ORACLE team top1: {counts['fri_top1']}/27")
    print(f"  FRI-only ORACLE team top5: {counts['fri_top5']}/27")
    print(f"  Wrong full-gallery top1 identified as HCD: {counts['all_wrong_as_hcd']}")
    print("  Most frequent 45-player predictions:",
          ", ".join(f"{names[pid]}={n}" for pid,n in all_45_predictions.most_common(8)))
    for row in sorted(details,key=lambda r:int(r["full45_true_id_rank"]),reverse=True)[:5]:
        print(f"  review {Path(row['source_image']).name}: true-ID rank {row['full45_true_id_rank']}, "
              f"pred {row['full45_top1_name']}, margin {float(row['true_id_vs_best_other_margin']):+.4f}")
    print("PASS: Preserved 1215 raw centroid scores and 27 query rankings.")
    print("G07 image files accessed: NONE. No model retraining or label changes.")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action",choices=("preflight","run"))
    choice=ap.parse_args().action
    if choice=="preflight":
        preflight()
    else:
        run()


if __name__=="__main__":
    main()
