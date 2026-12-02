# February 2027 Voxel51/FiftyOne Presentation — Comprehensive Player Image Curation Plan

**Recorded:** December 2, 2026  
**Status:** Future work / presentation planning **only**. No dataset curation, new training, or inference initiated.  
**Goal:** Show a reproducible, human-auditable approach to building more diverse player-specific appearance training datasets using the existing AWS EC2 Voxel51 FiftyOne research workstation, without losing trusted identity evidence.

## Motivation

The researcher recalled that image selection for the original Re-ID archive was primarily driven by **readable jersey numbers**, although some action shots were intentionally included. Readable digits are useful *for confirming ground-truth player identity*, but selecting mainly such frames may bias the training distribution toward rear/three-quarter views, unobstructed uniforms, larger crops, and low-blur moments. More varied images may better support player re-identification when numbers are folded, tucked, obscured, or absent.

Researcher-described FRI uniforms in the finals: grey in G01/G03/G05, black in G02/G04, and blue in G06. HCD blue G01/G03/G05, yellow G02/G04/G06. These game-level outfit descriptions are not independent per-image labels. G06 FRI blue was unseen in the G01–G05 training footage by this account. Dataset uniform balance needs explicit study, not inferred from team balance.

The current frozen Re-ID V2 was trained on **G01–G05 (5,444 image crops, 45 players)** and evaluated on **G06 (1,045 crops, 38 players)**. **G07 remains reserved and protected** for unbiased final evaluation, and no new G07 images should be opened to curate or tune a revised model before a formal test decision.

## Proposed human-review fields for every selected appearance crop

- Stable identifiers: game, period, source image/frame/time, unique detection ID, temporary track UID, team, SIHF player ID, crop SHA-256 and review evidence.
- **Verified player identity** (known / candidate / unknown; reviewer and verification method) — **separate** from **jersey number visibly readable** (yes / partial / no / uncertain). A visible digit is not always the true number when jerseys fold or tuck.
- **View/orientation:** front, back, left/right side, three-quarter, uncertain; camera angle, zoom/distance, and camera segment where verifiable.
- **Uniform variant:** actual observed top/pants/helmet colors and game, including any alternate/top-scorer uniform. Do not auto-assign a uniform from team or arbitrary external photos.
- **Pose/action:** upright skating, accelerating, turning, shooting, passing, crouched, battling, other.
- **Visibility/quality:** torso/number/helmet/gloves/skates visibility; fold/tuck; occlusion; motion blur; crop truncation; low resolution; overlap; exceptional gear.
- **Data dependence:** source tracklet/near-duplicate grouping so adjacent frames and one episode of a folded number are not treated as independent evidence.
- Reviewer notes and explicit abstention when visual identity cannot safely be confirmed.

These are potential fields to be tested against actual FiftyOne schema/plugin capability, not claimed existing labels.

## Collection and review strategy

1. **Read-only inventory first** of AWS EC2 FiftyOne, S3-backed verified crops/media, datasets and plugins, source-frame alignment, schema, and teammates' scoped permissions. Preserve restored original research datasets separately from plugin-compatible review datasets.
2. **Quantify baseline distributions** per identity: images by game, uniform, camera/view, readability, time and quality. Check for missing positions/views and whether a player's lower time on ice predicts fewer usable crops. Do not assume numerical counts prove diversity.
3. **Curate a more balanced research dataset for each player**, emphasizing coverage of independent tracklets, different games/uniforms, camera distances and views, readable and unreadable jerseys, motion/action, and partly occluded appearances. Use a coverage matrix rather than a fixed mandatory quota. Existing older planning target was ~30 diverse verified crops per player per game where practical, not a verified minimum.
4. **Secure identity labels without relying on visible numbers in every sample**: begin with a clearly verified anchor; extend within a *human-confirmed* continuous physical-player segment when reliable; flag any camera cuts, tracker switches, crossings, uncertain joins and alternative identities. Tracker IDs alone are not SIHF ground truth.
5. **Demo in FiftyOne**: show one player's diverse images; filter by number readability, camera view, game/uniform, pose and review status; review difficult cases; compare before/after selection distribution; export a small verified, versioned manifest.
6. **Protect validation integrity**: new annotations never silently change the original G01–G05/G06/G07 split. Freeze old results for comparison. If eventually retraining a new model, predeclare a *new versioned* train/validation/test protocol, prevent near-duplicate/tracklet leakage, and keep G07 sealed until authorized for a genuine final evaluation.
7. **Test rather than assume gains**: compare old frozen model to a *separately trained candidate* only after controlled sampling/annotation and consistent evaluation. Evaluate same-team and across-uniform rankings, readable vs unreadable numbers, occlusion and unknown/abstention; report regressions as well as improvements.

## Presentation storyline

- Problem: jersey-number-driven label verification unintentionally shapes the examples an appearance network sees.
- Evidence: original triplet-loss training is mathematically sound but generalization remains limited; G06 includes challenging views, same-team teammates and unseen FRI blue uniform according to game-level observation.
- Solution workflow: FiftyOne enables source-linked, human-reviewed visual diversity and QA with identity verification distinct from number readability.
- Demonstration: view-/pose-/uniform-balanced per-player image gallery and an auditable export with unknowns.
- Measured outcome (only when actually tested): coverage improvements first, model performance claims only if trained and evaluated with proper independent splits.

## Scope / timing

**Do not undertake this now.** Current near-term work remains code comprehension, G06 frozen feature-dependence diagnostics, the AWS FiftyOne architecture/workstation decision, and human-auditable passing-event data for the capstone. The February presentation is a separate, deliberately scheduled project phase; the exact February date and presentation format are not established.

Relevant existing docs:
- `docs/reid/G06_Exp04_Frozen_ReID_Feature_Dependence_Protocol_v1.md`
- `docs/reid/G01_G06_Uniform_Appearance_Domain_Shift_Audit_2026-12-02.md`
- `docs/capstone/HOCKEY_RESEARCH_WORKSTATION_DESIGN.md`
- `docs/reid/NHL_Project_Resume_Plan_2026-12-02.md`
