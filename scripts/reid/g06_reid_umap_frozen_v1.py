#!/usr/bin/env python3
"""Real frozen V2 Re-ID embeddings: G01-G05 24-reference gallery vs G06 with UMAP.

Usage from repository root, inside NHL-FiftyOne-3.12:
  python scripts/reid/g06_reid_umap_frozen_v1.py preflight
  python -u scripts/reid/g06_reid_umap_frozen_v1.py run

UMAP FITS ONLY G01-G05 reference embeddings; G06 is out-of-sample transformed.
No retraining, no new detection, no G07 image access. The 0.3 triplet margin
applies to distances in 256D, NOT visible distances in the 2D UMAP plot.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import os
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.reid import reid_pk_batchhard_v2 as v2

SPLITS = ROOT / "local_artifacts/reid/triplet_baseline_v1"
BASELINE = ROOT / "scripts/reid/reid_triplet_baseline_v1.py"
CHECKPOINT = ROOT / "local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt"
ARCHIVE = Path.home() / "Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1"
OUTPUT = ROOT / "local_artifacts/reid/G06_ReID_V2_UMAP_reference_validation_v1"
MODEL_SHA256 = "e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809"
ARCHIVE_SHA256 = "c4760bcd303208cfa8f254fc629c14c0208db2f8be597393110a902b48ee24d8"
TEAMS = {"101151": "HCD", "103138": "FRI"}
HIGHLIGHTS = {"150352": "FRI #22 Bertschy", "154648": "HCD #96 Egli"}
COLORS = {"HCD": "#d1a12d", "FRI": "#2871bc"}


def require(condition, message):
    if not condition:
        raise SystemExit("STOP: " + message)


def checksum(path):
    sha = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def check_crop(row):
    rel = Path(row["crop_file"])
    require(not rel.is_absolute() and ".." not in rel.parts, "Unsafe relative crop path")
    crop = (ARCHIVE / rel).resolve()
    require(crop.is_relative_to(ARCHIVE.resolve()) and crop.is_file(),
            "Missing crop: " + str(crop))
    require(row.get("sha256") and checksum(crop) == row["sha256"],
            "Crop checksum mismatch: " + str(crop))


def preflight():
    require(Path.cwd().resolve() == ROOT, "Must run from repo root")
    require(not OUTPUT.exists(), "Output exists, refusing overwrite: " + str(OUTPUT))
    require(CHECKPOINT.is_file() and checksum(CHECKPOINT) == MODEL_SHA256,
            "Frozen V2 model checksum mismatch or file missing")
    args = argparse.Namespace(baseline=BASELINE, splits=SPLITS, archive=ARCHIVE)
    splits, metadata, base = v2.load_inputs(args)
    require(metadata["archive_manifest_sha256"] == ARCHIVE_SHA256,
            "Original archive manifest changed")
    require({r["game_id"] for r in splits["train"]} == {"G01", "G02", "G03", "G04", "G05"},
            "Unexpected training games")
    require({r["game_id"] for r in splits["val"]} == {"G06"}, "Unexpected validation games")
    require({r["game_id"] for r in splits["test"]} == {"G07"}, "Test partition declaration changed")
    gallery = base.gallery_rows(splits["train"], cap=24)
    probes = splits["val"]
    ids = sorted({r["sihf_player_id"] for r in gallery})
    require(len(gallery) == 1045 and len(probes) == 1045 and len(ids) == 45,
            "Unexpected frozen reference/validation counts")
    team_for_id = {}
    for row in gallery + probes:
        pid, team = row["sihf_player_id"], row["team_id"]
        require(team in TEAMS, "Unexpected team identifier")
        require(pid not in team_for_id or team_for_id[pid] == team,
                "Conflicting team for player " + pid)
        team_for_id[pid] = team
    require(set(team_for_id) == set(ids) and set(HIGHLIGHTS).issubset(ids),
            "Player identity indexing inconsistent")
    print("G06 RE-ID V2 UMAP — READ-ONLY PREFLIGHT", flush=True)
    print("Frozen model and source split/archive checks: PASS")
    print("G01-G05 reference gallery: 1045 images / 45 players; G06: 1045 images")
    print("Verifying all 2090 source JPEG SHA-256 values...", flush=True)
    for row in gallery + probes:
        check_crop(row)
    print("Original reference and G06 images: SHA-256 PASS")
    print("Graphing packages:")
    available = True
    for module, label in (("numpy", "NumPy"), ("matplotlib", "Matplotlib"),
                          ("umap", "umap-learn")):
        installed = importlib.util.find_spec(module) is not None
        print(f"  {label}: {'AVAILABLE' if installed else 'MISSING'}")
        available &= installed
    print("UMAP method: train on G01-G05 only; G06 transform only; cosine metric; seed=42")
    print("Output will be new and versioned:", OUTPUT)
    print("G07 image files accessed: NONE")
    print("PASS — ready to graph." if available
          else "PREFLIGHT INCOMPLETE — dependency missing. No environment changed.")
    return splits, metadata, base, gallery, probes, ids, team_for_id, available


def write_csv(path, rows):
    require(bool(rows), "Refusing empty CSV")
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run():
    splits, metadata, base, gallery, probes, ids, team_for_id, available = preflight()
    require(available, "Plotting dependency missing; stop for review before installing")
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import umap

    torch, nn, F, Dataset, DataLoader, models, transforms = v2.tensor_components()
    checkpoint = torch.load(CHECKPOINT, map_location="cpu", weights_only=True)
    for name in ("archive_manifest_sha256", "split_sha256"):
        require(checkpoint.get(name) == metadata[name],
                "Checkpoint source provenance mismatch: " + name)
    require(checkpoint["train_player_ids"] == ids and checkpoint["gallery_cap"] == 24,
            "Frozen gallery/identity definition changed")
    model = v2.make_reid_model(nn, F, models, len(ids), pretrained=False)
    model.load_state_dict(checkpoint["model_state_dict"], strict=True)
    device = v2.device_for(torch)
    model = model.to(device).eval()
    transform = v2.transforms_for(transforms, train=False)

    class EmbeddingOnly(nn.Module):
        def __init__(self, inner):
            super().__init__()
            self.inner = inner

        def forward(self, x):
            return self.inner(x)[0]

    embed = EmbeddingOnly(model)
    print("Computing original 256D embeddings on", device, flush=True)
    with torch.inference_mode():
        g = base.embeddings_for_rows(gallery, ARCHIVE, embed, torch, DataLoader,
                                     Dataset, transform, device)
        p = base.embeddings_for_rows(probes, ARCHIVE, embed, torch, DataLoader,
                                     Dataset, transform, device)
        g = F.normalize(g.float(), p=2, dim=1)
        p = F.normalize(p.float(), p=2, dim=1)
        by_id = defaultdict(list)
        for i, row in enumerate(gallery):
            by_id[row["sihf_player_id"]].append(i)
        centers = torch.stack([
            F.normalize(g[by_id[pid]].mean(0), p=2, dim=0) for pid in ids
        ])
        s = (p @ centers.T).cpu().numpy()

    truth = np.asarray([ids.index(row["sihf_player_id"]) for row in probes])
    ranks = np.argsort(-s, axis=1, kind="stable")
    correct = int(np.sum(ranks[:, 0] == truth))
    top5 = int(sum(truth[i] in ranks[i, :5] for i in range(len(probes))))
    require(correct == 264, f"V2 original G06 Top-1 failed reproduction: {correct}/1045")
    print(f"Frozen scoring reproduced: G06 Top-1 {correct}/1045; Top-5 {top5}/1045", flush=True)

    G, V, C = [x.cpu().numpy().astype(np.float32) for x in (g, p, centers)]
    require(G.shape == (1045, 256) and V.shape == (1045, 256) and
            C.shape == (45, 256), "Unexpected 256-dimensional embedding shape")
    print("UMAP fit on G01-G05 1045 reference embeddings ONLY...", flush=True)
    reducer = umap.UMAP(n_neighbors=25, min_dist=0.12, n_components=2,
                        metric="cosine", random_state=42, transform_seed=42)
    gxy = reducer.fit_transform(G)
    print("UMAP out-of-sample projection of G06 and 45 centroids...", flush=True)
    vxy = reducer.transform(V)
    cxy = reducer.transform(C)
    require(np.isfinite(gxy).all() and np.isfinite(vxy).all() and np.isfinite(cxy).all(),
            "Nonfinite projected UMAP values")
    gteam = np.asarray([TEAMS[row["team_id"]] for row in gallery])
    vteam = np.asarray([TEAMS[row["team_id"]] for row in probes])
    gids = np.asarray([row["sihf_player_id"] for row in gallery])
    vids = np.asarray([row["sihf_player_id"] for row in probes])

    def decorate(ax, title):
        ax.set_title(title, fontsize=13)
        ax.set_xlabel("UMAP 1 — visualization coordinate")
        ax.set_ylabel("UMAP 2 — visualization coordinate")
        ax.grid(alpha=.13)
        ax.set_axisbelow(True)

    def save_team_plot(path):
        fig, ax = plt.subplots(figsize=(11.5, 7.5))
        for team in ("HCD", "FRI"):
            c = COLORS[team]
            a = gteam == team
            b = vteam == team
            ax.scatter(gxy[a, 0], gxy[a, 1], s=15, color=c, alpha=.46,
                       label=f"{team} G01-G05 references")
            ax.scatter(vxy[b, 0], vxy[b, 1], s=24, color=c, alpha=.54,
                       marker="^", label=f"{team} G06 images")
        decorate(ax, "Frozen Re-ID 256D embeddings: HCD vs FRI")
        ax.legend(frameon=False, fontsize=9, markerscale=1.5)
        fig.text(.5, .013, "UMAP fitted on G01-G05 only. 2D gaps DO NOT represent the 0.3 triplet margin.",
                 ha="center", fontsize=8.5)
        fig.tight_layout(rect=(0, .035, 1, 1))
        fig.savefig(path, dpi=200)
        plt.close(fig)

    def save_player_plot(path):
        fig, ax = plt.subplots(figsize=(11.5, 7.5))
        ax.scatter(gxy[:, 0], gxy[:, 1], s=8, color="grey", alpha=.15)
        ax.scatter(vxy[:, 0], vxy[:, 1], s=9, color="grey", alpha=.11, marker="^")
        for pid, name in HIGHLIGHTS.items():
            c = COLORS[TEAMS[team_for_id[pid]]]
            a, b = gids == pid, vids == pid
            ax.scatter(gxy[a, 0], gxy[a, 1], s=46, color=c, alpha=.82,
                       edgecolors="white", linewidths=.4, label=name+" reference")
            ax.scatter(vxy[b, 0], vxy[b, 1], s=58, color=c, alpha=.88,
                       marker="^", edgecolors="black", linewidths=.4, label=name+" G06")
            j = ids.index(pid)
            ax.scatter([cxy[j, 0]], [cxy[j, 1]], s=225, marker="*", color=c,
                       edgecolors="black", linewidths=.9, zorder=8,
                       label=name+" 256D centroid projected")
            ax.annotate(name, (cxy[j, 0], cxy[j, 1]), xytext=(6, 8),
                        textcoords="offset points", fontsize=9, fontweight="bold")
        decorate(ax, "FRI #22 Bertschy and HCD #96 Egli in the full reference space")
        ax.legend(frameon=False, fontsize=8.5)
        fig.text(.5, .013, "Projected centroid is not necessarily the arithmetic mean of 2D image coordinates.",
                 ha="center", fontsize=8.5)
        fig.tight_layout(rect=(0, .035, 1, 1))
        fig.savefig(path, dpi=200)
        plt.close(fig)

    def save_centroid_plot(path):
        fig, ax = plt.subplots(figsize=(11.5, 7.5))
        for team in ("HCD", "FRI"):
            a = np.asarray([TEAMS[team_for_id[pid]] == team for pid in ids])
            ax.scatter(cxy[a, 0], cxy[a, 1], s=75, color=COLORS[team],
                       alpha=.78, edgecolors="black", linewidths=.5,
                       label=f"{team} reference centroids")
        for pid, name in HIGHLIGHTS.items():
            j = ids.index(pid)
            ax.annotate(name, (cxy[j, 0], cxy[j, 1]), xytext=(7, 7),
                        textcoords="offset points", fontweight="bold")
        decorate(ax, "45 player reference centroids (2D UMAP projection)")
        ax.legend(frameon=False)
        fig.text(.5, .013, "Player centroids are 256D normalized averages; spacing here is not true 256D distance.",
                 ha="center", fontsize=8.5)
        fig.tight_layout(rect=(0, .035, 1, 1))
        fig.savefig(path, dpi=200)
        plt.close(fig)

    # Answer the team-separation question in the ORIGINAL 256D, independently of UMAP.
    groups = {"within_HCD": [], "within_FRI": [], "between_teams": []}
    for i in range(len(ids)):
        for j in range(i+1, len(ids)):
            ta, tb = TEAMS[team_for_id[ids[i]]], TEAMS[team_for_id[ids[j]]]
            group = "within_"+ta if ta == tb else "between_teams"
            groups[group].append(float(np.linalg.norm(C[i] - C[j])))
    distances = {
        key: {"count": len(values), "mean": float(np.mean(values)),
              "median": float(np.median(values)), "minimum": float(np.min(values)),
              "maximum": float(np.max(values))}
        for key, values in groups.items()
    }
    # NumPy comparisons can cause sum() to return numpy.int64, which json.dump
    # cannot serialize by default. Explicitly convert the count to native int.
    wrong_cross_team = int(sum(
        ranks[i, 0] != truth[i] and
        team_for_id[ids[ranks[i, 0]]] != probes[i]["team_id"]
        for i in range(len(probes))
    ))
    wrong_same_team = int(len(probes) - correct - wrong_cross_team)
    print("Original 256D centroid Euclidean distances:")
    for key, metric in distances.items():
        print(f"  {key}: n={metric['count']}, median={metric['median']:.4f}")
    print("G06 wrong Top-1: same-team", wrong_same_team,
          "; cross-team", wrong_cross_team)

    points = []
    for group, rows, xy in (("G01-G05 reference", gallery, gxy),
                            ("G06 validation", probes, vxy)):
        for row, (x, y) in zip(rows, xy):
            points.append({
                "partition": group, "game_id": row["game_id"],
                "team": TEAMS[row["team_id"]],
                "player_id": row["sihf_player_id"], "player_name": row["player_name"],
                "jersey_number": row["jersey_number"],
                "detection_id": row["detection_id"], "crop_file": row["crop_file"],
                "crop_sha256": row["sha256"], "umap_x": f"{x:.8f}", "umap_y": f"{y:.8f}"
            })
    centroid_points = [
        {"player_id": pid, "team": TEAMS[team_for_id[pid]],
         "reference_count": len(by_id[pid]),
         "umap_x": f"{cxy[i, 0]:.8f}", "umap_y": f"{cxy[i, 1]:.8f}"}
        for i, pid in enumerate(ids)
    ]

    require(not OUTPUT.exists(), "Another run created output while this was computing")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    # Stage all results before publishing; never overwrite existing research artifacts.
    with tempfile.TemporaryDirectory(prefix=".G06_UMAP_stage_", dir=OUTPUT.parent) as temp:
        stage = Path(temp)
        save_team_plot(stage/"01_HCD_FRI_gallery_vs_G06.png")
        save_player_plot(stage/"02_Bertschy22_Egli96_focus.png")
        save_centroid_plot(stage/"03_all_45_player_centroids.png")
        write_csv(stage/"umap_all_2090_samples.csv", points)
        write_csv(stage/"umap_projected_45_centroids.csv", centroid_points)
        np.savez_compressed(stage/"frozen_embeddings_256d.npz",
                            reference=G, validation=V, centroids=C,
                            reference_ids=np.array(gids), validation_ids=np.array(vids),
                            centroid_ids=np.array(ids))
        report = {
            "experiment": "G06_ReID_V2_UMAP_reference_validation_v1",
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "model_sha256": MODEL_SHA256, "archive_manifest_sha256": ARCHIVE_SHA256,
            "train_csv_sha256": checksum(SPLITS/"train.csv"),
            "val_csv_sha256": checksum(SPLITS/"val.csv"),
            "reference_images": 1045, "validation_images": 1045, "players": 45,
            "g06_top1": correct, "g06_top5": top5,
            "wrong_top1_same_team": wrong_same_team,
            "wrong_top1_cross_team": wrong_cross_team,
            "umap_fit": "G01-G05 reference images only; G06 transformed",
            "umap_parameters": {"metric": "cosine", "n_neighbors": 25,
                                "min_dist": 0.12, "random_state": 42,
                                "transform_seed": 42},
            "original_256d_centroid_euclidean_distance_stats": distances,
            "g07_images_opened": False,
            "limits": [
                "UMAP 2D distances cannot be interpreted as triplet margin distances",
                "Triplet hard negatives are different SAME-TEAM identities",
                "UMAP visualization is exploratory, not an independent accuracy test",
                "G06 is development data, not sealed G07 test",
                "No changed images, datasets, model weights or source annotations"
            ]
        }
        with (stage/"summary.json").open("x", encoding="utf-8") as out:
            json.dump(report, out, indent=2)
            out.write("\n")
        checksums = {p.name: checksum(p) for p in stage.iterdir() if p.is_file()}
        with (stage/"SHA256SUMS.json").open("x", encoding="utf-8") as out:
            json.dump(checksums, out, indent=2, sort_keys=True)
            out.write("\n")
        require(not OUTPUT.exists(), "Output path appeared; do not overwrite")
        os.rename(stage, OUTPUT)
    print("PASS: Three actual UMAP graphs, 2,090 points, frozen embeddings and audit saved")
    print("Output:", OUTPUT)
    print("G07 untouched. No training.")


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
