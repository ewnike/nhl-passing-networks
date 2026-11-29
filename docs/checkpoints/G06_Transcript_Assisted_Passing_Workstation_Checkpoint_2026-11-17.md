# NHL Passing Networks — G06 Transcript-Assisted Passing Workstation
**Checkpoint: 2026-11-17 | Resume next session**

## Non-negotiable decision
Use an **existing language model** to interpret announcers' play-by-play from Whisper transcripts. **Do not train, fine-tune, or build a new language model.** A hosted model via ChatGPT or the OpenAI API are possible approaches; **the choice between manual ChatGPT batches and automated API processing is still open**. The language model suggests candidate events, not ground-truth passing records.

**Primary deliverable:** A reliable, human-verified passing-event annotation workstation and independent CSV exports for teammates **Scott and Zach**, regardless of whether YOLO, Re-ID, tracking, or puck detection succeeds.

## Agreed architecture
1. Obtain game/period video and audio; preserve original source files and provenance.
2. Transcribe announcer play-by-play with existing Whisper/faster-whisper; retain segment text and original audio start/end timestamps.
3. Give an **existing language model** overlapping batches of neighboring transcript segments plus the **official SIHF dressed-player roster**. Extract *possible* passes and related puck-movement events, including name-only sequences with no explicit word “pass.”
4. Ask the model for structured **candidate** records with source quotes/segment ranges, candidate type, suggested passer/receiver and roster IDs when justified, uncertainty, and **possible replay** flags. Never invent events, names, or precise times. Avoid double-counting overlapping batches and replay commentary.
5. Use transcript timestamps as **navigation hints**, not verified video times, until audio/video timing discrepancies are investigated. Keep video timestamp, transcript timestamp, and official game clock separate.
6. Review candidate video intervals in an **independent FiftyOne passing-event workstation**. Human confirms occurrence, passer, intended receiver, actual receiver, team, event type, outcome, and verification status. Permit unknowns; record passes found visually even if commentary misses them.
7. Save unique event IDs with provenance, reviewer/time, append-only protections, read-back verification, and eventual audited corrections. Track **reviewed video intervals**, including intervals with no observed passes.
8. Export `passing_events.csv`, `passing_network_edges.csv`, and `reviewed_intervals.csv`. Only **video-verified completed passes with identified passer and receiver** count as primary directed network edges. Candidate records remain separate from verified events.

## Confirmed implementation state
- **Video:** G06 P1 `local_artifacts/flohockey/swiss_nl_2026_finals/G06/reconstructed_periods/G06_P1_normalized_v1.mp4`; H.264 1920×1080, 30 fps, 65,340 frames, 2,178.000 s; file size 2,436,453,176 bytes.
- **Transcript:** `local_artifacts/flohockey/swiss_nl_2026_finals/G06/transcriptions/G06_P1_commentary_transcription_v1/transcript_segments.csv`; 805 timestamped English segments; source transcription generated using existing faster-whisper `small` CPU int8 model. Structural audit passed.
- **Timing caveat:** AAC/video audio stream duration ~2,177.846 s; decoded transcription input reported ~2,185.749 s; discrepancy ~7.903 s. Do **not** apply an assumed global offset; source timestamps need alignment validation. Official game clock also not yet aligned.
- **Keyword exploration:** 81/805 segments matched broad passing-related words, including many false positives. Keyword search alone is insufficient; surrounding transcript context and an existing language model are desired.
- **Roster:** `data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv`; 44 unique G06 dressed players, 22 per team. Example roster matches: Michael Kapla (home, ID 348075), Yannick Rathgeb (home, ID 160741), Marcus Sörensen (home, ID 340142), Henrik Borgström (home, ID 348076), Matej Stransky (away, ID 337830). Whisper often misspells names.
- **FiftyOne dataset created and persistent:** `swiss_nl_g06_passing_event_review_v1`, one G06 P1 video sample, `passing_events=[]`, `reviewed_intervals=[]`, `review_status='not_started'`. List fields are FiftyOne `ListField` with `BaseList` values.
- **Plugin source created:** `plugins/fiftyone_g06_passing_event_review/__init__.py` and `fiftyone.yml`; syntax passed. Registered as symlink `~/fiftyone/__plugins__/fiftyone_g06_passing_event_review` pointing to repo source. Intended operator URI: `fiftyone_g06_passing_event_review/record_g06_passing_event`.
- **Not yet tested:** FiftyOne operator discovery, UI rendering, event save/read-back, second append, export, transcript queue integration. Existing identity datasets/plugins remain separate and should not be modified.

## Important prototype limitations to fix before production
- The initial plugin's validation requires every selected player, including `actual_receiver_id`, to belong to the passing team. This does not represent an **opposing interceptor** correctly. Separate recipient vs opposing possession winner or adjust schema.
- `video_time_seconds` is manually entered; FiftyOne `ExecutionContext` inspection did not reveal a direct current playback timestamp property. Selected video labels may include `frame_number`, but that does not establish player playback-position access.
- Initial prototype does not yet include commentary candidate references, replay flag, official game clock input, reviewed-interval annotation operator, CSV exporter, or audited correction workflow.
- Append/read-back logic is **not transactional** for multiple concurrent reviewers; first tests should be single-user. No real passing events have been saved yet.
- Possible false positive: transcript at ~315.78 s (“One more pass, that's too much”) appears amid disputed-goal commentary, possibly replay; flag and review rather than automatically count.

## Commentary examples inspected (unverified)
- ~98.50 s: “The centering pass came out in front” — possible pass, unknown actors.
- ~386.67 s: “Drops off the pass for Rathgeb,” preceded by apparent Kapla reference — possible **Kapla → Rathgeb**, NOT verified.
- ~480.93 s: “That's not a great pass, but it won't reach Stransky” — possible incomplete attempt.
- ~522.14 s: “The centering pass goes all the way back down” — possible attempt, unclear result.
- ~315.78 s: “One more pass, that's too much” — replay/goal-discussion risk.

## Suggested morning sequence (one command at a time; inspect before modifying)
1. Confirm FiftyOne discovers the new operator; do not assume registration implies runtime discovery.
2. Decide **existing-model access mode**: paste transcript batches into ChatGPT for a pilot, or use OpenAI API from Python for scalable repeatable extraction. **No training.** Start with the five inspected commentary windows and a strict candidate JSON schema; assess accuracy against transcript and roster.
3. Design candidate record schema and deterministic deduplication/provenance. Preserve original transcript CSV and manifest unchanged.
4. Investigate audio/video timing discrepancy before trusting precise video seeking.
5. Correct plugin validation for interceptions and add candidate linkage; then run one controlled real-pass save and second-append/read-back test.
6. Implement review interval tracking and independent CSV exports; validate network edges contain only verified completed same-team passes with known endpoints.

## Working practices
One terminal command per exchange; read-only inspection before edits; avoid overwrites and modifying original datasets/artifacts. Clearly distinguish **model-suggested**, **video-verified**, and **network-ready** data. Preserve a written checkpoint because persistent project memory is disabled.
