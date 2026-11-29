# Team 5 — Hockey Visual Classification, Tracking, and Passing-Network Analysis

## Evaluation Plan — November 2, 2026

### Project Objective and Evolution

Our project has two complementary workstreams: (1) generating structured hockey events from broadcast video and (2) analyzing those events through passing networks.

Our original proposal established player localization, identity, and game-time identification as the video-classification MVP, with passing-event generation as a broader objective.

Our research has progressed toward developing a reproducible computer-vision pipeline capable of identifying players, tracking puck possession, and generating player-to-player passing attempts and outcomes.

The detailed passing-event information required for our Swiss National League analysis is not available to our team as a ready-to-use dataset. Consequently, generating reliable event data has become a central technical challenge.

We are developing the two workstreams in parallel, with the objective of integrating video-derived events into the hockey passing-network platform.

### 1. Metrics and Baselines

**Computer vision and event generation**

We will evaluate:

- **Detection and classification:** Player/goalie precision, recall, F1, and confusion matrices against human annotations, with uniform and stratified dummy classifiers as non-informative baselines for applicable classification tasks.
- **Localization:** Bounding-box IoU and rink-coordinate error where validated reference positions exist.
- **Tracking:** Observation coverage, identity switches, fragmentation, and physical player identification accuracy.
- **Event generation:** Pass-attempt precision/recall, passer/receiver identification accuracy, and pass-outcome classification against human-reviewed events.

Our operational baseline is the pretrained HockeyAI detector with standard BoT-SORT tracking. Dummy classifiers provide additional statistical baselines for classification tasks; they do not replace the detector/tracker baseline.

A controlled 750-frame experiment compared persistent tracking with camera-cut-aware initialization. The modified pipeline recovered 13 additional observations at two camera cuts. Outside those frames, 6,482 bounding-box pairs matched with mean IoU = 0.999909. This demonstrates improved post-cut observation availability, not established physical identity accuracy.

**Passing-network analysis**

We will evaluate the accuracy and consistency of network construction using the 20-game Stathletes dataset. Validation will include checking player identifiers, pass-event counts, edge weights, and network measures against source records and independently calculated summaries.

We will assess whether passing-network features and expected-threat measures provide incremental analytical value beyond simpler shot-count and event-count baselines. Where suitable outcomes and sample sizes permit, comparisons will use held-out observations and consistent evaluation metrics.

The interactive hockey explorer will be evaluated for data accuracy, consistency between visualizations and underlying calculations, and its ability to support interpretation of player and team passing patterns.

### 2. Evaluation Data and Independence

Our computer-vision development uses seven broadcast games from the Swiss National League championship finals, featuring the same two teams.

We will reserve previously unused footage for independent evaluation, separate from sequences used to develop tracking, recognition, and contextual inference methods. Human-reviewed annotations will establish reference player identities, locations, and passing events.

Where feasible, evaluation will include players wearing similar uniforms, different camera perspectives, and contrasting uniforms across games. We will distinguish frame-level recognition from persistent physical identity tracking.

Our network-analysis workstream uses 20 games of Stathletes competition data, independently of the Swiss NL video dataset. We will use held-out games where feasible for evaluating analytical relationships, while validating deterministic network calculations directly against source records.

### 3. Risks, Limitations, and Safeguards

We could become overconfident by evaluating on footage too similar to our development data, relying on aggregate metrics that conceal class-specific failures, or interpreting high appearance-similarity scores as evidence of correct physical identity.

Our preliminary embedding experiment demonstrated this risk: a pretrained ResNet-18 model assigned cosine similarity of 0.783 to two observations of the same player, compared with 0.789 for observations of different players. This illustrates why similarity scores cannot be treated as identity probabilities.

To mitigate these risks, we will compare classification results against uniform and stratified dummy baselines, preserve raw predictions, inspect confusion matrices, and evaluate failures as well as successes. We will avoid testing on sequences used to develop or tune the system and report unresolved observations rather than force uncertain classifications.

Broadcast camera cuts, occlusions, jersey ambiguity, and track fragmentation remain important limitations. High numerical track coverage does not guarantee correct physical player identity.

Our experiments have motivated a proposed Context-Aware Validation and Inference Framework (CAVIF), combining geometric plausibility, temporal consistency, hockey-specific constraints, and probabilistic inference. Initially, questionable detections will be flagged rather than automatically removed. CAVIF remains proposed and will require independent evaluation.

For passing-network analysis, we will guard against misleading conclusions from small samples, incomplete event coverage, and correlations that do not establish predictive or causal value.

**Evaluation objective:** Demonstrate measurable progress toward reliable video-derived hockey events and verify that those events can support reproducible passing-network analysis.