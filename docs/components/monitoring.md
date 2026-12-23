# Monitoring
**Status:** designing (M3); only the drift reference is built · **Legacy:** none
**Related:** [inference](inference.md) (the scores and batch records) · [lifecycle](lifecycle.md) ·
[evaluation](evaluation.md) (writes the drift reference) · [model bundle](model_bundle.md)
(`model_hash`, the encoder) · [EDA](eda.md) (the edges, levels and PSI) ·
[target factory](target_factory.md) (labels) · [reporting](reporting.md) · D-007, D-016,
D-021, D-040, D-052, D-054, D-079, D-139, D-141 · OD-13, OD-14, OD-27

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
Monitoring keeps every production model honest. Is it running? Are its inputs and scores stable?
Once outcomes exist, does it deliver against its baselines? Its readers are the model owners, the
Lead DS, the business and the strategy team that relays results to it. Who acts on a flag, and who
owns a live model after its builder moves on, is for the platform / MLOps team (D-079).

Phase 2 builds the frame properly and keeps the content light (D-040): all four layers present,
their tables versioned and with flags, and a few health and drift measures.

| Layer | What | Phase 2 depth |
|---|---|---|
| 1. Operational | scoring ran; row counts; the eligible population against its history; the score distribution; the share of unseen levels | **deep frame**, a few measures with flags |
| 2. Drift | input and score drift against the registered version's drift reference | **deep frame**, a few measures with flags |
| 3. Realised performance | scores joined to matured outcomes; metrics in the targeted slices against the baselines | **thin**: must work as soon as labels arrive |
| 4. Business impact | campaign results, from the campaign system's data | **stub** |

**What exists today** is layer 2's yardstick: the feature and score distributions a model was
evaluated on, written by Evaluation and copied into each registered version. Nothing computes drift
from it yet.

## Level 2: How it fits together

### What drives what
| Input | From | Used by |
|---|---|---|
| Scores and batch records | [Inference](inference.md) | layers 1, 2 and 3 |
| Drift reference | the registered version, written by [Evaluation](evaluation.md) | layer 2 |
| Labels of the scored periods | Target Factory, or the upstream target column (D-054) | layer 3 |
| Baselines | the config: the population base rate for the business; the previous model and the historic predicted rate internally | layer 3 |
| Campaign outcomes | the campaign system | layer 4 |

### How the drift reference reaches Monitoring
1. Training copies EDA's counts into the run's `analysis/` folder.
2. Evaluation builds the reference from that copy and from the scored test rows, and writes it into
   the run's `evaluation/`.
3. `register` copies it byte for byte into the version's `drift_reference/`.
4. Monitoring will count production rows into the same bins and compare the shares with one PSI
   definition, `statistics/distributions.psi` (D-135).

### How it is checked
The reference's tables, shares and refusals: `tests/test_evaluation.py`. Its format, pinned:
`tests/test_stored_formats.py`. Its copy in a version: `tests/test_register.py`.

## Level 3: Details

### Requirements and design constraints
1. **Monitoring tables:** one row per model, scoring batch and metric, keyed by the metric's name
   (D-016), each with `schema_version`, `framework_version` (D-007 (b)) and flags, written where the
   environment adapter resolves; and an HTML report per use case. The cross-model view belongs to
   the model inventory (OD-14).
2. **Thresholds raise flags;** there is no alerting in Phase 2. A retrain policy declared in config
   (e.g. a maximum age, a drift threshold) sets a "retrain recommended" flag.
3. **The threshold on a batch's unseen-level share** per feature, a warning, is Monitoring's to set:
   Inference records the share and refuses nothing on it ([inference](inference.md#the-checks)).
4. **The outcome join** is keyed by `scoring_batch_id` and the model hash, and is built and tested on
   synthetic data, so it works the day labels exist. Before labels mature its absence is correct,
   not a gap.
5. **Source-table quality is not Monitoring's.** The data observability framework checks a
   production model's source tables, pointed at them at deploy (D-021,
   [lifecycle](lifecycle.md)). Monitoring watches what only the model knows: its inputs against the
   drift reference, its scores and its realised performance.
6. **Simple, transparent maths:** it serves the business and model maintenance, not research.

### The drift reference (written by Evaluation, D-054)
One per model, belonging to the bundle's `model_hash`.
1. **The final features over the observation window,** in the bundle's order, per test period and
   pooled, from the run's own copy of EDA's counts (D-139 (b)), so an EDA rerun never changes it:
   - a numeric: EDA's stored bins, then the null bin;
   - a categorical: EDA's kept levels (the 50 largest) in EDA's order, then `__other__` and `null`;
   - per bin or level: its rows and its share of the period's rows. Every bin has a row in every
     period, an empty one at 0.
2. **The test scores** (`score`), from every eligible test row Evaluation scored, those with a null
   target included: pooled over the test periods and merged into 10 quantile groups of about equal
   rows, a mass point its own group, each with its lowest and highest score; then each group's rows
   and share, per test period and pooled. It holds test clients only, while production also scores
   the train clients the model was fitted on, so an overfitted model starts Monitoring with a score
   PSI above zero.
3. **On the true eligible population:** every eligible row counts, whatever its label, and test is
   never sampled.
4. **A valid input of `psi`:** each period's shares sum to 1 over a bin list fixed per feature.
5. **How Monitoring bins production data:** a numeric on `drift_edges` as EDA's counts table does
   (`[e_i, e_{i+1})`); a score into the last group whose `score_min` is at or below it, the first
   group taking every lower score. The levels are EDA's, not the encoder's, so Monitoring maps a
   level through the encoder.
6. **Fails loud** when a final feature has no cells in the copy or in a test period, a level falls
   outside its bins, the score counts hold no test row, or a scored test row has a null or NaN score.
7. **Its format:** `drift_reference_schema_version` 3, in `evaluation.json` and in the reference's
   own sidecar, `evaluation/_drift_reference.json`, beside `model_hash`, `framework_version` and
   `written_at`. The sidecar names no run, since the reference travels into a registered version.
8. **What `register` checks:** it refuses a run whose sidecar is missing or of another version
   ([lifecycle](lifecycle.md#a-registered-version)).
9. **What an Evaluation rerun does:** it rewrites the run's reference and never a version's copy, so
   a registered model's yardstick cannot move.

**Stored tables** (`evaluation/tables/`):

| Table | Grain | Columns |
|---|---|---|
| `drift_features` | final feature × test period or `pooled` × bin | `feature, kind, period, bin_order, bin, rows, share` |
| `drift_edges` | final numeric feature × edge | `feature, position, edge` |
| `drift_scores` | test period or `pooled` × score group | `period, group, score_min, score_max, rows, share` |

### Code map
- `evaluation/records/drift_reference.py`: `build_drift_reference`, the three tables and the sidecar.
- `evaluation/metrics/cells.py`: `reference_score_counts`, the counts of the scored test rows.
- Monitoring's own package does not exist yet.

### Interface
None yet. The config section `monitoring` is read by no stage ([config](config.md)).

## Open questions
- **A version registered by another framework version:** `open_version` does not refuse it,
  only Inference does. Monitoring opens versions too and has to decide.
- **Input drift at scoring:** a batch's record holds only each feature's null and unseen shares, not
  the rows in the reference's bins, so layer 2 must either rebuild the scored rows from the sources
  or have Inference store bin counts per batch.
- **Which drift reference a production retrain is judged against:** its evaluated parent's, or one
  of its own (D-052, OD-27).
- **Tooling and dashboards** are the platform / MLOps team's (D-079, OD-13).
- **How Monitoring feeds the model inventory** (OD-14).
- **Reading a batch's record:** `_read_batch_record` is private to the inference package; Monitoring
  and a chart of the scores in notebook `07_inference` both need it public.
- **The id column's name** per use case's folder comes from the environment file at each publish and
  is not checked across batches
  ([the conventions](inference.md#the-scores-and-the-batchs-record)).
- **Retraining automation and a retirement policy:** recorded as policy first, automation later.
