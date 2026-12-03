# G06 P1 FRI #22 Bertschy — First Activity Evidence Packet Review

**Review date:** December 3, 2026 (America/Chicago)  
**Status:** Stage 1 evidence packet generated successfully on researcher's Mac; uploaded visualization, CSVs, and manifest inspected directly in chat. **Not yet a full-period, continuous, independently verified skating trajectory.**  
**Generation code:** `scripts/capstone/g06_p1_bertschy_activity_evidence_v1.py`, commit `328ea5f`.  
**Output path on Mac:** `local_artifacts/capstone/G06_P1_FRI22_activity_evidence_v1/`.

## Actual generated artifacts

- `bertschy_300_verified_clip_frame_records.csv`: **300** records for reviewed `S000:6`, of which **298** have target detections and **2** are no-box frames. The identity record reflects **one human review of the full 10-second annotated video**, not manual independent labeling of every box.
- `bertschy_180_game_second_manual_context.csv`: **180** rows, game-elapsed seconds 0–179 and game clocks 20:00–17:00. Manual lineups are candidate context **not automatically inferred shift starts/ends**.
- `G06_P1_clock_evidence_ledger.csv`: **24** records, comprising seven historical sync records, twelve narrator-derived lineup/checkpoint clock pairs, and five provisional pass-note time pairs. Of the seven original sync records, five have actual film times and two are target/unpaired records. The later 17 narrator-derived entries require independent video confirmation; none validates a pass.
- `bertschy_activity_timeline.png`: chart with manual candidate lineups (upper row), human-reviewed track (lower), and two red no-box ticks.
- `README.md`, `evidence_manifest.json`, `SHA256SUMS.json`: provenance and integrity documentation.

## Recomputed audit from researcher-uploaded CSVs

| Game-clock interval | Game seconds | CSV meaning | Presentation meaning |
|---|---:|---|---|
| 20:00–19:50 (film 00:03–00:13) | 0–10 | 300 human-reviewed track-frame slots; 298 source boxes; no-box indices 122 and 182 | Demonstrated continuous physical-player visual identity in reviewed clip; not a 100%-detection result |
| 19:50–19:32 | 10–28 | FRI #22 listed in human-derived candidate lineup | Candidate on-ice, not directly tracked for these 18s in the current artifact |
| 19:32–18:43 | 28–77 | Not listed in manual candidate lineup | **Not verified off ice**, camera state unknown |
| 18:43–18:42 | 77–78 | `incomplete_transition_do_not_score` | **Unknown** lineup |
| 18:42–17:29 | 78–151 | Not listed in manual candidate lineup | **Not verified off ice**, camera state unknown |
| 17:29–17:00 | 151–180 | FRI #22 candidate-listed, `awaiting_no_further_changes_confirmation` | **Provisional** post-first-stoppage candidate, not verified shift or mapped continuous video |

Across 180 seconds: **57** `manual_candidate_listed`, **122** `not_listed_not_verified_off_ice`, and **1** `unknown_lineup_incomplete`. The 57s comprises 28s opening plus 29s later provisional; **do not report 57s as measured or official TOI**.

Frame 122 was absent from the tracker at source film `7.066667s` (game elapsed `4.066667s`, clock ≈19:55.933); frame 182 at source film `9.066667s` (game elapsed `6.066667s`, clock ≈19:53.933). **Do not confuse source-video seconds with game-elapsed seconds.** Both instances occurred within the 10-second, user-reviewed continuous physical-player sequence.

The clock ledger comprises:
- `source_sync_record`: **7** total, **5** researcher-observed anchors with film values and **2** targets/unpaired.
- `narrated_lineup_time_pair`: **12** provisional.
- `narrated_pass_candidate_time_pair_ONLY`: **5** provisional.

## Source provenance and file upload checks

The model was not rerun. No original images, frozen model weights or historical annotations were changed. G07 image files were not opened.

User-uploaded **output** SHA-256 checksums independently calculated from attachment bytes in this review (these are not independent hashes of source files on the research Mac):

| Uploaded file | SHA-256 |
|---|---|
| `bertschy_activity_timeline.png` | `3d9c027d20f35b9ad0f34e2c486e3c97995b5ff8374b3a673e5347609ba1483e` |
| `bertschy_180_game_second_manual_context.csv` | `7de37e705500b1946b84ea2a4253225e5d461226b27b6d9bbb2b80c68841d393` |
| `bertschy_300_verified_clip_frame_records.csv` | `2a8f514f36d0f2798e9d9e777170674274969c7eb3dcfc040b603dc8f31bd869` |
| `G06_P1_clock_evidence_ledger.csv` | `8c3ad7c9f5b06bcecbe72afa5eff93c1a482eccfa39f6c99ba975151ac9d308d` |
| `evidence_manifest.json` | `c616c64bccd745499cd05d3184430b6ecb0de59bed71b6e836e63a93977074f0` |

The uploaded manifest contains SHA-256 records for source files, but those source files were not independently re-downloaded or compared during this review.

## Visual review and proposed version 2

The graph's **evidence categories are substantively correct**, but visual readability can be improved:

1. **Add two coordinated panels:** (A) 180s overview with manual lineups and known first-stoppage marker; (B) **zoomed 0–10s track** showing 298 detections with clear no-box frames and exact time stamps. The 10s direct evidence is only 5.6% of the 180s x-axis and currently looks small.
2. Label `verified 10s identity continuity` separately from `box coverage 298/300`; human review is not automatic Re-ID Top-1 accuracy.
3. Legend explicitly names manual absence **not listed / off-ice unverified**, incomplete lineup (one second), and post-whistle provisional (29 seconds).
4. Where future footage/tracklets are available, add only **reviewed** additional Bertschy observations to the direct-evidence row; do not interpolate physical position or identity through camera cuts.
5. An annotated 10-second clip, linked to original `S000:6`, is the companion video evidence. Confirm broadcasting and teammate-sharing rights before distributing the clip.
6. No G06 physical rink coordinates, skating speeds, distances, passing, or possession until independently supported. G01 homographies cannot be reused for G06.
7. No G07 access.

**Delivery status:** One reproducible, source-traceable foundation is complete. The remaining milestone is to produce a presentation-quality two-scale visualization and determine whether more verified Bertschy clip intervals can be added from already-preserved G06 evidence. Preserve all v1 artifacts unchanged.
