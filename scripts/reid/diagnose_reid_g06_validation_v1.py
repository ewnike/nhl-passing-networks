#!/usr/bin/env python3
"""Read-only diagnosis of G06 validation for NHL Re-ID triplet baseline v1.

Run from the NHL repository root:
  python -u scripts/reid/diagnose_reid_g06_validation_v1.py

Requires the frozen triplet_baseline_v1 split files and its best_model.pt.
Never writes, trains, tests G07, or modifies FiftyOne datasets or S3.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

import reid_triplet_baseline_v1 as baseline


def main():
    work = Path('local_artifacts/reid/triplet_baseline_v1')
    archive = Path.home() / (
        'Documents/nhl-research-backups/S3_staging/'
        'g01_g07_post_qc_20261126_v1'
    )
    args = SimpleNamespace(archive=archive, workdir=work)
    rows, frozen = baseline.require_splits(args)
    train = rows['train']
    val = rows['val']

    if len(train) != 5444 or len(val) != 1045:
        raise SystemExit('STOP: Frozen split sizes changed; investigate before diagnosing.')
    if {r['game_id'] for r in val} != {'G06'}:
        raise SystemExit('STOP: Validation data are not exclusively G06.')
    if {r['game_id'] for r in rows['test']} != {'G07'}:
        raise SystemExit('STOP: The reserved test split has changed.')

    path = work / 'best_model.pt'
    if not path.is_file():
        raise SystemExit(f'STOP: Trained model missing: {path}')

    torch, nn, F, Dataset, DataLoader, models, transforms = baseline.torch_components()
    checkpoint = torch.load(path, map_location='cpu', weights_only=True)
    if checkpoint.get('archive_manifest_sha256') != frozen['archive_manifest_sha256']:
        raise SystemExit('STOP: Model archive SHA differs from frozen data.')
    if checkpoint.get('split_sha256') != frozen['split_sha256']:
        raise SystemExit('STOP: Model split SHA differs from frozen data.')

    counts = Counter(r['sihf_player_id'] for r in val)
    train_counts = Counter(r['sihf_player_id'] for r in train)
    readable = {}
    for r in train + val:
        readable.setdefault(r['sihf_player_id'], r['player_name'])

    print('\nG06 — TRIPLET Re-ID VALIDATION DIAGNOSTIC (READ ONLY)')
    print('=' * 72)
    print('Saved model epoch:', checkpoint.get('epoch'))
    print('Saved model validation accuracy:', checkpoint.get('validation_top1'))
    print('Training crops:', len(train), '| Training identities:', len(train_counts))
    print('G06 validation crops:', len(val), '| Validation identities:', len(counts))
    print('Majority-class baseline:', f'{max(counts.values()) / len(val):.2%}')
    print('Uniform random choice among 45 gallery IDs:', f'{1 / len(train_counts):.2%}')
    print('Smallest training identity count:', min(train_counts.values()))
    print('Largest training identity count:', max(train_counts.values()))
    print('G07 untouched: yes')

    device = torch.device('mps' if torch.backends.mps.is_available()
                          else 'cuda' if torch.cuda.is_available() else 'cpu')
    model = baseline.make_model(torch, nn, F, models, pretrained=False)
    model.load_state_dict(checkpoint['model_state_dict'])
    model = model.to(device).eval()

    print('\nEvaluating frozen model against G06 only, device:', device, flush=True)
    report, predictions = baseline.evaluate_rows(
        train, val, archive, model,
        (torch, nn, F, Dataset, DataLoader, models, transforms),
        device, gallery_cap=8, return_predictions=True,
    )
    score = report['top1_accuracy_on_known_identities']
    correct_count = sum(p['correct_top1'] == 'True' for p in predictions)
    pred_counts = Counter(p['predicted_sihf_id'] for p in predictions)
    print('\nVALIDATION RESULT')
    print('-' * 72)
    print('Top-1 accuracy:', f'{score:.2%}' if score is not None else 'unavailable')
    print('Correct:', correct_count, '/', len(predictions))
    print('Gallery player identities:', report['gallery_distinct_player_ids'])
    print('Gallery crops:', report['gallery_crop_count'])
    print('Different player IDs predicted:', len(pred_counts))

    print('\nTOP 10 PREDICTED IDENTITIES (CHECK FOR PREDICTION COLLAPSE)')
    for pid, count in pred_counts.most_common(10):
        print(f'  {pid:>8}  {readable.get(pid, "UNKNOWN"):<27} {count:4d} ({count/len(predictions):.1%})')

    by_team = defaultdict(lambda: [0, 0])
    by_player = defaultdict(lambda: [0, 0])
    confusions = Counter()
    for source, prediction in zip(val, predictions):
        correct = prediction['correct_top1'] == 'True'
        team = source['team_id']
        pid = source['sihf_player_id']
        by_team[team][0] += int(correct)
        by_team[team][1] += 1
        by_player[pid][0] += int(correct)
        by_player[pid][1] += 1
        if not correct:
            confusions[(pid, prediction['predicted_sihf_id'])] += 1

    print('\nACCURACY BY TEAM')
    for team, (n_correct, total) in sorted(by_team.items()):
        print(f'  Team {team}: {n_correct}/{total} ({n_correct/total:.1%})')

    print('\nLOWEST 10 PLAYER ACCURACIES (PLAYERS WITH >=10 G06 CROPS)')
    ranking = sorted((c/n, pid, c, n) for pid, (c,n) in by_player.items() if n >= 10)
    for score, pid, n_correct, total in ranking[:10]:
        print(f'  {readable.get(pid, "UNKNOWN"):<27} {n_correct:3d}/{total:<3d} ({score:.1%})')

    print('\nTOP 10 SPECIFIC IDENTITY CONFUSIONS')
    for (true_id, predicted_id), count in confusions.most_common(10):
        print(f'  {readable.get(true_id, true_id)} -> {readable.get(predicted_id, predicted_id)}: {count}')

    print('\nSTATUS: READ-ONLY DIAGNOSTIC COMPLETE')
    print('No files, models, original images, FiftyOne datasets, or S3 data changed.')
    print('G07 test not evaluated.')


if __name__ == '__main__':
    main()
