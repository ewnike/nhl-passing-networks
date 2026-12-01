# G06 Experiment 04 — Dual-track collision video review (2026-12-01)

**Status:** Visual tracking diagnosis recorded; proposed permanent identity linkage NOT yet verified. No new inference or tracking was run for this review.

## Evidence reviewed

The user supplied two annotated MP4 clips derived from the existing G06 period-1 1920 × 1080, 30-FPS source. Both clips display the original cached 10-FPS observations from source frames **3801–3891**, video times **127.0–130.0 seconds**, 31 frames:

- `local_artifacts/reid/G06_Exp04_spatial_track_overlap_review_v1/01_original_view_dual_tracks_10fps.mp4`
- `local_artifacts/reid/G06_Exp04_spatial_track_overlap_review_v1/02_fixed_pixel_crop_dual_tracks_10fps.mp4`

Source cache: `local_artifacts/reid/G06_P1_cached_player_tracklets_v1/track_observations.csv`.

Prior, distinct review: `docs/reid/G06_Exp04_96_candidate_human_review_2026-12-01.md`. The verified **HCD #96 at 127.0 s on T10:0005** remains the original anchor. The human-identified **HCD #96 on T10:0059 at 128.7 s** remains a *candidate reacquisition* until identity continuity has been checked.

## Assistant review of annotated footage

| Video interval | Visible evidence | Confidence/limitation |
|---|---|---|
| 127.0–127.5 s | Cyan `T10:0005` annotation tracks a yellow HCD skater by the boards. | HCD #96 was human-verified for the 127.0 s anchor; later frames in this row are visual continuity, not separately verified IDs. |
| 127.6–128.0 s | Yellow and blue skaters converge and overlap; the cyan box becomes ambiguous/contains portions of both. | Exact identity-switch moment is not established to the source-frame level. |
| ~128.1–128.5 s | When annotation appears, the cyan track box is predominantly aligned with the blue FRI skater. | Blue jersey number is not independently legible/verified from these annotated clips. The earlier user review proposed FRI #77. |
| 128.6–128.7 s | Cyan and magenta annotations overlap around the two skaters, then begin separating. | Overlap may obscure box coverage. |
| 128.8–130.0 s | Clear diverging tracks: cyan `T10:0005` follows the **blue FRI skater**, magenta `T10:0059` follows the **yellow HCD skater**. | Strong team-color/track-swap evidence. It does not itself prove the blue jersey is #77 or automatically certify the yellow identity as #96. |

### Existing quantitative evidence

A separate read-only audit of cached bounding boxes reported simultaneous observations at times 128.3–128.7 s and:

| Time | Center distance | Box IoU |
|---|---:|---:|
| 128.3s | 32.5 px | 0.266 |
| 128.4s | 37.2 px | 0.179 |
| 128.5s | 43.2 px | 0.135 |
| 128.6s | 41.7 px | 0.129 |
| 128.7s | 50.5 px | 0.123 |

Decreasing IoU is consistent with separating players; it is not a physical rink speed measurement or proof of player identity.

### Timing/overlay QA item

The earlier cached-table audit reports observations for `T10:0059` from **128.3 s**, whereas its **magenta annotation becomes visibly apparent only around 128.6 s in the supplied export**. Investigate renderer selection, timestamps and source-frame alignment before treating magenta onset as first detection or assigning an exact switch frame. In some frames other annotations are absent as well. Do not silently fill gaps.

## Interpretation and restrictions

- **Supported:** There is a team-color-inconsistent identity continuation on `T10:0005`: the original HCD #96 anchor track eventually follows a blue FRI skater. The earlier color-conflict HOLD was appropriate. The two exported tracks diverge, and the magenta track follows yellow by the end of the clip.
- **Human-reported, not yet independently certified by continuity:** `T10:0059` contains HCD #96 at 128.7 s; prior review also identified other high-contrast candidates as HCD #21 and #36.
- **Not supported:** That every frame after 127.0 s on `T10:0005` is #96; that the blue skater's jersey number can be definitively read as #77 from these clips alone; that identity was recovered automatically; that two boxes near each other imply the same player; or that disappearing from frame means leaving the ice.
- **Model limit:** Pixel centers change under camera pan/zoom. Do not convert this observation into a hard rink-speed gate without independently validated **G06, frame-specific** calibration. Reuse `data/reference/hockeyrink_56_landmarks_iihf.json` and previous HockeyRink methods, **not G01 homography matrices**.

## Next decisions

1. Audit timestamp alignment and rendered boxes at 128.3–128.7 seconds against the saved CSV before recording an exact track-switch onset.
2. Preserve a **HOLD / identity unresolved** state for `T10:0005` after the conflict; do not propagate the original #96 label along the same track.
3. Treat `T10:0059` as a **human-supported #96 reacquisition candidate** pending time-continuous motion/jersey check.
4. For future spatial gates, retain real detections and reject/hold **identity associations**, not boxes; introduce physical rink constraints only after calibration quality and camera-change tests.

**Integrity:** Original video, detections, models, registry, earlier reviewed identities and G07 were not modified by the visual inspection.

## Follow-up verification — overlapping annotation at 128.3 s

**Resolved after direct inspection of the uploaded exported MP4 and the exact renderer source.**

- The renderer's `overlay()` iterates both track UIDs, drawing a box whenever that UID exists in the frame-specific cached row dictionary. It does **not** suppress `T10:0059` until 128.6 s.
- The video frames are sampled from source indices 3801 to 3891 at stride 3. The exported frame at **128.3 s / source frame 3849** visibly contains **both** cyan `T10:0005` and magenta `T10:0059` boxes and overlapping text labels.
- The previously reported later *apparent* magenta onset is a **visibility/overlap impression**, not a documented delayed detection or renderer timing bug. The overlapping boxes have IoU 0.266 at 128.3 s; relative separation grows later.
- Thus the earlier **timing/overlay QA item is resolved** for 128.3 s. No need to rerun tracking or regenerate video. This does **not** prove the magenta observation at 128.3 s uniquely corresponds to #96, nor that the entire trajectory connects automatically to the verified 127.0 s anchor.

**Scientific status unchanged:** Original #96 anchor verified at 127.0 s; visually reported #96 reacquisition candidate at 128.7 s; exact physical identity continuity and the other player's specific jersey number remain unverified.
