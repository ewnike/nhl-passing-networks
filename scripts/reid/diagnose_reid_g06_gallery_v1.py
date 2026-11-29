#!/usr/bin/env python3
"""Read-only G06 Re-ID evaluation variants; G07 images are never scored.

Launch from the NHL repository root:
    python -u scripts/reid/diagnose_reid_g06_gallery_v1.py

Compares the frozen 2-epoch model against ImageNet ResNet18 pool5 features,
using 8/24 gallery images, centroid/nearest-reference matching, and an
oracle team-restricted gallery (upper bound if team is independently known).
Does not train, modify source data, update model weights, or save output.
"""
from __future__ import annotations

import argparse
import importlib.util
from collections import Counter, defaultdict
from pathlib import Path


def load_baseline(path: Path):
    if not path.is_file():
        raise SystemExit(f"STOP: Missing original baseline script: {path}")
    spec = importlib.util.spec_from_file_location("reid_triplet_baseline_v1", path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def scores_for_gallery(torch, F, probes, gal_features, gal_rows, gallery_selection, method):
    indices = [i for i, row in enumerate(gal_rows) if row['detection_id'] in gallery_selection]
    if len(indices) != len(gallery_selection):
        raise RuntimeError("Gallery row coverage is incomplete")
    selected_rows = [gal_rows[i] for i in indices]
    selected_features = gal_features[indices]
    by_id = defaultdict(list)
    teams_by_id = defaultdict(set)
    for i, r in enumerate(selected_rows):
        by_id[r['sihf_player_id']].append(i)
        teams_by_id[r['sihf_player_id']].add(r['team_id'])
    for player, teams in teams_by_id.items():
        if len(teams) != 1:
            raise RuntimeError(f"Conflicting teams for player: {player}")
    ids = sorted(by_id)
    if method == 'centroid':
        vectors = [F.normalize(selected_features[by_id[pid]].mean(0), dim=0) for pid in ids]
        prototypes = torch.stack(vectors)
        scores = probes @ prototypes.T
    elif method == 'nearest':
        similarities = probes @ selected_features.T
        scores = torch.stack([similarities[:, by_id[pid]].max(dim=1).values for pid in ids], dim=1)
    else:
        raise ValueError(method)
    return scores, ids, {pid: next(iter(teams_by_id[pid])) for pid in ids}


def topk_metrics(torch, score_matrix, player_ids, team_ids, probe_rows, team_filtered):
    scores = score_matrix.clone()
    if team_filtered:
        for j, pid in enumerate(player_ids):
            scores[[r['team_id'] != team_ids[pid] for r in probe_rows], j] = float('-inf')
    valid = [r['sihf_player_id'] in player_ids for r in probe_rows]
    if not all(valid):
        raise RuntimeError(f"Missing gallery identities: {sum(not k for k in valid)} probes")
    top_indices = scores.topk(k=min(5, len(player_ids)), dim=1).indices.tolist()
    true = [r['sihf_player_id'] for r in probe_rows]
    p1 = sum(player_ids[inds[0]] == target for inds, target in zip(top_indices, true)) / len(true)
    p5 = sum(target in [player_ids[idx] for idx in inds] for inds, target in zip(top_indices, true)) / len(true)
    return p1, p5


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workdir', type=Path, default=Path('local_artifacts/reid/triplet_baseline_v1'))
    parser.add_argument('--archive', type=Path, default=Path.home() / 'Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1')
    parser.add_argument('--baseline-script', type=Path, default=Path('scripts/reid/reid_triplet_baseline_v1.py'))
    parser.add_argument('--large-gallery-cap', type=int, default=24)
    parser.add_argument('--skip-pretrained', action='store_true', help='Evaluate only trained model, avoiding ImageNet baseline inference')
    args = parser.parse_args()
    if args.large_gallery_cap < 8:
        parser.error('--large-gallery-cap must be >= 8')
    base = load_baseline(args.baseline_script)
    args.workdir = args.workdir.resolve()
    args.archive = args.archive.resolve()
    split_rows, meta = base.require_splits(args)
    train, val = split_rows['train'], split_rows['val']
    # We read test.csv only as part of require_splits() provenance verification;
    # none of its images are opened, scored, or used to select a method.
    comps = base.torch_components()
    torch, nn, F, Dataset, DataLoader, models, transforms = comps
    device = torch.device('mps' if torch.backends.mps.is_available() else 'cuda' if torch.cuda.is_available() else 'cpu')
    ckpt_file = args.workdir / 'best_model.pt'
    if not ckpt_file.is_file():
        raise SystemExit(f"STOP: Missing trained pilot checkpoint: {ckpt_file}")
    checkpoint = torch.load(ckpt_file, map_location='cpu', weights_only=True)
    if (checkpoint.get('archive_manifest_sha256') != meta['archive_manifest_sha256']
            or checkpoint.get('split_sha256') != meta['split_sha256']):
        raise SystemExit('STOP: Saved model provenance differs from frozen split')
    trained = base.make_model(torch, nn, F, models, pretrained=False)
    trained.load_state_dict(checkpoint['model_state_dict'], strict=True)
    trained = trained.to(device).eval()
    transform = base.make_transform(transforms)

    small = base.gallery_rows(train, cap=8)
    large = base.gallery_rows(train, cap=args.large_gallery_cap)
    chosen_small = {r['detection_id'] for r in small}
    chosen_large = {r['detection_id'] for r in large}
    if not chosen_small.issubset(chosen_large):
        raise SystemExit('STOP: Small gallery not included in large gallery')
    for r in val:
        if r['sihf_player_id'] not in {a['sihf_player_id'] for a in large}:
            raise SystemExit('STOP: Missing identity from training gallery')
    print('\nG06 — READ-ONLY Re-ID GALLERY & FEATURE DIAGNOSTIC')
    print('=' * 92)
    print('Device:', device)
    print('Training checkpoint epoch:', checkpoint['epoch'])
    print('G06 probe crops:', len(val), '| train player IDs:', len({r['sihf_player_id'] for r in train}))
    print('Reference crops: cap 8 =', len(small), '| cap', args.large_gallery_cap, '=', len(large))
    print('IMPORTANT: Team-restricted scores use the G06 ground-truth team (oracle).')
    print('They are diagnostic upper bounds, not standalone operational accuracy.')
    print('G07 probe images: NEVER OPENED')

    # Methods share gallery/probe image features for fair controlled comparisons.
    feature_models = [('Trained-128D', trained)]
    if not args.skip_pretrained:
        pre = models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
        pre.fc = nn.Identity()
        class FrozenPretrained(nn.Module):
            def __init__(self, m):
                super().__init__()
                self.model = m
            def forward(self, x):
                return F.normalize(self.model(x), p=2, dim=1)
        feature_models.append(('ImageNet-512D', FrozenPretrained(pre).to(device).eval()))
    print('\nMODEL            GALLERY    MATCHER     TEAM    TOP-1    TOP-5')
    print('-' * 76)
    for name, model in feature_models:
        with torch.inference_mode():
            gal_emb = base.embeddings_for_rows(large, args.archive, model, torch, DataLoader, Dataset, transform, device)
            val_emb = base.embeddings_for_rows(val, args.archive, model, torch, DataLoader, Dataset, transform, device)
        for cap, selected in [(8, chosen_small), (args.large_gallery_cap, chosen_large)]:
            for method in ('centroid', 'nearest'):
                scores, ids, teams = scores_for_gallery(torch, F, val_emb, gal_emb, large, selected, method)
                for use_team in (False, True):
                    acc1, acc5 = topk_metrics(torch, scores, ids, teams, val, use_team)
                    print(f'{name:<16} {cap:<10} {method:<11} {"oracle" if use_team else "all":<7} {acc1:>6.1%} {acc5:>8.1%}', flush=True)
    print('\nSTATUS: READ-ONLY DIAGNOSTIC COMPLETE')
    print('No models trained or overwritten. No dataset or S3 objects modified.')
    print('G07 remains withheld. Improvements must be judged using G06 only.')


if __name__ == '__main__':
    main()
