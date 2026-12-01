#!/usr/bin/env python3
"""G06 Experiment 02: causal, offline next-line / next-pair prior comparison.

No inference or online detection. The *previous* reviewed lineup and timing of a
substitution are supplied as ORACLE context; incoming players remain hidden until
scoring. Training uses only earlier (<90 s elapsed) events; 90–151 s is held out.
No camera visibility, image crops, G07, network, FiftyOne or model files accessed.

Usage (from nhl-passing-networks root):
  python -u scripts/reid/g06_shift_aware_next_line_prior_v1.py preflight
  python -u scripts/reid/g06_shift_aware_next_line_prior_v1.py run
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

TRAIN_END = 90       # 20:00 through 18:30 elapsed game time is history-only
LIVE_END = 151       # verified first-whistle boundary, no later MP4 offset assumed
TEAM_IDS = {"HCD": "101151", "FRI": "103138"}
UNITS = {"F": ("LW", "C", "RW"), "D": ("LD", "RD")}
FILES = {
    "roles": "data/pilots/G06_P1/G06_player_linemates_roles_TOI_template_v2.csv",
    "roster": "data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv",
    "intervals": "data/pilots/G06_P1/G06_P1_candidate_matchup_intervals_v3.csv",
    "anchors": "data/pilots/G06_P1/G06_P1_synchronization_anchors_v3.csv",
}
OUT_CSV = "docs/reid/G06_P1_shift_aware_prior_holdout_v1.csv"
OUT_JSON = "docs/reid/G06_P1_shift_aware_prior_holdout_v1_summary.json"


def require(test, why):
    if not test:
        raise SystemExit("STOP: " + why)


def read_csv(path):
    require(path.is_file(), f"Missing input {path}")
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for b in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def nums(s):
    return frozenset(int(n) for n in re.findall(r"#(\d+)", s))


def load_inputs(root):
    paths = {k: root / v for k, v in FILES.items()}
    roles, roster, intervals, anchors = (read_csv(paths[k]) for k in FILES)
    require(len(roles) == 44, f"Expected 44 role rows, got {len(roles)}")
    dressed = [r for r in roster if r["research_game_id"] == "G06" and r["dressed"].upper() == "TRUE"]
    require(len(dressed) == 44, "Expected 44 dressed G06 roster rows")
    by_roster = {(str(r["team_id"]), str(r["player_id"])): r for r in dressed}
    require(len(by_roster) == 44, "Duplicate official G06 SIHF identity")

    roster_numbers = set()
    code_by = {}
    nominal = {}
    eligible = {}
    for team, team_id in TEAM_IDS.items():
        for unit, positions in UNITS.items():
            n = 4 if unit == "F" else 3
            eligible[(team, unit)] = set()
            for rank in range(1, n + 1):
                members = []
                for pos in positions:
                    hits = [r for r in roles if str(r["team_id"]) == team_id
                            and r["game_line_role"].strip() == f"{pos}{rank}"]
                    require(len(hits) == 1, f"Missing/duplicate role {team} {pos}{rank}")
                    r = hits[0]
                    jersey, pid = int(r["player_number"]), r["sihf_player_id"]
                    official = by_roster.get((team_id, pid))
                    require(official is not None and int(official["player_jersey"]) == jersey,
                            f"Roster/role discrepancy for {team} #{jersey}")
                    require(r["participation_status"] == "positive_TOI_reported_in_prior_G06_research",
                            f"Unexpected role participation status for {team} #{jersey}")
                    key = (team, jersey)
                    require(key not in roster_numbers, f"Duplicate player jersey {key}")
                    roster_numbers.add(key)
                    code_by[key] = (unit, rank)
                    eligible[(team, unit)].add(jersey)
                    members.append(jersey)
                nominal[(team, unit, rank)] = frozenset(members)
    require(len(code_by) == 36, "Expected 36 active non-goalie roles")
    require(sum(r["game_line_role"] == "Goalie" for r in roles) == 2,
            "Expected 2 goalie role rows")
    require(sum(not r["game_line_role"].strip() for r in roles) == 6,
            "Expected 6 unranked zero-TOI role rows")
    require(len(intervals) == 24, "Unexpected count of manually reviewed intervals")
    require(len(anchors) == 7, "Unexpected clock anchor count")
    a = {r["event"]: r for r in anchors}
    require(a["opening_faceoff"]["video_sec"] == "3" and
            a["first_whistle"]["video_sec"] == "154" and
            a["first_whistle"]["game_elapsed_sec"] == "151",
            "Opening clock anchors differ from validated source")

    spans = []
    expected_start = 0
    skipped = []
    for r in intervals:
        start, end = int(r["start_elapsed_sec"]), int(r["end_elapsed_sec"])
        require(start == expected_start and end > start, "Noncontiguous/invalid lineup intervals")
        expected_start = end
        if start >= LIVE_END:
            continue
        require(end <= LIVE_END, "Lineup interval crosses first whistle")
        if r["status"] != "candidate_5v5_from_manual_log":
            skipped.append((start, end, r["status"]))
            continue
        state = {}
        for team in TEAM_IDS:
            for unit in UNITS:
                field = f"{team}_{'forward' if unit == 'F' else 'defense'}_jerseys"
                members = nums(r[field])
                require(len(members) == len(UNITS[unit]), f"Incorrect {team} {unit} count at {start}")
                require(members <= eligible[(team, unit)], f"Unknown {team} {unit} jersey at {start}")
                state[(team, unit)] = members
        spans.append((start, end, r["start_game_clock"], state))
    require(expected_start == 180, "Expected 180 s manual shift coverage")
    require(skipped == [(77, 78, "incomplete_transition_do_not_score")],
            "Unexpected uncertain interval; no invented lineup permitted")
    require(len(spans) == 20 and sum(end - start for start, end, *_ in spans) == 150,
            "Expected 20 fully specified intervals totaling 150 s")

    return paths, eligible, code_by, nominal, spans, skipped


def dominant_rank(team, unit, current, nominal):
    count = 4 if unit == "F" else 3
    matches = [(len(current & nominal[(team, unit, rank)]), rank)
               for rank in range(1, count + 1)]
    best = max(x for x, _ in matches)
    top = [r for n, r in matches if n == best]
    # Mixed pair with one player from each nominal pair is ambiguous.
    if len(top) != 1 or best < 2:
        return None
    return top[0]


def events_from_spans(spans, nominal):
    events = []
    for prior, latter in zip(spans, spans[1:]):
        if prior[1] != latter[0]:
            continue  # Do not score across the incomplete 18:43–18:42 second.
        t, game_clock = latter[0], latter[2]
        for team in TEAM_IDS:
            for unit in UNITS:
                prev, now = prior[3][(team, unit)], latter[3][(team, unit)]
                if prev == now:
                    continue
                incoming, outgoing = now - prev, prev - now
                require(bool(incoming) and len(incoming) == len(outgoing),
                        f"Unexpected roster count at change {t}")
                events.append({"t": t, "clock": game_clock, "team": team,
                               "unit": unit, "before": prev, "after": now,
                               "incoming": incoming, "outgoing": outgoing,
                               "from_rank": dominant_rank(team, unit, prev, nominal),
                               "mixed": prev not in [nominal[(team, unit, r)]
                                                     for r in range(1, 5 if unit == 'F' else 4)]})
    require(len(events) == 23, f"Expected 23 complete-interval unit changes; got {len(events)}")
    return events


def learn_history(train_events, code_by):
    global_counts = Counter()
    conditional_counts = Counter()
    for e in train_events:
        for number in e["incoming"]:
            unit, rank = code_by[(e["team"], number)]
            require(unit == e["unit"], "Role unit mismatch during training")
            global_counts[(e["team"], unit, rank)] += 1
            if e["from_rank"] is not None:
                conditional_counts[(e["team"], unit, e["from_rank"], rank)] += 1
    return global_counts, conditional_counts


def candidate_scores(e, method, eligible, code_by, counts):
    team, unit = e["team"], e["unit"]
    out = {}
    count = 4 if unit == "F" else 3
    for player in eligible[(team, unit)] - e["before"]:
        _, rank = code_by[(team, player)]
        score = 1.0
        if method == "nominal_cyclic_benchmark" and e["from_rank"] is not None:
            # This deliberately naive benchmark does NOT assert universal line ordering.
            if rank == (e["from_rank"] % count) + 1:
                score += 1.0
        elif method == "history_only":
            glob, cond = counts
            score += 0.75 * glob[(team, unit, rank)]
            if e["from_rank"] is not None:
                score += 1.5 * cond[(team, unit, e["from_rank"], rank)]
        out[player] = score
    return out


def rank_stats(scores, target, k):
    """Tie-aware expected rank and expected top-k membership; no jersey-number tie advantage."""
    actual = scores[target]
    above = sum(v > actual for v in scores.values())
    equal = sum(v == actual for v in scores.values())
    mean_rank = above + (equal + 1) / 2.0
    topk = max(0.0, min(1.0, (k - above) / equal))
    return mean_rank, topk


def evaluate(eligible, code_by, nominal, events):
    train = [e for e in events if e["t"] < TRAIN_END]
    test = [e for e in events if TRAIN_END <= e["t"] < LIVE_END]
    require(train and test, "Chronological split must contain train and held-out events")
    counts = learn_history(train, code_by)  # frozen; never includes >=90 s outcomes
    methods = ("roster_uniform", "nominal_cyclic_benchmark", "history_only")
    evaluations = Counter()
    details = []
    for e in test:
        for method in methods:
            scores = candidate_scores(e, method, eligible, code_by, counts)
            require(e["incoming"] <= scores.keys(), "Incoming skater excluded from baseline candidate pool")
            for player in sorted(e["incoming"]):
                mean_rank, top3 = rank_stats(scores, player, 3)
                _, top5 = rank_stats(scores, player, 5)
                key = method
                evaluations[(key, "incoming")] += 1
                evaluations[(key, "rank_sum")] += mean_rank
                evaluations[(key, "recall3_sum")] += top3
                evaluations[(key, "recall5_sum")] += top5
                details.append({
                    "elapsed_s": e["t"], "game_clock": e["clock"],
                    "team": e["team"], "unit": e["unit"],
                    "from_nominal_rank": e["from_rank"] if e["from_rank"] is not None else "UNKNOWN",
                    "before_was_mixed": e["mixed"],
                    "before_jerseys": " ".join(map(str, sorted(e["before"]))),
                    "observed_incoming_jersey_EVALUATION_ONLY": player,
                    "method": method, "mean_rank_tie_aware": f"{mean_rank:.4f}",
                    "expected_top3_credit_tie_aware": f"{top3:.4f}",
                    "expected_top5_credit_tie_aware": f"{top5:.4f}",
                    "eligible_not_current_count": len(scores),
                    "ranked_candidates_before_observing_incoming": ";".join(
                        f"{p}:{scores[p]:.3f}" for p in sorted(scores, key=lambda k: (-scores[k], k))
                    ),
                    "model_knows_exact_change_time": True,
                    "prior_current_lineup_is_human_oracle": True,
                })
    metrics = {}
    for method in methods:
        n = evaluations[(method, "incoming")]
        metrics[method] = {
            "incoming_jersey_observations": n,
            "mean_rank_tie_aware": round(evaluations[(method, "rank_sum")] / n, 4),
            "expected_recall_at_3_tie_aware": round(evaluations[(method, "recall3_sum")] / n, 4),
            "expected_recall_at_5_tie_aware": round(evaluations[(method, "recall5_sum")] / n, 4),
        }
    return train, test, metrics, details


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=("preflight", "run", "self-test"))
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    args = ap.parse_args()
    if args.command == "self-test":
        # Test identity independence, tie-aware credits, and no future observations in history.
        r, c = rank_stats({1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0}, 2, 3)
        require(r == 2.5 and c == 0.75, "Tie handling broken")
        e = {"t": 12, "team": "HCD", "unit": "F", "incoming": {36}, "from_rank": 2}
        g, h = learn_history([e], {("HCD", 36): ("F", 4)})
        require(g[("HCD", "F", 4)] == 1 and h[("HCD", "F", 2, 4)] == 1,
                "History counting broken")
        require(rank_stats({1: 2.0, 2: 1.0}, 1, 1) == (1.0, 1.0), "Ranking broken")
        print("PASS: Synthetic tie-aware ranking / prior-count tests. No files created.")
        return
    root = args.repo.expanduser().resolve()
    paths, eligible, code_by, nominal, spans, skipped = load_inputs(root)
    events = events_from_spans(spans, nominal)
    train, test, metrics, details = evaluate(eligible, code_by, nominal, events)
    counts = {"train_unit_change_events": len(train),
              "heldout_unit_change_events": len(test),
              "train_incoming_players": sum(len(e["incoming"]) for e in train),
              "heldout_incoming_players": sum(len(e["incoming"]) for e in test),
              "heldout_mixed_prior_unit_events": sum(bool(e["mixed"]) for e in test),
              "heldout_ambiguous_prior_rank_events": sum(e["from_rank"] is None for e in test)}
    print("G06 — EXPERIMENT 02 NEXT-LINE / NEXT-PAIR PRIORS")
    print("=" * 70)
    print("Human reviewed: 24 intervals, 150/151 first-live seconds scored; 1 incomplete second excluded")
    print("Chronological training: elapsed 0–89s | Holdout: elapsed 90–150s")
    print("Causal evaluation: ONLY earlier changes train history; later changes used for scoring")
    print("At each held-out event, prior on-ice unit and event timing are ORACLE inputs")
    print("Player roster/role codes are supplied metadata, not learned from video")
    print("Individual rolling changes allowed; no full-line replacement assumption")
    print("Train changes:", len(train), "| Holdout changes:", len(test))
    print("Train incoming skaters:", counts["train_incoming_players"],
          "| Held-out incoming skaters:", counts["heldout_incoming_players"])
    print("Held-out mixed group events:", counts["heldout_mixed_prior_unit_events"],
          "| Prior group rank ambiguous:", counts["heldout_ambiguous_prior_rank_events"])
    print("\nMETHOD                              MEAN RANK   RECALL@3   RECALL@5")
    for method, item in metrics.items():
        print(f"{method:<35} {item['mean_rank_tie_aware']:>6.2f}"
              f"      {item['expected_recall_at_3_tie_aware']:.1%}"
              f"      {item['expected_recall_at_5_tie_aware']:.1%}")
    print("\nThese are *tie-adjusted candidate-ranking diagnostics*, NOT calibrated probabilities.")
    print("The cyclic benchmark is deliberately naive and is not assumed as hockey truth.")
    print("No inferred substitutions from camera visibility. No model inference. G07 untouched.")
    if args.command == "preflight":
        print("STATUS: PASS — READ-ONLY PREFLIGHT; no files created.")
        return
    out_csv, out_json = root / OUT_CSV, root / OUT_JSON
    require(not out_csv.exists() and not out_json.exists(),
            "Versioned result already exists; refusing overwrite")
    meta = {
        "experiment": "G06_P1_shift_aware_prior_holdout_v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "train_elapsed_interval_half_open": [0, TRAIN_END],
        "heldout_elapsed_interval_half_open": [TRAIN_END, LIVE_END],
        "first_live_MP4_offset_seconds": 3,
        "source_sha256": {str(p.relative_to(root)): digest(p) for p in paths.values()},
        "counts": counts,
        "methods": {
            "roster_uniform": "All other eligible players of same team/forward-or-defense unit tied equally",
            "nominal_cyclic_benchmark": "Naive rank k->k+1 candidate boost, never a hard constraint or validated rotation rule",
            "history_only": "Pseudocount+observed TRAIN-only incoming line-rank frequencies, with a conditional previous-line term",
        },
        "metrics": metrics,
        "caveats": [
            "Only previous manually reviewed on-ice unit and knowledge that a unit change occurs are provided at each evaluation event; not an automatic on-ice estimator",
            "Nominal role ranks derived from post-hoc human sheet are contextual oracle metadata",
            "All heldout changes strictly >=90 seconds; no held-out outcomes used to train history",
            "Conditional next-player ranking, not probability of substitution, timing, or on-ice status",
            "Scores and tie-adjusted top-k metrics are not calibrated player probabilities",
            "Event samples are clustered within one 151-second G06 segment; not independent trials",
            "An unknown/mixed prior group does not cause exclusions; all eligible same-unit players remain candidates",
            "No inference of OFF from loss of broadcast camera visibility",
            "No G07 access, no model inference, no modification to historical data",
        ],
    }
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    fields = list(details[0].keys())
    with out_csv.open("x", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(details)
    with out_json.open("x", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
        fh.write("\n")
    print("\nPASS — Versioned offline ranking report created")
    print("CSV:", OUT_CSV)
    print("Summary:", OUT_JSON)
    print("Original G06 inputs and Experiment 01 registry unchanged. G07 untouched.")


if __name__ == "__main__":
    main()
