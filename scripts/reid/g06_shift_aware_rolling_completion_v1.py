#!/usr/bin/env python3
"""G06 Experiment 03: rolling-change-aware linemate/partner candidate ranking.

Exploratory AFTER seeing G06 Experiment 02 holdout errors. No independent new
holdout, no claims about calibrated probabilities, and no future-lineup leakage
into ranking. Reuses the original v2 role file, G06 lineup oracle, and frozen
Experiment 02 implementation without modifying any existing artifact.

From repository root (NHL-FiftyOne-3.12):
  python scripts/reid/g06_shift_aware_rolling_completion_v1.py self-test
  python scripts/reid/g06_shift_aware_rolling_completion_v1.py preflight
  python scripts/reid/g06_shift_aware_rolling_completion_v1.py run
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

EXPERIMENT_02_SCRIPT = 'scripts/reid/g06_shift_aware_next_line_prior_v1.py'
EXPERIMENT_02_SUMMARY = 'docs/reid/G06_P1_shift_aware_prior_holdout_v1_summary.json'
OUTPUT_CSV = 'docs/reid/G06_P1_rolling_change_linemate_completion_v1.csv'
OUTPUT_JSON = 'docs/reid/G06_P1_rolling_change_linemate_completion_v1_summary.json'
F_BONUS_ONE = 0.75
F_BONUS_TWO = 3.0
D_BONUS_ONE = 2.0
EXPERIMENTAL_METHODS = (
    'roster_uniform',
    'nominal_cyclic_benchmark',
    'history_only',
    'linemate_completion_only',
    'completion_plus_cyclic_when_pure',
)


def require(ok, message):
    if not ok:
        raise SystemExit('STOP: ' + str(message))


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def import_experiment_02(root: Path):
    path = root / EXPERIMENT_02_SCRIPT
    require(path.is_file(), f'Existing Experiment 02 code missing: {path}')
    spec = importlib.util.spec_from_file_location('nhl_g06_exp02_preserved', path)
    require(spec is not None and spec.loader is not None, 'Cannot load Experiment 02')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m, path


def score_new(team, unit, before, from_rank, mixed, eligible, code_by,
              nominal, method):
    """Only pre-event lineup, role metadata, and method are inputs: NO future state.

    Baseline candidates remain eligible and are NEVER hard-excluded by unit ranks.
    As more linemates of an ineligible rank are already on ice, boost the missing
    member; a mixed unit DOES NOT trigger an automatic full-line substitution.
    """
    require(method in EXPERIMENTAL_METHODS[3:], 'Unexpected new method')
    out = {}
    candidates = eligible[(team, unit)] - before
    require(bool(candidates), 'No eligible unobserved teammates')
    for jersey in candidates:
        assigned_unit, line_rank = code_by[(team, jersey)]
        require(assigned_unit == unit, 'Role metadata unit mismatch')
        already = len(before & nominal[(team, unit, line_rank)])
        if unit == 'F':
            bonus = F_BONUS_TWO if already == 2 else F_BONUS_ONE if already == 1 else 0.0
        else:
            bonus = D_BONUS_ONE if already == 1 else 0.0
        score = 1.0 + bonus
        if method == 'completion_plus_cyclic_when_pure' and not mixed and from_rank is not None:
            n = 4 if unit == 'F' else 3
            if line_rank == (from_rank % n) + 1:
                score += 1.0
        out[jersey] = score
    return out


def tie_metrics(scores, truth):
    require(truth in scores, f'True incoming skater #{truth} excluded')
    v = scores[truth]
    ahead = sum(s > v for s in scores.values())
    equal = sum(s == v for s in scores.values())
    require(equal >= 1, 'Invalid ties')
    rank = ahead + (equal + 1) / 2.0
    def credit(k):
        return max(0.0, min(1.0, (k - ahead) / equal))
    return rank, credit(3), credit(5)


def evaluate(m, eligible, code_by, nominal, events):
    train = [e for e in events if e['t'] < m.TRAIN_END]
    heldout = [e for e in events if m.TRAIN_END <= e['t'] < m.LIVE_END]
    require(len(train) == 14 and len(heldout) == 9,
            'Expected the original chronological Experiment 02 split (14 / 9)')
    require(sum(len(e['incoming']) for e in heldout) == 12,
            'Expected 12 incoming held-out players')
    counts = m.learn_history(train, code_by)
    metrics_totals = defaultdict(lambda: [0, 0., 0., 0.])
    details = []
    for e in heldout:
        team, unit, before = e['team'], e['unit'], e['before']
        base_args = {'team': team, 'unit': unit, 'before': before,
                     'from_rank': e['from_rank'], 'mixed': e['mixed']}
        for method in EXPERIMENTAL_METHODS:
            if method in EXPERIMENTAL_METHODS[:3]:
                # Use Experiment 02 directly, preserving its exact baselines.
                scores = m.candidate_scores(e, method, eligible, code_by, counts)
            else:
                scores = score_new(**base_args, eligible=eligible, code_by=code_by,
                                   nominal=nominal, method=method)
            require(set(scores) == eligible[(team, unit)] - before,
                    'Candidate exclusions detected; stop')
            ranking = sorted(scores, key=lambda i: (-scores[i], i))
            for true_jersey in sorted(e['incoming']):
                rank, rec3, rec5 = tie_metrics(scores, true_jersey)
                a = metrics_totals[method]
                a[0] += 1
                a[1] += rank
                a[2] += rec3
                a[3] += rec5
                details.append({
                    'elapsed_s': e['t'],
                    'game_clock': e['clock'],
                    'team': team,
                    'unit': unit,
                    'previous_jerseys_ORACLE': ' '.join(map(str, sorted(before))),
                    'previous_mixed': e['mixed'],
                    'previous_nominal_rank': e['from_rank'] if e['from_rank'] is not None else 'UNKNOWN',
                    'true_incoming_jersey_EVALUATION_ONLY': true_jersey,
                    'method': method,
                    'tie_adjusted_mean_rank': f'{rank:.4f}',
                    'tie_adjusted_recall_at_3_credit': f'{rec3:.4f}',
                    'tie_adjusted_recall_at_5_credit': f'{rec5:.4f}',
                    'eligible_not_current_count': len(scores),
                    'ranked_candidates_BEFORE_observing_incoming': ';'.join(
                        f'{i}:{scores[i]:.3f}' for i in ranking
                    ),
                    'true_player_kept_in_candidate_pool': True,
                    'exact_change_time_ORACLE': True,
                    'visual_presence_used': False,
                    'future_lineup_used_in_ranking': False,
                })
    metrics = {}
    for method in EXPERIMENTAL_METHODS:
        n, rank, rec3, rec5 = metrics_totals[method]
        require(n == 12, f'Wrong evaluated count for {method}')
        metrics[method] = {
            'incoming_player_cases': n,
            'mean_rank_tie_aware': round(rank / n, 4),
            'expected_recall_at_3_tie_aware': round(rec3 / n, 4),
            'expected_recall_at_5_tie_aware': round(rec5 / n, 4),
            'known_incoming_excluded': 0,
        }
    return train, heldout, metrics, details


def boundary_sensitivity(heldout, m):
    """Only flag uncertainty around oracle-recorded change clocks.

    These are NOT automatic detection of substitutions or recovered on-ice
    probabilities. They quantify how much time must be treated as uncertain if
    recorded event times differ from actual substitutions by +/- 1 or 2 s.
    """
    times = sorted({e['t'] for e in heldout})
    require(len(times) > 0, 'No heldout boundaries')
    expected = set(range(m.TRAIN_END, m.LIVE_END))
    result = {}
    for guard in (0, 1, 2):
        flagged = {t for t in expected if any(abs(t-b) <= guard for b in times)}
        result[str(guard)] = {
            'candidate_uncertain_elapsed_seconds': len(flagged),
            'heldout_elapsed_seconds': len(expected),
            'fraction': round(len(flagged) / len(expected), 4),
            'boundary_clocks_are_human_supplied': True,
            'future_player_IDs_used': False,
        }
    return times, result


def self_test():
    eligible = {('FRI', 'F'): {17, 21, 22, 23, 86, 93, 39, 61, 95, 9, 32, 97},
                ('FRI', 'D'): {3, 27, 77, 5, 12, 7}}
    nominal = {
        ('FRI', 'F', 1): frozenset((17, 21, 22)),
        ('FRI', 'F', 2): frozenset((9, 32, 97)),
        ('FRI', 'F', 3): frozenset((39, 61, 95)),
        ('FRI', 'F', 4): frozenset((23, 86, 93)),
        ('FRI', 'D', 1): frozenset((3, 27)),
        ('FRI', 'D', 2): frozenset((77, 5)),
        ('FRI', 'D', 3): frozenset((12, 7)),
    }
    code_by = {(t, p): (u, n) for (t, u, n), vals in nominal.items() for p in vals}
    before = frozenset((23, 93, 39))
    sc = score_new('FRI', 'F', before, 4, True, eligible, code_by, nominal,
                   'completion_plus_cyclic_when_pure')
    require(sc[86] > sc[17] and sc[86] > sc[21],
            'Known rolling fourth-line completion not ranked highly')
    require(len(sc) == 9 and 86 in sc and 17 in sc,
            'Must retain all candidates (no hard exclusion)')
    r, c3, c5 = tie_metrics(sc, 86)
    require((r, c3, c5) == (1., 1., 1.), 'Expected #86 top-ranked in synthetic example')
    defense = score_new('FRI', 'D', frozenset((27, 77)), None, True,
                        eligible, code_by, nominal, 'linemate_completion_only')
    require(defense[3] == defense[5] and defense[3] > defense[12],
            'Mixed defensive pair must favor both possible missing partners equally')
    require(set(defense) == {3,5,12,7}, 'No eligible defenseman may be discarded')
    require(tie_metrics({1:1., 2:1., 3:1., 4:1.}, 2) == (2.5, 0.75, 1.0),
            'Tie-aware credit incorrect')
    print('PASS: Synthetic rolling-forward, mixed-defense, tie-aware and no-hard-exclusion tests.')
    print('No G06 source files opened, no files created.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('preflight', 'run', 'self-test'))
    parser.add_argument('--repo', type=Path, default=Path.cwd())
    args = parser.parse_args()
    if args.command == 'self-test':
        self_test()
        return
    root = args.repo.expanduser().resolve()
    m, script_path = import_experiment_02(root)
    paths, eligible, code_by, nominal, spans, skipped = m.load_inputs(root)
    events = m.events_from_spans(spans, nominal)
    train, heldout, metrics, details = evaluate(m, eligible, code_by, nominal, events)
    require(len(details) == 12 * len(EXPERIMENTAL_METHODS),
            'Unexpected number of heldout detail records')
    # Compare to the original committed experiment, not a silently changed copy.
    original_summary = root / EXPERIMENT_02_SUMMARY
    require(original_summary.is_file(), 'Missing committed Experiment 02 summary')
    with original_summary.open(encoding='utf-8') as f:
        previous = json.load(f)
    require(previous['experiment'] == 'G06_P1_shift_aware_prior_holdout_v1',
            'Unexpected Experiment 02 provenance')
    for p in paths.values():
        key = str(p.relative_to(root))
        require(previous['source_sha256'][key] == digest(p),
                f'Source changed since Experiment 02: {key}')
    for method in EXPERIMENTAL_METHODS[:3]:
        old = previous['metrics'][method]
        new = metrics[method]
        require(old['incoming_jersey_observations'] == new['incoming_player_cases'] and
                abs(old['mean_rank_tie_aware'] - new['mean_rank_tie_aware']) < 0.00011 and
                abs(old['expected_recall_at_3_tie_aware'] - new['expected_recall_at_3_tie_aware']) < 0.00011 and
                abs(old['expected_recall_at_5_tie_aware'] - new['expected_recall_at_5_tie_aware']) < 0.00011,
                f'Experiment 02 baseline drift: {method}')
    change_times, sensitivity = boundary_sensitivity(heldout, m)
    print('G06 — EXPERIMENT 03: ROLLING LINE COMPLETION / UNCERTAIN BOUNDARIES')
    print('=' * 76)
    print('Input integrity: original Experiment 02 baselines / role CSV / lineup CSV: PASS')
    print('Training 0–89s, exploratory evaluation on previously inspected 90–150s holdout.')
    print('Known on-ice unit and change time = HUMAN ORACLE, not automatic inference.')
    print('All other eligible same-team unit candidates retained; no hard line gate.')
    print('New rankings use only BEFORE lineup + nominal roles, not future entrants.')
    print(f'Original unit changes: {len(train)} train, {len(heldout)} evaluated; 12 incoming-player cases.')
    print('\nMETHOD                                  MEAN RANK   RECALL@3   RECALL@5')
    for method, value in metrics.items():
        print(f"{method:<43} {value['mean_rank_tie_aware']:>6.2f}      "
              f"{value['expected_recall_at_3_tie_aware']:.1%}      "
              f"{value['expected_recall_at_5_tie_aware']:.1%}")
    print('\nBoundary-time sensitivity (held-out clock seconds flagged uncertain):')
    for guard in ('0', '1', '2'):
        item = sensitivity[guard]
        print(f"  +/-{guard}s: {item['candidate_uncertain_elapsed_seconds']}/"
              f"{item['heldout_elapsed_seconds']} seconds")
    print('\nAll new results are exploratory: holdout failures were examined before design.')
    print('No shift inferred from camera visibility; no calibrated probabilities.')
    print('No video, model, FiftyOne or G07 accessed.')
    if args.command == 'preflight':
        print('STATUS: PASS — read-only preflight, no files created.')
        return
    out_csv, out_json = root / OUTPUT_CSV, root / OUTPUT_JSON
    require(not out_csv.exists() and not out_json.exists(), 'Output already exists; refusing overwrite')
    summary = {
        'experiment': 'G06_P1_rolling_change_linemate_completion_v1',
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'experiment02_reference': EXPERIMENT_02_SUMMARY,
        'source_sha256': {str(p.relative_to(root)): digest(p) for p in paths.values()},
        'experiment02_script_sha256': digest(script_path),
        'experiment02_summary_sha256': digest(original_summary),
        'train_elapsed_half_open': [0, 90],
        'exploratory_holdout_elapsed_half_open': [90, 151],
        'prior_holdout_errors_were_reviewed_before_experiment03': True,
        'scored_incoming_players': 12,
        'methods': {
            'roster_uniform': 'Direct preserved Experiment 02 method',
            'nominal_cyclic_benchmark': 'Direct preserved Experiment 02 method',
            'history_only': 'Direct preserved Experiment 02 method',
            'linemate_completion_only': f'Forward: 1 present -> +{F_BONUS_ONE}, 2 -> +{F_BONUS_TWO}; defense: 1 -> +{D_BONUS_ONE}. No exclusions.',
            'completion_plus_cyclic_when_pure': 'Completion bonus plus +1 next-rank bonus ONLY if before unit is a pure nominal line or pair',
        },
        'metrics': metrics,
        'human_event_clock_boundaries_elapsed_s': change_times,
        'human_clock_boundary_uncertainty_sensitivity': sensitivity,
        'caveats': [
            'An exploratory diagnostic after examining the original G06 holdout; not a fresh held-out performance claim',
            'Previous lineup and occurrence/exact time of unit change are human oracle inputs, not inferred from video',
            'True incoming jersey/after lineup is ONLY accessed for scoring, not candidate ranking',
            'Line roles are nominal and may differ from actual on-ice combinations',
            'Timing tolerance counts uncertain seconds around human clock boundaries; does not estimate player shift times',
            'All same-team role-unit candidates remain; no hard player exclusion',
            'No inference that absence from broadcast view means OFF ICE',
            'Tie-aware Recall@3 and @5 are fractional candidate-ranking diagnostics, not calibrated probability',
            'Small correlated events from one opening segment; G07 strictly untouched',
        ],
    }
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open('x', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(details[0]))
        writer.writeheader()
        writer.writerows(details)
    with out_json.open('x', encoding='utf-8') as f:
        json.dump(summary, f, indent=2)
        f.write('\n')
    print('\nPASS — new versioned Experiment 03 results written:')
    print('  ', OUTPUT_CSV)
    print('  ', OUTPUT_JSON)
    print('All historical inputs and Experiment 01/02 outputs unchanged.')


if __name__ == '__main__':
    main()
