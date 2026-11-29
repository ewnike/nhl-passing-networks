#!/usr/bin/env python3
"""G06 P1 controlled ON-ICE identity candidate experiment (read-only).

Question: On the SAME clean G06 skater crops and SAME frozen V2 scores,
how much does the manual first-151-second on-ice lineup reduce top-1 errors?

This is an ORACLE research diagnostic, not a deployable shift estimator.
Default evaluation is limited to the first 151 seconds of running game clock,
where (game elapsed + 3) matches the manual MP4 clock prior to first whistle.
One incomplete substitution interval and +-1 sec near each shift boundary are
excluded to avoid hard-filtering an identity based on approximate transition times.

Loads G01-G05 gallery and G06 validation only. NEVER opens G07 crop images.
Does not train, edit, create or overwrite any files; results go to stdout.

Place in repo scripts/reid/ together with the included data/pilots/G06_P1/*.csv.
From the repo root (in NHL-FiftyOne-3.12 Python environment), run:
    python -u scripts/reid/evaluate_g06_p1_onice_oracle_v1.py

To inspect timeline coverage without reading model/image files:
    python -u scripts/reid/evaluate_g06_p1_onice_oracle_v1.py --pilot-only
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import re
from collections import Counter, defaultdict
from pathlib import Path

EXPECTED_V2_SHA256 = 'e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809'
EXPECTED_ARCHIVE_SHA256 = 'c4760bcd303208cfa8f254fc629c14c0208db2f8be597393110a902b48ee24d8'
FIRST_WHISTLE_ELAPSED_SEC = 151
OPENING_VIDEO_OFFSET_SEC = 3
TEAM_IDS = {'FRI': '103138', 'HCD': '101151'}
# Validated by previous research record: G06 P1 sampled frame_000138 == MP4 t=137s.
# A conservative one-second boundary exclusion accounts for human event timing.
BOUNDARY_GUARD_SEC = 1
FRAME_PATTERN = re.compile(r'frame_(\d+)\.(?:jpe?g|png)$', re.I)


def require(test, message):
    if not test:
        raise SystemExit('STOP: ' + message)


def rows_csv(path):
    require(path.is_file(), f'Missing pilot data: {path}')
    with path.open(newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def load_module(path, name):
    require(path.is_file(), f'Missing existing V2 evaluation dependency: {path}')
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, f'Could not load: {path}')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def file_hash(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(4*1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def jersey_nums(value):
    numbers = re.findall(r'#(\d+)', value)
    return [str(int(n)) for n in numbers]


def load_pilot(root):
    data = root / 'data/pilots/G06_P1'
    fri = rows_csv(data / 'G06_P1_FRI_events_v3.csv')
    hcd = rows_csv(data / 'G06_P1_HCD_events_v3.csv')
    intervals = rows_csv(data / 'G06_P1_candidate_matchup_intervals_v3.csv')
    anchors = rows_csv(data / 'G06_P1_synchronization_anchors_v3.csv')
    require(len(fri) == 41 and len(hcd) == 49 and len(intervals) == 24,
            'Pilot row counts changed; expected 41 FRI, 49 HCD, 24 intervals')
    anchor_by_event = {r['event']: r for r in anchors}
    require(anchor_by_event['opening_faceoff']['video_sec'] == '3' and
            anchor_by_event['first_whistle']['video_sec'] == '154' and
            anchor_by_event['first_whistle']['game_elapsed_sec'] == '151',
            'First live-segment clock anchors disagree with 3-second offset')
    identity = {}
    for row in fri + hcd:
        require(row['game'] == 'G06' and str(row['period']) == '1',
                'Unexpected pilot game/period')
        key = (row['team'], str(int(row['jersey'])))
        pid = row['sihf_player_id'].strip()
        if pid:
            require(not identity.get(key) or identity[key] == pid,
                    f'Conflicting SIHF identities for jersey {key}')
            identity[key] = pid
    result = []
    current = 0
    uncertain = 0
    all_edges = set()
    for row in intervals:
        start, end = int(row['start_elapsed_sec']), int(row['end_elapsed_sec'])
        require(start == current and 0 < end <= 180,
                f'Pilot intervals noncontiguous at {start}, expected {current}')
        current = end
        all_edges.update((start, end))
        if start >= FIRST_WHISTLE_ELAPSED_SEC:
            continue  # NOT clock-aligned through whistles/replays
        require(end <= FIRST_WHISTLE_ELAPSED_SEC,
                'Interval unexpectedly crosses first whistle')
        status = row['status']
        if status.startswith('incomplete_transition'):
            uncertain += end - start
            continue
        require(status == 'candidate_5v5_from_manual_log' and
                row['FRI_skater_count'] == '5' and row['HCD_skater_count'] == '5',
                f'Unverified or incomplete first-segment interval: {row}')
        ids_by_team = {}
        for team in ('FRI', 'HCD'):
            jerseys = (jersey_nums(row[f'{team}_forward_jerseys']) +
                       jersey_nums(row[f'{team}_defense_jerseys']))
            require(len(jerseys) == 5 and len(set(jerseys)) == 5,
                    f'Incorrect number of skaters for {team} at {start}')
            keys = [(team, jersey) for jersey in jerseys]
            require(all(key in identity for key in keys),
                    f'Missing identity for {team} on-ice jersey(s): {keys}')
            ids_by_team[TEAM_IDS[team]] = frozenset(identity[key] for key in keys)
            require(len(ids_by_team[TEAM_IDS[team]]) == 5,
                    f'Duplicate identity for {team} at {start}')
        result.append((start, end, ids_by_team))
    require(current == 180, f'Expected exactly 180 elapsed game seconds, got {current}')
    require(uncertain == 1, f'Expected one unscored 18:43–18:42 transition, got {uncertain}')
    print('PILOT INPUT AUDIT')
    print(f'  FRI events: {len(fri)} | HCD events: {len(hcd)} | total: {len(fri)+len(hcd)}')
    print(f'  Game-time coverage: {current} sec (20:00 to 17:00)')
    print(f'  Fully specified ten-skater state: 179/180 seconds (one 1-sec incomplete substitution transition)')
    print(f'  Primary Re-ID scoring window: first {FIRST_WHISTLE_ELAPSED_SEC} running seconds (MP4 00:03–02:34)')
    print('  Later 29 sec not scored: video/game-clock mapping crosses two stoppages')
    print('  Candidate pool per fully specified instant: 10 skaters total; 5 on known team')
    print('  Method: manual shifts are an ORACLE, not obtained automatically from the video')
    print()
    # Only internal boundaries before first whistle need timing tolerance; missing batch 77-78 guarded separately.
    boundaries = {point for point in all_edges if 0 < point < FIRST_WHISTLE_ELAPSED_SEC}
    return result, boundaries


def map_frame(row):
    if str(row['period']).strip() not in ('1', 'P1', 'p1'):
        return None, 'other_period'
    source_path = str(row.get('source_image', ''))
    name = source_path.replace('\\', '/').rsplit('/', 1)[-1]
    m = FRAME_PATTERN.fullmatch(name)
    if not m:
        return None, 'no_sample_frame_number'
    idx = int(m.group(1))
    if idx < 1:
        return None, 'invalid_sample_frame_number'
    # For G06 P1 sample frame_000138 is 137.0 sec in the user-confirmed source video.
    return idx - 1, ''


def choose_probes(probes, scores, spans, boundaries):
    stats = Counter()
    included = []
    for i, row in enumerate(probes):
        video_sec, reason = map_frame(row)
        if video_sec is None:
            stats[reason] += 1
            continue
        elapsed = video_sec - OPENING_VIDEO_OFFSET_SEC
        if elapsed < 0 or elapsed >= FIRST_WHISTLE_ELAPSED_SEC:
            stats['outside_first_live_segment'] += 1
            continue
        if any(abs(elapsed - t) <= BOUNDARY_GUARD_SEC for t in boundaries):
            stats['near_substitution_or_interval_boundary'] += 1
            continue
        span = next((part for part in spans if part[0] <= elapsed < part[1]), None)
        if span is None:
            stats['incomplete_18_43_transition'] += 1
            continue
        _, _, ids_by_team = span
        actual = row['sihf_player_id']
        team = row['team_id'].strip()
        if team not in ids_by_team:
            stats['unknown_team'] += 1
            continue
        # Only evaluate outfield skaters: two goalie identities are not part of a five-skater set.
        if row['detection_class'].lower().strip() != 'player':
            stats['not_skater_detection'] += 1
            continue
        full_pool = set().union(*ids_by_team.values())
        if actual not in full_pool:
            stats['true_id_not_in_manual_onice_set'] += 1
            # Do NOT silently score a false hard constraint as a valid prediction.
            # Preserve this count and review it before treating any result as deployable.
            continue
        if actual not in ids_by_team[team]:
            stats['true_id_on_opposing_team'] += 1
            continue
        included.append((i, row, scores[i], full_pool, set(ids_by_team[team]), video_sec))
        stats['scored_clean_skater_crops'] += 1
    return included, stats


def metrics(rows, ids, active, roster):
    n = len(rows)
    correct = Counter()
    firsts = []
    for probe_index, row, score, full_pool, own_team_pool, video_sec in rows:
        truth = row['sihf_player_id']
        team = row['team_id']
        allowed = {
            'unrestricted_45': set(ids),
            'active_roster_38': active,
            'roster_plus_oracle_team': {pid for pid in active if roster[pid]['team_id'].strip() == team},
            'ten_on_ice_oracle': full_pool,
            'five_on_ice_plus_oracle_team': own_team_pool,
        }
        predictions = {}
        for label, pool in allowed.items():
            require(truth in pool, f'True player missing from {label}; data error')
            rank = sorted((i for i, pid in enumerate(ids) if pid in pool),
                          key=lambda i: (-float(score[i]), ids[i]))
            require(rank, f'Empty candidate pool: {label}')
            pred = ids[rank[0]]
            predictions[label] = pred
            correct[label] += int(pred == truth)
        firsts.append((row, video_sec, predictions))
    require(n > 0, 'No eligible G06 P1 skater crops: inspect source_image frame convention and pilot coverage')
    labels = ['unrestricted_45', 'active_roster_38', 'roster_plus_oracle_team',
              'ten_on_ice_oracle', 'five_on_ice_plus_oracle_team']
    # Only compare NESTED candidate sets. Team-oracle (19 same-team players)
    # versus 10 on-ice skaters (both teams) are not nested, so either can win.
    nested_tests = [
        ('unrestricted_45', 'active_roster_38'),
        ('active_roster_38', 'roster_plus_oracle_team'),
        ('active_roster_38', 'ten_on_ice_oracle'),
        ('roster_plus_oracle_team', 'five_on_ice_plus_oracle_team'),
        ('ten_on_ice_oracle', 'five_on_ice_plus_oracle_team'),
    ]
    for earlier, later in nested_tests:
        require(correct[later] >= correct[earlier],
                f'An eligible nested candidate filter reduced accuracy ({earlier} -> {later}); investigate')
    print('FROZEN V2 Re-ID: SAME G06 PILOT SKATER CROPS, FIVE CANDIDATE SETS')
    print(f'  Scored crop detections: {n} | unique MP4 seconds: {len(set(r[-1] for r in rows))}')
    print('  Comparisons use exactly the same probe images and frozen similarity scores.')
    print('  ORACLE team = true QC label, not a deployed team classifier.')
    print('  ORACLE on-ice = human-recorded shift ledger, not automatically extracted shifts.\n')
    for label in labels:
        print(f'  {label:<31} {correct[label]:>4}/{n:<4} = {correct[label]/n:>6.1%}')
    original = labels[0]
    print('\n  Errors corrected vs unrestricted:')
    for label in labels[1:]:
        repaired = sum(p[original] != row['sihf_player_id'] and p[label] == row['sihf_player_id']
                       for row, sec, p in firsts)
        print(f'  {label:<31} {repaired:>4} corrected errors')
    print('\n  INTERPRETATION: improvement proves the manually supplied *candidate set* helps')
    print('  on this selected subset. It does not yet prove automatic shift inference or')
    print('  robust track->identity association. Images may share sampled seconds.')
    print('  A goalie or a bench/replay image must NOT be forced into a ten-skater pool.')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--pilot-only', action='store_true', help='Audit the pilot CSVs without torch/model/archive')
    p.add_argument('--repo', type=Path, default=Path.cwd())
    p.add_argument('--archive', type=Path,
        default=Path.home() / 'Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1')
    args = p.parse_args()
    root = args.repo.expanduser().resolve()
    spans, boundaries = load_pilot(root)
    if args.pilot_only:
        print('STATUS: PASS — timeline audited. No model or images opened, no files modified.')
        return
    eval_module = load_module(root / 'scripts/reid/evaluate_reid_v2_g06_roster_toi_v1.py',
                              'nhl_existing_g06_eval')
    v2_path = root / 'scripts/reid/reid_pk_batchhard_v2.py'
    v1_path = root / 'scripts/reid/reid_triplet_baseline_v1.py'
    v2 = load_module(v2_path, 'nhl_frozen_reid_v2')
    checkpoint_path = root / 'local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt'
    require(checkpoint_path.is_file(), f'Missing frozen V2 checkpoint: {checkpoint_path}')
    require(file_hash(checkpoint_path) == EXPECTED_V2_SHA256,
            'Checkpoint SHA-256 changed; will not score a different model')
    inputs = argparse.Namespace(baseline=v1_path, splits=root/'local_artifacts/reid/triplet_baseline_v1',
                                archive=args.archive.expanduser().resolve())
    splits, meta, base = v2.load_inputs(inputs)
    require(meta['archive_manifest_sha256'] == EXPECTED_ARCHIVE_SHA256,
            'Source archive manifest differs from verified original')
    require(len(splits['val']) == 1045 and
            {r['game_id'] for r in splits['val']} == {'G06'} and
            {r['game_id'] for r in splits['train']} == {'G01','G02','G03','G04','G05'},
            'Frozen train/val games or counts changed')
    roster, active = eval_module.read_g06_roster(root/'data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv')
    for _, _, mapping in spans:
        for team, player_ids in mapping.items():
            require(player_ids <= active, 'On-ice pilot skater missing from G06 roster/positive TOI')
            require(all(roster[pid]['team_id'].strip() == team for pid in player_ids),
                    'Pilot ID/team disagrees with SIHF roster')
    for row in splits['val']:
        require(row['sihf_player_id'] in active, 'G06 true identity excluded by active roster')
        require(roster[row['sihf_player_id']]['team_id'].strip() == row['team_id'].strip(),
                'G06 validation team disagrees with SIHF roster')
    torch, nn, F, Dataset, DataLoader, models, transforms = v2.tensor_components()
    checkpoint = torch.load(checkpoint_path, map_location='cpu', weights_only=True)
    for field in ('archive_manifest_sha256', 'split_sha256'):
        require(checkpoint.get(field) == meta[field], f'Frozen checkpoint {field} mismatch')
    train_ids = sorted({r['sihf_player_id'] for r in splits['train']})
    require(train_ids == checkpoint.get('train_player_ids'), 'Model player index ordering changed')
    gallery = base.gallery_rows(splits['train'], cap=int(checkpoint['gallery_cap']))
    probes = splits['val']
    gallery_ids = sorted({r['sihf_player_id'] for r in gallery})
    require(len(gallery_ids) == 45 and active <= set(gallery_ids),
            'Train-gallery identities no longer match prior validated 45')
    model = v2.make_reid_model(nn, F, models, num_players=len(train_ids), pretrained=False)
    model.load_state_dict(checkpoint['model_state_dict'], strict=True)
    device = v2.device_for(torch)
    model = model.to(device).eval()
    transform = v2.transforms_for(transforms, train=False)

    class Embedder(nn.Module):
        def __init__(self, net):
            super().__init__()
            self.net = net
        def forward(self, images):
            return self.net(images)[0]

    print('FROZEN MODEL AND G06 SPLIT: SHA CHECKS PASS. Computing embeddings...', flush=True)
    with torch.inference_mode():
        gal_emb = base.embeddings_for_rows(gallery, inputs.archive, Embedder(model),
                                           torch, DataLoader, Dataset, transform, device)
        probe_emb = base.embeddings_for_rows(probes, inputs.archive, Embedder(model),
                                             torch, DataLoader, Dataset, transform, device)
        by_pid = defaultdict(list)
        for i, row in enumerate(gallery):
            by_pid[row['sihf_player_id']].append(i)
        centers = torch.stack([
            F.normalize(gal_emb[by_pid[pid]].mean(0), p=2, dim=0)
            for pid in gallery_ids
        ])
        scores = (probe_emb @ centers.T).cpu().tolist()
    all_g06 = eval_module.evaluate_three(scores, probes, gallery_ids, active, roster)
    require(all_g06['Unrestricted V2 gallery']['correct1'] == 264,
            'Full G06 baseline did not reproduce 264/1045; stop')
    print('Full G06 baseline reproduced: 264/1045 (25.26%).')
    matched, stats = choose_probes(probes, scores, spans, boundaries)
    print('\nPILOT IMAGE ELIGIBILITY')
    for label, count in stats.most_common():
        print(f'  {label:<39} {count:>4}')
    coverage_problem = stats['true_id_not_in_manual_onice_set'] + stats['true_id_on_opposing_team']
    print(f'  Manual candidate pool excludes true QC identity in {coverage_problem} candidate frames;')
    print('  excluded samples MUST be audited before using hard time gates operationally.')
    print('  Assumed sampled-frame convention: frame_000138.jpg = MP4 second 137.')
    print('  No G07 crop JPEG files opened. No image/video/source/FO/S3 files modified.\n')
    metrics(matched, gallery_ids, active, roster)
    print('\nSTATUS: PASS — read-only pilot-scoped oracle candidate experiment completed.')


if __name__ == '__main__':
    main()
