# G06 Blind Identity Candidate Test v1 — Frozen model, no future lineup leakage

**Purpose:** First executable portion of the blind-rollout protocol. Tests actual frozen Re-ID V2 image embeddings on existing **G06 10-FPS skater tracklet crops**, with team color as a *soft* cue and only the **02:02** lineup as a seed. Later shift observations are never loaded during the prediction run.

**NOT YET A COMPLETE END-TO-END LINEUP RECOVERY TEST.** It does not automatically detect a confirmed substitution, establish a jersey-to-bounding-box association, or determine a player's listed forward/defense role from pixels. Candidate IDs are diagnostic suggestions, and no player identity should be changed from this output alone.

## Important information about HCD #51

The prior handwritten G06 log says HCD #21 went off at film 02:34 and HCD #51 went on at 03:15. There is no #51 in the G06 HCD dressed roster, but HCD #21 **Julian Parrée** is dressed and recorded elsewhere in the log. Therefore #51 may be a **typo for #21**, but **do not change the master log** until the 03:15 video can confirm it. That restart is OUTSIDE this test.

## Source files

The prediction script uses ONLY these: bundled `inputs/seed_0202.json` and G06 role roster; existing 10 FPS `frames/`, cached `track_observations.csv`, prior source audits, frozen V2 weights, and G01–G05 training-gallery crops. It does **NOT** use G06 true-image labels, post-seed on/off events, the `G06_identity_context_v1_1` oracle time-joined data, or G07 image crops.

The separate `scoring_only/HOLDOUT_G06_on_off_events.csv` must not be opened or read as a prediction input. It is used by a **separate scoring program only after predictions have been saved**.

## From the repository root on the Mac

Download ZIP to `~/Downloads`, then:

```bash
cd ~/Documents/github/nhl-passing-networks
unzip -n ~/Downloads/G06_blind_identity_rollout_v1.zip -d ~/Downloads
python ~/Downloads/G06_blind_identity_rollout_v1/g06_blind_identity_rollout_v1.py preflight
```

Once preflight passes:

```bash
python -u ~/Downloads/G06_blind_identity_rollout_v1/g06_blind_identity_rollout_v1.py run
```

Only after the blind run is complete, run scoring:

```bash
python ~/Downloads/G06_blind_identity_rollout_v1/g06_blind_score_v1.py
```

Each command refuses to overwrite its versioned output directory; the source video, model weights, archive, and tracklets remain untouched. `preflight` reads but writes nothing. Gallery computation may take time. If a run fails, its output (if created) is deliberately preserved; do not delete or overwrite without inspecting it.

## Produced results

Prediction directory: `local_artifacts/reid/G06_blind_identity_rollout_v1/`

- `blind_tracklet_candidate_rankings.csv`: per-second tracklet fragments with raw Re-ID scores and context-adjusted top-5 candidate IDs, teams, roles, and uncertainty flags. These are **not confirmed person IDs**. Same `track_uid` can rank different identities on either side of an occlusion.
- `within_track_identity_warning_cues.csv`: places the frozen model's top-rank suggestion changed within the same provisional track; *not* verified switches.
- `audit_summary.json` and `COMPLETE.marker`: hashes, limits, and leakage controls.

Scoring directory: `local_artifacts/reid/G06_blind_candidate_scoring_v1/`

- `heldout_entry_candidate_check.csv`: weak test of whether logged entrant jersey appeared in top-1/top-3 candidate lists on *new tracklets* near each known event time. It is **not an identity-accuracy or substitution-detection metric** because the actual skater-to-box mapping is not verified.

## Why a full blind-rollout score is blocked

The existing 02:02 lineup provides ten jersey identities, but **no confirmed mapping to individual image boxes**. Therefore it cannot seed an independently verified per-player tracking state. The original geometry tracklets contain a proven identity switch (`T10:0005` around 02:08), so blindly labeling a whole tracklet would manufacture ground truth. The video clock alignment to the handwritten log also remains unverified.

We can inspect the top-ranked proposed box identities from the frozen model; then confirm *only the ambiguous initial anchors* and rerun a properly seeded full-tracking test, still without future lineups. The key criterion for allocating more manual-lineup work across seven games is whether this approach can recover new entrants and carry identities without frequent human intervention.

## Validation

Source package compiled successfully and passed synthetic ranking/segmentation tests. Real V2 model inference and scoring must run on the Mac because the original weights/gallery crops are local.
