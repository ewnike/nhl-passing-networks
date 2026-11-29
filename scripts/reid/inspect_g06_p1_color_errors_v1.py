#!/usr/bin/env python3
"""G06 P1 read-only diagnostic printing individual jersey-color team errors.

Read-only. G06 evaluation images only; G01-G05 gallery images; NO G07 JPEGs.
No training, no output writes, no external requests, no source alterations.

Pre-specified per-game G06 jersey priors from human observation:
  Fribourg: BLUE jersey, BLUE helmet.
  Davos: YELLOW jersey; WHITE helmet except top scorer.
The classifier deliberately inspects the cropped UPPER TORSO, NOT THE HELMET:
white ice/reflections and the top scorer's helmet are potential confounders.

Predicted team uses only pixel HSV counts, no QC team label and no shift data.
Ground-truth team is used only for accuracy auditing.
The on-ice candidate pool remains a HUMAN-ANNOTATED ORACLE, not inferred.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
from collections import Counter, defaultdict
from pathlib import Path

import evaluate_g06_p1_onice_oracle_v1 as pilot

# Color thresholds fixed BEFORE evaluating G06; do not tune against G06 score.
# Hue is degrees [0,360), saturation/value [0,1]. G06 jerseys only.
HSV_BANDS = {
    'FRI': {'hue': (180.0, 260.0), 'min_s': 0.24, 'min_v': 0.10},
    'HCD': {'hue': (38.0, 78.0), 'min_s': 0.30, 'min_v': 0.26},
}
TEAM_ID_TO_ABBR = {v: k for k, v in pilot.TEAM_IDS.items()}
# Normalized crop coordinates x=0.18..0.82, y=0.20..0.62.
# Upper torso: less helmet, ice, legs, pants; still fallible on occluded crops.
ROI = (0.18, 0.20, 0.82, 0.62)
MIN_FRACTION = 0.085
MIN_MARGIN = 0.055
MIN_RATIO = 1.9
MIN_IMAGE_SIZE = (20, 35)
EXPECTED_PILOT_PROBES = 216


def color_from_image(image):
    """No access to identity/team labels. Returns (FRI|HCD|UNKNOWN, fractions)."""
    import numpy as np
    from PIL import Image

    w, h = image.size
    if w < MIN_IMAGE_SIZE[0] or h < MIN_IMAGE_SIZE[1]:
        return 'UNKNOWN', {'FRI': 0.0, 'HCD': 0.0, 'reason': 'small_crop'}
    x1, y1, x2, y2 = ROI
    image = image.convert('RGB').crop((int(w * x1), int(h * y1),
                                        max(int(w * x1) + 1, int(w * x2)),
                                        max(int(h * y1) + 1, int(h * y2))))
    hsv = np.asarray(image.convert('HSV'), dtype=np.float32)
    hue = hsv[:, :, 0] * (360.0 / 255.0)
    sat = hsv[:, :, 1] / 255.0
    val = hsv[:, :, 2] / 255.0
    fractions = {}
    for team, band in HSV_BANDS.items():
        low, high = band['hue']
        jersey_pixels = ((hue >= low) & (hue <= high) &
                         (sat >= band['min_s']) & (val >= band['min_v']))
        fractions[team] = float(jersey_pixels.mean())
    top = max(fractions, key=fractions.get)
    runner = 'HCD' if top == 'FRI' else 'FRI'
    t, r = fractions[top], fractions[runner]
    if t < MIN_FRACTION or t - r < MIN_MARGIN or t < MIN_RATIO * max(r, 0.01):
        return 'UNKNOWN', {**fractions, 'reason': 'weak_or_ambiguous_jersey_color'}
    return top, {**fractions, 'reason': 'classified_from_torso_color'}


def color_from_crop(path):
    from PIL import Image
    pilot.require(path.is_file(), f'Missing G06 crop: {path}')
    # Open exact G06 crop only, read-only, close immediately.
    with Image.open(path) as image:
        return color_from_image(image)


def self_test():
    """Synthetic pixel tests; NO model/image/archive needed."""
    from PIL import Image, ImageDraw

    samples = [
        ('FRI', (15, 55, 175), (10, 52, 150)),  # blue jersey and helmet
        ('HCD', (244, 200, 25), (245, 245, 242)),  # yellow jersey, white helmet
        ('HCD', (244, 200, 25), (230, 190, 30)),  # yellow jersey, colored top-scorer helmet
        ('UNKNOWN', (230, 230, 230), (240, 240, 240)),
    ]
    for expected, jersey, helmet in samples:
        img = Image.new('RGB', (128, 256), (235, 235, 235))
        draw = ImageDraw.Draw(img)
        draw.rectangle((36, 60, 92, 155), fill=jersey)
        draw.ellipse((49, 8, 77, 49), fill=helmet)
        got, info = color_from_image(img)
        pilot.require(got == expected, f'Color smoke test failed: {expected=} {got=} {info=}')
    print('SELF-TEST PASS: FRI blue, HCD yellow with white or colored helmet, neutral abstention.')


def rank_top(scores, ids, allowed):
    # Same stable ordering and cosine scores as the original oracle experiment.
    indices = (i for i, pid in enumerate(ids) if pid in allowed)
    order = sorted(indices, key=lambda i: (-float(scores[i]), ids[i]))
    pilot.require(order, f'No Re-ID gallery candidates among {len(allowed)} allowed IDs')
    return ids[order[0]]


def run_reid(root, archive, spans, boundaries):
    # Reuse existing provenance checks and checkpoint logic; do not edit them.
    eval_mod = pilot.load_module(root / 'scripts/reid/evaluate_reid_v2_g06_roster_toi_v1.py',
                                 'g06_color_existing_eval')
    v2 = pilot.load_module(root / 'scripts/reid/reid_pk_batchhard_v2.py',
                            'g06_color_frozen_v2')
    v1_path = root / 'scripts/reid/reid_triplet_baseline_v1.py'
    checkpoint_path = root / 'local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt'
    pilot.require(checkpoint_path.is_file(), f'Missing frozen checkpoint: {checkpoint_path}')
    pilot.require(pilot.file_hash(checkpoint_path) == pilot.EXPECTED_V2_SHA256,
                  'Frozen V2 model SHA-256 has changed')
    inputs = argparse.Namespace(baseline=v1_path,
                                splits=root/'local_artifacts/reid/triplet_baseline_v1',
                                archive=archive)
    splits, meta, base = v2.load_inputs(inputs)
    pilot.require(meta['archive_manifest_sha256'] == pilot.EXPECTED_ARCHIVE_SHA256,
                  'Frozen crop archive differs from previously verified archive')
    pilot.require(len(splits['val']) == 1045 and
                  {r['game_id'] for r in splits['val']} == {'G06'} and
                  {r['game_id'] for r in splits['train']} == {'G01', 'G02', 'G03', 'G04', 'G05'},
                  'Frozen evaluation split changed')
    roster, active = eval_mod.read_g06_roster(
        root/'data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv')
    for _, _, mapping in spans:
        for team, ids_on in mapping.items():
            pilot.require(ids_on <= active, 'Pilot on-ice ID absent from active G06 roster')
            pilot.require(all(roster[pid]['team_id'].strip() == team for pid in ids_on),
                          'Pilot SIHF player/team does not match roster')
    torch, nn, F, Dataset, DataLoader, models, transforms = v2.tensor_components()
    ckpt = torch.load(checkpoint_path, map_location='cpu', weights_only=True)
    for key in ('archive_manifest_sha256', 'split_sha256'):
        pilot.require(ckpt.get(key) == meta[key], f'Frozen checkpoint {key} mismatch')
    train_ids = sorted({r['sihf_player_id'] for r in splits['train']})
    pilot.require(train_ids == ckpt.get('train_player_ids'), 'Frozen model classifier order changed')
    gallery = base.gallery_rows(splits['train'], cap=int(ckpt['gallery_cap']))
    gallery_ids = sorted({r['sihf_player_id'] for r in gallery})
    pilot.require(len(gallery_ids) == 45 and active <= set(gallery_ids),
                  'Gallery identities have changed')
    model = v2.make_reid_model(nn, F, models, num_players=len(train_ids), pretrained=False)
    model.load_state_dict(ckpt['model_state_dict'], strict=True)
    model = model.to(v2.device_for(torch)).eval()
    transform = v2.transforms_for(transforms, train=False)

    class Embedder(nn.Module):
        def __init__(self, net):
            super().__init__()
            self.net = net
        def forward(self, x):
            return self.net(x)[0]

    print('FROZEN V2: SHA checks PASS; reading G01-G05 gallery and G06 probes...', flush=True)
    with torch.inference_mode():
        dev = v2.device_for(torch)
        gal_emb = base.embeddings_for_rows(gallery, archive, Embedder(model),
                                           torch, DataLoader, Dataset, transform, dev)
        probe_emb = base.embeddings_for_rows(splits['val'], archive, Embedder(model),
                                             torch, DataLoader, Dataset, transform, dev)
        by_pid = defaultdict(list)
        for i, row in enumerate(gallery):
            by_pid[row['sihf_player_id']].append(i)
        centers = torch.stack([
            F.normalize(gal_emb[by_pid[pid]].mean(0), p=2, dim=0)
            for pid in gallery_ids
        ])
        scores = (probe_emb @ centers.T).cpu().tolist()

    validation = eval_mod.evaluate_three(scores, splits['val'], gallery_ids, active, roster)
    pilot.require(validation['Unrestricted V2 gallery']['correct1'] == 264,
                  'Cannot reproduce frozen G06 full set score 264/1045; STOP')
    matches, stats = pilot.choose_probes(splits['val'], scores, spans, boundaries)
    pilot.require(len(matches) == EXPECTED_PILOT_PROBES,
                  f'Expected same 216 G06 pilot crops, got {len(matches)}; inspect data')
    pilot.require(stats['true_id_not_in_manual_onice_set'] == 0 and
                  stats['true_id_on_opposing_team'] == 0,
                  'Manual timeline excludes a verified identity: stop before testing hard gate')
    print('FULL G06 BASELINE: 264/1045 (25.26%) reproduced.')
    print(f'G06 P1 SAME PILOT PROBES: {len(matches)} crops; '
          f'{len({item[-1] for item in matches})} unique MP4 seconds.')
    print('Color extraction opens only selected G06 pilot crop files, not G07.\n')

    acc = Counter()
    confusion = Counter()
    reasons = Counter()
    bad_gates = 0
    color_coverage = 0
    scored = 0
    correct_by_actual = Counter()
    actual_count = Counter()
    paired_changes = Counter()
    for idx, row, sim, full_onice, correct_onice, video_sec in matches:
        pilot.require(row['game_id'] == 'G06' and row['detection_class'].lower() == 'player',
                      'Non-G06 or non-skater crop passed to color test')
        true_team = TEAM_ID_TO_ABBR.get(row['team_id'].strip())
        pilot.require(true_team in ('FRI','HCD'), 'G06 pilot team not recognized')
        pred_team, info = color_from_crop(archive / row['crop_file'])
        if pred_team != 'UNKNOWN' and pred_team != true_team:
            sid = row['sihf_player_id']
            known = roster.get(sid, {})
            identity = ', '.join(f'{key}={val}' for key, val in known.items()
                                 if any(tag in key.lower() for tag in ('name', 'jersey', 'number'))
                                 and val)
            print(f'COLOR_ERROR: video_second={video_sec} game=G06 period=1 '
                  f'actual={true_team} predicted={pred_team} SIHF_ID={sid} '
                  f'crop={row["crop_file"]}', flush=True)
            print(f'             roster: {identity or "No jersey/name columns in roster"}', flush=True)
            print(f'             torso_color_fraction: FRI_BLUE={info["FRI"]:.4f} '
                  f'HCD_YELLOW={info["HCD"]:.4f}', flush=True)
        # This label is read only *after* pixel classification, and used for scoring.
        confusion[(true_team, pred_team)] += 1
        reasons[info['reason']] += 1
        actual_count[true_team] += 1
        scored += 1
        color_coverage += int(pred_team != 'UNKNOWN')
        correct_by_actual[true_team] += int(pred_team == true_team)

        elapsed = video_sec - pilot.OPENING_VIDEO_OFFSET_SEC
        span = next((span for span in spans if span[0] <= elapsed < span[1]), None)
        pilot.require(span is not None, 'Selected probe outside manual shift interval')
        ids_by_team = span[2]
        pilot.require(full_onice == set().union(*ids_by_team.values()),
                      'Shift candidate pool mismatch')
        pilot.require(correct_onice == set(ids_by_team[row['team_id']]),
                      'Oracle team candidate pool mismatch')

        # Predicted team is the ONLY source for color-based candidate selection.
        # UNKNOWN keeps all ten. A wrong hard color gate intentionally incurs an error.
        chosen_onice = (set(ids_by_team[pilot.TEAM_IDS[pred_team]])
                        if pred_team in ('FRI','HCD') else full_onice)
        chosen_roster = ({pid for pid in active if roster[pid]['team_id'].strip() ==
                         pilot.TEAM_IDS[pred_team]}
                         if pred_team in ('FRI','HCD') else active)
        truth = row['sihf_player_id']
        pilot.require(truth in full_onice and truth in active and truth in gallery_ids,
                      'Verified player missing from existing experiment pool')
        bad_gates += int(truth not in chosen_onice)
        methods = {
            'unrestricted_45': set(gallery_ids),
            'active_roster_38': active,
            'roster_plus_oracle_team': {pid for pid in active
                                        if roster[pid]['team_id'].strip() == row['team_id']},
            'roster_plus_predicted_color_team': chosen_roster,
            'ten_on_ice_oracle': full_onice,
            'ten_on_ice_plus_predicted_color_team': chosen_onice,
            'five_on_ice_plus_oracle_team': correct_onice,
        }
        predictions = {}
        for method, allowed in methods.items():
            predictions[method] = rank_top(sim, gallery_ids, allowed)
            acc[method] += int(predictions[method] == truth)
        baseline_correct = predictions['ten_on_ice_oracle'] == truth
        color_correct = predictions['ten_on_ice_plus_predicted_color_team'] == truth
        if not baseline_correct and color_correct:
            paired_changes['corrected_by_color'] += 1
        if baseline_correct and not color_correct:
            paired_changes['broken_by_color'] += 1

    pilot.require(scored == EXPECTED_PILOT_PROBES, 'Pilot probe count drifted')
    # Same exact frozen oracle baselines as 2026-11-26 evaluation output.
    for method, expected in [('unrestricted_45', 58), ('active_roster_38', 61),
                             ('roster_plus_oracle_team', 64), ('ten_on_ice_oracle', 115),
                             ('five_on_ice_plus_oracle_team', 124)]:
        pilot.require(acc[method] == expected,
                      f'Previously validated 216-probe result {method} changed: '
                      f'{acc[method]} != {expected}; STOP')
    print('JERSEY COLOR PREDICTION — G06 (NO TRUE TEAM LABEL FED TO CLASSIFIER)')
    print('  FRI: blue jersey; HCD: yellow jersey. Helmet colors are NOT used.')
    print('  Crop torso ROI x=18–82%, y=20–62%; fixed HSV thresholds; no G06 color tuning.')
    print(f'  Non-abstaining predicted-team coverage: {color_coverage}/{scored} '
          f'({color_coverage/scored:.1%})')
    print(f'  Correct team (all G06 pilot crops): '
          f'{sum(correct_by_actual.values())}/{scored} '
          f'({sum(correct_by_actual.values())/scored:.1%})')
    if color_coverage:
        print(f'  Accuracy on classified crops (excluding UNKNOWN): '
              f'{sum(correct_by_actual.values())}/{color_coverage} '
              f'({sum(correct_by_actual.values())/color_coverage:.1%})')
    for actual in ('FRI', 'HCD'):
        print(f'  Actual {actual}: total={actual_count[actual]}, '
              f'pred_FRI={confusion[(actual,"FRI")]}, '
              f'pred_HCD={confusion[(actual,"HCD")]}, '
              f'UNKNOWN={confusion[(actual,"UNKNOWN")]}')
    print(f'  Incorrect non-UNKNOWN hard team gates: {bad_gates}/{scored}')
    print(f'  Compared with ten-on-ice oracle: '
          f"{paired_changes['corrected_by_color']} corrected, "
          f"{paired_changes['broken_by_color']} new errors")
    print('\nFROZEN V2 TOP-1 — EXACT SAME 216 G06 P1 SKATER CROPS')
    order = [
        'unrestricted_45', 'active_roster_38',
        'roster_plus_oracle_team', 'roster_plus_predicted_color_team',
        'ten_on_ice_oracle', 'ten_on_ice_plus_predicted_color_team',
        'five_on_ice_plus_oracle_team',
    ]
    for method in order:
        print(f'  {method:<40} {acc[method]:>3}/{scored:<3} = '
              f'{acc[method]/scored:>6.1%}')
    print('\nINTERPRETATION')
    print('  Color uses only G06 torso pixels; not QC team labels, not shift oracle labels.')
    print('  SHIFT candidate sets still use human-annotated on-ice identities (oracle).')
    print('  UNKNOWN color prediction falls back to all ten on-ice candidates.')
    print('  Incorrect confident team colors can EXCLUDE the true SIHF player ID.')
    print('  Team classifier performance on these 216 images is diagnostic, not G07 test.')
    print('  No goalie tracks, true tracker association or shift extraction are tested.')
    print('  No checkpoints, datasets, video, FiftyOne records, or S3 files modified.')
    print('  No G07 crop images opened. All outputs are in this terminal only.')
    print('\nSTATUS: PASS — G06 color-error diagnostic completed read-only.')


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--self-test', action='store_true', help='Synthetic images only; no project data')
    parser.add_argument('--pilot-only', action='store_true', help='Check pilot CSVs, no model or images')
    parser.add_argument('--repo', type=Path, default=Path.cwd())
    parser.add_argument('--archive', type=Path,
        default=Path.home()/'Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1')
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    root = args.repo.expanduser().resolve()
    spans, boundaries = pilot.load_pilot(root)
    if args.pilot_only:
        print('STATUS: PASS — G06 timeline audited. No images/model files opened.')
        return
    archive = args.archive.expanduser().resolve()
    run_reid(root, archive, spans, boundaries)


if __name__ == '__main__':
    main()
