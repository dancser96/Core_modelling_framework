# data — local data folders (gitignored)

Kedro-style numbered layers, used as a naming convention only (no Kedro dependency). The root is
`roots.data` in the environment file (`conf/local/environment.yml`, D-130): one path, one
entity's area, and inside the bank the workspace's disk. The environment adapter builds every
path under it, and code never hardcodes them (`docs/components/environment.md`).

Under the root, the use case comes first and the layer second, with no entity segment (D-136).
A laptop root may hold the local tier of several entities: their `04_feature` folders are kept
apart by the data-definition hash (`<ddh>`, its 12-character short form, D-088), which carries
the entity, and each run's `run.json` records its entity. A second entity's registered versions
and scores need a `roots.shared` of their own, since a null one means this root (see below).
Reports live beside their artifacts.

| Path under `roots.data` | Holds |
|---|---|
| `<use_case>/04_feature/<ddh>/` | Per data definition: `decisions/` (the audit log, `<seq>.json`), `eda/`, `feature_checks/`, `ledger.parquet` and `_ledger.json` (the feature ledger) |
| `<use_case>/06_models/<run_id>/` | **Local tier** runs, one numbered folder each (`r007`): `run.json`, the model bundle, the per-run ledger, the `analysis/` copy of what Training read from EDA and Feature Checks, `training/` and, once evaluated, `evaluation/` with its scores table |
| `<use_case>/08_reporting/<version>/` | A registered version's **fetched copy** (`fetch_registered`), checked against its record, for reading its card and reports in a browser; notebook `06_register` writes it (`docs/components/lifecycle.md`) |

What leaves a workspace goes under `roots.shared`, in the same shape (D-142, D-143, D-144). On a
laptop it is null and means this root; inside the bank it is an `hdfs://` path. A shared root
holds one entity's versions and scores: versions are numbered per use case and a score row
carries no entity (`docs/components/inference.md`, "The folders, and why").

| Path under `roots.shared` | Holds |
|---|---|
| `<use_case>/06_models/v003/` | A **registered version**, numbered per use case and never reused: the bundle and its documentation. No file in it names a run except `decisions.json`, the audit log copied whole (D-142 (c); `docs/components/lifecycle.md`) |
| `<use_case>/07_model_output/period=<date>/scoring_batch_id=<id>/` | One **scoring batch**: the scores' parquet files and the batch's record `_batch.json`; one use case's folder reads as one table partitioned by both (`docs/components/inference.md`) |

No folder or table under `roots.shared` is named by a run number, and no file there names a run except a version's `decisions.json` (D-142 (c)); `roots.production` is reserved for M3.

The inputs are the environment file's `sources`, mapped by logical name wherever they physically
are. On a laptop they sit beside the use-case folders:

| Folder | Holds |
|---|---|
| `01_raw` | Synthetic raw panels from `synthetic/` (outside the bank only synthetic data exists), e.g. `synthetic_dev/` (daily work) and `synthetic_canonical/` (panel parquet + `truth.json`) |
| `02_intermediate` | Cleaned / typed panels, when a source needs one |
| `05_model_input` | The **model input** (D-131): the saved table every stage after Target Factory reads, with its `_model_input.json`; its exact path is the environment file's source entry for `data.model_input`, since several use cases may share one table |

`03_primary` is unused: the model input carries the target, so there is no separate targets table
(D-131); where labels for scored periods (M4) go is set when they are built.

Inside the bank the sources are tables or `hdfs://` paths, and the model input is an `hdfs://`
path whose sidecar is read and written through the transport.
