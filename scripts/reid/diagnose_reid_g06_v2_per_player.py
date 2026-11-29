#!/usr/bin/env python3
"""Read-only per-player diagnostic for the frozen NHL Re-ID V2 checkpoint.

Run from repository root:
  python -u scripts/reid/diagnose_reid_g06_v2_per_player.py

G01–G05 training gallery, G06 probes only. G07 images are never opened.
Outputs console statistics only. No dataset/model/CSV writes.
"""
from __future__ import annotations

import argparse
import importlib.util
from collections import Counter, defaultdict
from pathlib import Path


def load_module(path: Path):
    if not path.is_file():
        raise SystemExit(f"STOP: Missing source script: {path}")
    spec = importlib.util.spec_from_file_location("nhl_reid_v2_read_only", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"STOP: Cannot load script: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--v2-script", type=Path, default=Path("scripts/reid/reid_pk_batchhard_v2.py"))
    ap.add_argument("--baseline", type=Path, default=Path("scripts/reid/reid_triplet_baseline_v1.py"))
    ap.add_argument("--splits", type=Path, default=Path("local_artifacts/reid/triplet_baseline_v1"))
    ap.add_argument("--archive", type=Path, default=Path.home() / "Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1")
    ap.add_argument("--checkpoint", type=Path, default=Path("local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt"))
    args = ap.parse_args()
    v2 = load_module(args.v2_script)
    paths = argparse.Namespace(
        baseline=args.baseline.resolve(),
        splits=args.splits.resolve(),
        archive=args.archive.expanduser().resolve(),
    )
    rows, metadata, base = v2.load_inputs(paths)
    torch, nn, F, Dataset, DataLoader, models, transforms = v2.tensor_components()
    checkpoint_path = args.checkpoint.resolve()
    if not checkpoint_path.is_file():
        raise SystemExit(f"STOP: Missing checkpoint: {checkpoint_path}")
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    for field, expected in (
        ("archive_manifest_sha256", metadata["archive_manifest_sha256"]),
        ("split_sha256", metadata["split_sha256"]),
    ):
        if checkpoint.get(field) != expected:
            raise SystemExit(f"STOP: Checkpoint {field} disagrees with split provenance")
    player_ids = sorted({r["sihf_player_id"] for r in rows["train"]})
    if checkpoint.get("train_player_ids") != player_ids:
        raise SystemExit("STOP: Checkpoint player-ID ordering differs from training split")
    cap = int(checkpoint["gallery_cap"])
    model = v2.make_reid_model(nn, F, models, num_players=len(player_ids), pretrained=False)
    model.load_state_dict(checkpoint["model_state_dict"], strict=True)
    device = v2.device_for(torch)
    model = model.to(device)
    model.eval()

    class Embedder(nn.Module):
        def __init__(self, net):
            super().__init__()
            self.net = net
        def forward(self, img):
            return self.net(img)[0]

    gallery = base.gallery_rows(rows["train"], cap=cap)
    probe = rows["val"]
    transform = v2.transforms_for(transforms, train=False)
    with torch.inference_mode():
        g = base.embeddings_for_rows(gallery, paths.archive, Embedder(model), torch, DataLoader, Dataset, transform, device)
        p = base.embeddings_for_rows(probe, paths.archive, Embedder(model), torch, DataLoader, Dataset, transform, device)
        per_player_gallery = defaultdict(list)
        for idx, row in enumerate(gallery):
            per_player_gallery[row["sihf_player_id"]].append(idx)
        ids = sorted(per_player_gallery)
        centroids = torch.stack([
            F.normalize(g[per_player_gallery[pid]].mean(0), p=2, dim=0)
            for pid in ids
        ])
        topk = (p @ centroids.T).topk(k=min(5, len(ids)), dim=1).indices.tolist()

    name_by_id = {}
    team_by_id = {}
    for row in rows["train"] + rows["val"]:
        pid = row["sihf_player_id"]
        name_by_id[pid] = row.get("player_name") or name_by_id.get(pid) or pid
        team_by_id[pid] = row["team_id"]

    total = Counter()
    correct = Counter()
    top5 = Counter()
    predicted = Counter()
    confusions = Counter()
    team_total = Counter()
    team_correct = Counter()
    for row, picks in zip(probe, topk):
        actual = row["sihf_player_id"]
        guess = ids[picks[0]]
        team = row["team_id"]
        total[actual] += 1
        team_total[team] += 1
        predicted[guess] += 1
        if actual == guess:
            correct[actual] += 1
            team_correct[team] += 1
        else:
            confusions[(actual, guess)] += 1
        if actual in (ids[i] for i in picks):
            top5[actual] += 1

    n = len(probe)
    top1_score = sum(correct.values()) / n
    top5_score = sum(top5.values()) / n
    if abs(top1_score - float(checkpoint["val_top1"])) > 1e-8:
        raise SystemExit("STOP: Recomputed top-1 differs from frozen checkpoint; investigate evaluation")
    print("\nG06 — RE-ID V2 PLAYER-LEVEL DIAGNOSTIC (READ ONLY)")
    print("=" * 78)
    print(f"Checkpoint epoch: {checkpoint['epoch']} | G07 images: NOT OPENED")
    print(f"Gallery: {len(gallery)} training crops, {len(ids)} player IDs, cap={cap}")
    print(f"G06: {n} crops | top-1 {top1_score:.2%} | top-5 {top5_score:.2%}")
    print("\nACCURACY BY TEAM")
    for team in sorted(team_total):
        print(f"  Team {team}: {team_correct[team]}/{team_total[team]} ({team_correct[team]/team_total[team]:.1%})")
    print("\nMOST FREQUENT PREDICTED IDENTITIES")
    for pid, count in predicted.most_common(12):
        print(f"  {name_by_id.get(pid, pid):30s} {pid}: {count:4d} ({count/n:.1%})")
    print("\nLOWEST PLAYER TOP-1 ACCURACY (>=10 G06 PROBES)")
    eligible = [pid for pid in total if total[pid] >= 10]
    for pid in sorted(eligible, key=lambda x: (correct[x]/total[x], -total[x], x))[:15]:
        print(f"  {name_by_id.get(pid,pid):30s} {correct[pid]:3d}/{total[pid]:3d} ({correct[pid]/total[pid]:.1%}) | top5 {top5[pid]/total[pid]:.1%}")
    print("\nTOP SPECIFIC CONFUSIONS")
    for (actual, guess), count in confusions.most_common(15):
        print(f"  {name_by_id.get(actual, actual)} -> {name_by_id.get(guess,guess)}: {count}")
    print("\nSTATUS: READ-ONLY DIAGNOSTIC COMPLETE")
    print("G07 test images, FiftyOne, S3, models, and split files unchanged.")


if __name__ == "__main__":
    main()
