# G06 P1 — Piece 05 provisional passing transcription — November 29, 2026

**Source:** User's direct play-by-play narration, G06 P1, 07:18 GC (21:58 FC restart) through 00:11 GC. 07:18 GC /21:30 FC puck-out-of-play stoppage belongs to Piece04 and is not duplicated. The final 11 seconds of P1 were **not** narrated.

## Output / data integrity
- New pass candidates: **58**, outcome distribution: {'completed': 45, 'unknown': 10, 'incomplete': 3}.
- Previous Pieces01–04 candidates retained unmodified: **114**.
- Cumulative provisional candidates through this batch: **172**; outcomes: {'completed': 141, 'unknown': 17, 'incomplete': 12, 'deflected': 2}.
- Source-observed sequence/action rows: **88**; lineup/restart checkpoints: **12**; documented issues: **13**.
- Separate provisional network edge preview: **102 unique directed player pairs**, **NOT** verified edges. Filtered to human-described completed teammate transfers with dressed-roster numbers; no independent frame verification performed.
- Faceoff wins pulled back to a teammate are recorded as `faceoff_control`, **not automatically as passes**. Shots, icing, loose-puck retrieval, goalie saves and dump-ins remain separate actions.
- Every pass keeps `video_review_status=review_needed`, SIHF player IDs blank, and `puck_visibility=uncertain`. Film release time is populated only where explicitly supplied at the pass event (03:34/29:37), with clock alignment still `unverified`.
- Spatial annotations are coarse narrator regions, not canonical rink coordinates or KP IDs. North/South/East/West may be camera-relative; verify rink orientation before assigning HockeyRink KP0–KP55.

## Primary review flags
1. **06:06 GC:** `F93 -> F19` is an unresolved jersey/receiver observation: FRI #19 is absent from the G06 dressed roster. No automatic correction.
2. **03:37 GC:** Icing stoppage 29:40 FC followed by restart 29:07 FC, a film-time reversal; 03:34 GC/29:37 FC also conflicts with stoppage. Source preserved.
3. **00:43.4 GC:** Identical 35:29 FC given for icing stoppage and restart; verify against film.
4. Multiple unlogged line changes; announced lineup checkpoints must not be used to infer a player remained on ice during intervening camera coverage.
5. At 00:11 GC, P1 transcription remains incomplete; explicitly record 00:11–00:00 before calling period finished.

## Suggested workflow
1. Continue game clock 00:11 to 00:00. Mark end-of-period film clock when confirmed.
2. Reconcile three key time/identity flags and uncertain pass outcomes when convenient, without blocking ongoing transcription.
3. Use cumulative `PREVIEW` for teammate provisional exploration. **Do not replace canonical verified events CSV** or claim network edges are verified.
4. Preserve these CSVs and source notes in a dated, versioned archive. Continue G06 P2 next.

## Field consistency
All 25 pass candidate fields are identical to the previous combined preview. The previous 114 event IDs are preserved byte-for-byte in values and order; new IDs begin `G06-P1-PASS-0115`.
