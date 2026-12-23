# Decision audit log
**Status:** built (2026-12-22); the `promote` entry comes with M3 · **Legacy:** none
**Related:** [config](config.md) (the resolved config, the identities, which fields are loggable) ·
[feature ledger](feature_ledger.md) (the decisions per feature) ·
[feature checks](feature_checks.md) (the findings that hold a feature) ·
[lifecycle](lifecycle.md) (the register gate) · [training](training.md) (the sign-off view) ·
[model bundle](model_bundle.md) (the feature signature) · [environment](environment.md) (the roots) ·
[the hashes](../guides/identities.md) · D-007, D-024, D-031, D-043, D-083, D-088, D-125, D-128,
D-132, D-134, D-136, D-142

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every detail.

## Level 1: Summary
Every decision a person takes after a config is written is one **entry** in the use case's audit
log; the config file is never edited for it (D-125). An entry says who, when, why and what:
features excluded, a setting changed, a run signed off. The log is append-only, one small file
per entry.

- **Only people write entries.** No stage does. What Feature Checks flags is read from its stored
  result, not from the log.
- **Replay** applies the entries in order to the config and gives the **resolved config**, which
  every stage from EDA on reads. The same config, entries and findings always give the same
  resolved config.
- **The held set** is what Feature Checks' stored result flags, less the flags a person kept,
  less the features a person excluded. A held feature stays out of training until a person
  decides (D-134).
- **Nothing is deleted.** A wrong decision is undone by a `revert` entry; only the wording of a
  reason can be corrected in place.
- **One log per data definition.** A changed population, target, window or candidate list starts
  a new log; `copy_decisions` carries the feature decisions over.
- **A sign-off is an entry too**, and the register gate reads it. A person signs off, never an
  LLM (`CLAUDE.md` §4.13).

The two calls a data scientist needs:
```python
record_decision("cc_acquisition.yml", exclude=["branch_code"], reason="not allowed in this model")
show_decisions(cfg, env)
```
On the command line: `python -m core_modelling decide <config> --exclude <feature> --reason "…"`.
The guided version is `notebooks/00_audit_log.ipynb`.

## Level 2: How it fits together

### What drives what
| Input | What it decides |
|---|---|
| The config file | the values replay starts from |
| The data-definition hash | which log is read: the folder `04_feature/<ddh>/decisions/` |
| The entries, in `seq` order | the excluded and kept features, the changed settings |
| `feature_checks.json` of the same data definition | the flags, hence the held features |

| Who reads the result | What it takes |
|---|---|
| Every stage from EDA on | the resolved config, with `features.excluded`, `kept` and `held` |
| The feature ledger | the entries, rendered per feature |
| `register` | the sign-off in force and the entries after it ([lifecycle](lifecycle.md#the-gate)) |

### How a decision reaches a model
1. EDA and Feature Checks run. Feature Checks stores its findings; each flagged feature is held.
2. A person reviews the flags and records `exclude` or `keep` entries, each with a reason.
3. The next stage calls `resolve_config`, which loads the entries and the stored findings, replays
   them and returns the resolved config.
4. Training uses the candidates less the excluded and the held features. Its run records the last
   entry replayed (`replayed_to`).
5. A person signs off the run's final features (`sign_off`), and `register` publishes the run and
   writes its own entry.

### The functions in brief
- `record_decision` → checks the operation and its names → writes one entry → prints it with the
  call that undoes it.
- `resolve_config` → `load_entries` and `stored_findings` → `replay` → the resolved config, with
  its hashes.
- `replay` → `effective_entries` (what no revert undid) → `decisions_in_force` (excluded, kept)
  and `held_features` (held).
- `sign_off` (`runs.py`) → `record_sign_off`; `register` → `record_register`.

### How it is checked
- **Replay:** the worked example below, nested reverts, stale entries, the held set
  (`tests/test_audit_log.py`, `tests/test_feature_checks_decisions.py`).
- **Typed names and the CLI:** `tests/test_names.py`, `tests/test_cli.py`.
- **The register gate's reading of the log:** `tests/test_register.py`.
- **The stored formats,** their versions and keys pinned: `tests/test_stored_formats.py`.

## Level 3: Details

### Requirements and design constraints
1. A closed list of operations, each with a fixed effect; free text only in `reason` and
   `evidence`.
2. Every entry has a non-empty reason. Evidence cites train and test results only, never the
   validation period's (`CLAUDE.md` §4.4, D-083).
3. A person is recorded by user id, never by name.
4. Automatic exclusions (the target's lineage, the keys, a baseline's column) are never entries:
   they are derived on every read. Automated selection's drops are rows of the run's ledger only
   (D-125).
5. The log is readable without the framework: one JSON file per entry.

### The operations
| `op` | Operands | Effect on the resolved config |
|---|---|---|
| `exclude` | `features` | out of every later run |
| `include` | `features` | reverses an exclude; a feature with an open flag is held again |
| `keep` | `features`, `findings` | settles the named flags, and protects the features from automated selection |
| `set` | `path`, `from`, `to` | the setting takes the value `to`, which may be null |
| `revert` | `to_seq` | the state after entry `to_seq`; 0 is the config as written |
| `sign_off` | `run_id`, `feature_signature`, `features`, `signed_features` | none; the register gate reads it |
| `register` | `run_id`, `model_version`, `model_hash` | none; written by `register` after publishing |

An operand on an operation that does not take it is refused, also when it is null
(`OPS_BY_OPERAND`).

**What each operation refuses.** `record_decision` takes exactly one operation per call.
- **Any feature operation:** a name that is no candidate, each with its closest names. The known
  columns come from the saved model input, else from EDA's ledger
  ([config](config.md#phase-2-requirements), requirement 7); before either exists the name is
  checked against the candidate patterns and the call says so. Reading a model input may start a
  Spark session.
- **`exclude`:** a feature already excluded; the message points to `update_reason`.
- **`include`:** a feature that is not excluded.
- **`keep`:**
  - an excluded feature (include it first);
  - features whose open flags differ, when `findings` is left out: record one keep per set of
    flags. Left out, it takes the features' open flags;
  - a named finding that is not open on every feature, or an empty list while flags are open;
  - named findings when there is no Feature Checks result. Without a result a plain keep settles
    no flag, and the call says so.
- **`set`:** more than one path; a path that is not loggable; a path under a step the config turned
  off; a value the schema refuses; an unknown column name; for `time.validation_period`, null
  (write that in the config file) or a period Feature Checks has compared.
- **`revert`:** an entry the log does not hold, or the last one; a state whose validation period is
  null where the current one is set, or a compared period. It prints what it undoes, one line per
  kind.

Rejecting features at the sign-off is an `exclude` with `stage="sign_off"`, then a new training
run.

### Which settings a `set` may touch
`LOGGABLE_SETTINGS` (`config/replay.py`) maps each allowed path to the first stage that must
rerun; the tables in [config](config.md#the-modelling-fields) mark the same fields. A field added
to the schema is not loggable until it is listed there.

Never listed, and why:
- **The data definition** (sources, keys, eligibility, target, window, candidates): another
  population or target is another data definition, with its own log.
- **`decision`** (type, metric, baselines): declared before any result is seen (`CLAUDE.md` §4.3).
- **`data.split` and `training.seed`:** a seed must not be picked after seeing its result.
- **`training.path`:** one value until Phase 3.
- **`monitoring`:** no stage reads it yet.
- **`product` and `activity`:** labels, edited in the config file (D-128).

### From entries to the resolved config
`replay(cfg, entries, raised)` is a pure function; `raised` is Feature Checks' stored findings.
1. It walks the entries once, in order, and keeps the state after each. A `set` changes the
   settings; a `revert` takes back the state stored for its `to_seq`, so a revert of a revert
   works.
2. It revalidates the config. Values the task fills when null
   ([config](config.md#the-modelling-fields)) are filled again, so a `set` on
   `training.objective` also moves a calibration method nobody wrote.
3. It writes three sorted lists: `features.excluded` and `features.kept` from the entries in
   force, `features.held` from the open flags. A config file may not carry them.

A **stale** entry stops the replay, citing its `seq`: its feature is no longer a candidate, its
path is no longer loggable, its step is turned off, or the schema now refuses its value. Correct
the config file so that the entry applies again, for example by turning the step back on. A
`revert` does not help: the replay checks undone entries too, and no entry can be recorded while
one is stale.

**An open flag** is one the stored findings raise on a feature and no effective `keep` settles.
- A keep names findings, not values: it stays valid when the same finding comes back with other
  numbers, and a different finding on the feature opens again.
- A finding no longer raised releases its features at the next Feature Checks run.
- Without a Feature Checks result nothing is held; Training refuses to run then (D-031).
- A result of another `schema_version` is not read: it holds nothing and one printed line says to
  rerun Feature Checks. Training and `register` refuse without a result this version reads.
- A `revert` undoes people's entries only: it never releases a held feature that no keep
  released.

`resolve_config(cfg, env, upto=n)` replays the entries up to `n` against **today's** findings. It
shows what the decisions were, not which features were held then; a run's own resolved config
does.

### The final config as one file
Every stage from EDA on stores its resolved config as `resolved_config.yml`, without a header.
`resolve_config(cfg, env, save_to=path)` writes the same YAML under a header that names the source
of every changed value:
```yaml
# resolved: cc_acquisition + entries up to #14 (input hash 3f…)
# entry 14 reverted to the state after #8
# training.max_iter: #3
# features.excluded.nationality: #4
# features.held.branch_code: quality.high_cardinality
```

### One entry
Stored as `<seq>.json`; an operand appears only on its own operations.

| Field | Content |
|---|---|
| `seq` | the entry's number, from 1 |
| `time`, `by` | when (UTC), and who: `{kind: person, id: <user id>}`; the kind `rule` has no writer |
| `stage` | the stage the decision belongs to, one of `STAGE_NAMES`. By default Feature Checks for a feature operation, the setting's stage for a `set`, the first undone entry's for a `revert` |
| `op` and its operands | the table above |
| `reason`, `evidence` | why, and what it rests on (a report view, a run) |
| `data_definition_hash`, `hash_version` | the data definition the log belongs to |
| `log_schema_version` | the entry format, 1 |

A `keep`'s findings are written `<step>.<finding>`, e.g. `leakage.too_strong`. A `sign_off` holds
each final feature as the signature covers it: name, kind, level order and monotone direction.

### Storage
Everything sits on the workspace's disk, under
`<roots.data>/<use_case>/04_feature/<ddh>/` (D-136):

| File | What it holds | Written |
|---|---|---|
| `decisions/<seq>.json` | one entry, four digits (`0001.json`) | once, never overwritten but by `update_reason` |
| `definition.json` | the hashed fields of the data definition, its hash, the versions, the use case and the entity | with the first entry, never again. Damaged: delete it, and the next entry writes it |
| `compared_periods.json` | every period a Feature Checks run has compared | by Feature Checks and by `copy_decisions`; it only grows. Damaged: restore it. A file of another `compared_periods_schema_version` is refused: restore it, or use the framework version that wrote it; it is never deleted, since it lists every period Feature Checks compared |

- **Two writers at once:** the second one fails and is told to run the decision again; nothing is
  overwritten. A `register` entry takes the next number instead, up to `REGISTER_ATTEMPTS` times.
  If all fail, the version stands, and running `register` again writes the entry.
- **A wrong root shows itself:** the first entry prints `starting a new audit log at <folder>`, and
  `load_entries` warns when the data definition has no folder at all.
- **Fails loud, naming the file:** a corrupt entry, one of a newer format, an entry without
  `log_schema_version`, one under another data definition, or a config of another entity than the
  environment file's.
- **Not detected:** a lost entry file. Numbers may have gaps, so only a `revert` that names the
  missing entry fails. A `compared_periods.json` deleted by hand reads as "none compared", and a
  period whose drift EDA showed before any Feature Checks run can still become the validation
  period (D-088 covers Feature Checks' look only).
- **Smaller designs, not taken:** a log without `set` and `revert` (about 200 lines less) loses
  the reason beside a changed setting and the undo by number; a `decisions:` list in the config
  with no log (about 1,200 lines less) loses the append-only trail with time and person.
- **Compared periods:** a period Feature Checks compared can never become the validation period,
  also after a `revert`, since people have already decided on its values (D-088, `CLAUDE.md`
  §4.4).

A registered version carries the whole log as `decisions.json` (`export_log`), taken just before
it is published, so its own `register` entry is not in it ([lifecycle](lifecycle.md)).

From release 1.0, renaming a loggable path or adding an operation or a field bumps
`log_schema_version` and needs a migration of the stored entries; until then the format changes in
place (D-007 (c)).

### The sign-off and the register entry
- `sign_off(cfg, env, run, reason)` reads the run's final features from its bundle and records
  them with their **feature signature**: each feature's name, kind, level order and monotone
  direction. It refuses an incomplete run and a run of another data definition.
- It covers **every run of the data definition with the same signature**, earlier ones included,
  so a retrain that keeps the features needs no new sign-off. The latest one in force counts
  (`signed_off`), and a `revert` past it undoes it.
- `register` refuses a run when, after the sign-off, one of its final features was excluded or
  became held. The gate's full rules: [lifecycle](lifecycle.md#the-gate).

### Correcting a reason
`update_reason(config_path, seq, reason)` rewrites the reason of a person's `exclude`, `include`,
`keep`, `set` or `revert` in its file. No hash, replay or gate reads a reason, so nothing reruns;
files written before keep the old text. A sign-off's reason cannot be changed.

### Copying decisions to a new data definition
`copy_decisions(config_path, from_definition)`, or `decide <config> --copy-from <definition>`,
copies the feature decisions in force from another data definition of the same use case, named by
its folder under `04_feature/`. Run EDA and Feature Checks on the new definition first.
- It copies `exclude` and `keep`. Settings, reverts and sign-offs are never copied.
- Each copy is a new entry by the current user, with the original's reason, stage and evidence and
  one line of evidence naming the source entry, its writer and its time.
- A keep settles only the flags open here, so it may become several entries.
- A decision that cannot be copied is printed with why: the feature is no candidate here, it is
  decided here already, or the flags kept there are not the ones open here.
- A copy carries decisions taken knowing the periods Feature Checks compared under the source
  definition (D-088). When this config's validation period in force is one of them, the copy is
  refused and nothing is written; otherwise they join this definition's `compared_periods.json`,
  also when no decision is left to copy, so a later `set` of the validation period to one of them
  is refused.

### Reading the log
`show_decisions(cfg, env)` gives one row per entry: `seq`, `time`, `by`, `stage`, `op`, `run`,
`what`, `reason`, `evidence`. `what` reads as text: `a, b (settles leakage.too_strong)`,
`training.max_iter: 60 → 300`, `to #8`, `61 features (signature …)`, `v001 (model …)`.

### Worked example
Feature Checks flags nine features of the example card use case: two leaks
(`leakage.too_strong`), five unstable login counts (`stability.concordance_unstable`), one column
that is always null and one near-constant. The entries then follow:
1. `exclude` the two leaks: "Set after the offer, not known at scoring time".
2. `keep` the five login counts, settling `stability.concordance_unstable`: "Digital adoption
   trend; monitoring watches it".
3. `set training.max_iter` from 60 to 300: "AUC still rising at the last trials".
4. `exclude nationality`, stage `sign_off`: "Not used for product targeting".
5. `sign_off` the retrained run; `register` then writes entry 6.

| After entry | Excluded | Kept | Held | `training.max_iter` |
|---|---|---|---|---|
| none | 0 | 0 | 9 | 60 |
| 1 | 2 | 0 | 7 | 60 |
| 2 | 2 | 5 | 2 | 60 |
| 3 | 2 | 5 | 2 | 300 |
| 4, 5, 6 | 3 | 5 | 2 | 300 |

The two features still held never had a decision: they stay out of training, and the sign-off
covers the list without them. The config file is unchanged throughout.

### Code map
- `config/replay.py`: the entry model, the operations, `LOGGABLE_SETTINGS`, the replay, the held
  set, the sign-off lookup, `check_resolved`. Read it first.
- `config/audit_log.py`: the files, `record_decision` and its checks, `resolve_config`, the copy,
  the sign-off and register writers.
- `config/names.py`: the check of typed names; `runs.py`: `sign_off`; `__main__.py`: `decide`.

### Interface
Public ([architecture](../architecture.md) → Public API):
- `record_decision(config_path, *, exclude, include, keep, findings, set, revert_to, reason, evidence, stage, env_path) -> Entry`: one decision.
- `update_reason(config_path, seq, reason, env_path=None) -> Entry`: a reason corrected in place.
- `copy_decisions(config_path, from_definition, env_path=None) -> list[Entry]`: the feature decisions of another data definition.
- `sign_off(cfg, env, run, reason) -> Entry`: a run's final features approved.
- `show_decisions(cfg, env) -> pd.DataFrame`: the log as a table.
- `load_entries(cfg, env, *, warn_if_missing=True) -> list[Entry]`: the entries, checked.
- `resolve_config(cfg, env, upto=None, save_to=None) -> UseCaseConfig`: the config after replay.
  `cfg` is the config as loaded: a resolved one is refused, and so is an `upto` outside the log.

CLI: `python -m core_modelling decide <config> --reason "…"` with one of `--exclude`, `--include`,
`--keep` (with `--findings`), `--set PATH=VALUE`, `--revert-to N`, `--sign-off --run r007` or
`--update-reason N`; or `--copy-from DEFINITION`, which takes no `--reason`. `--evidence` adds what
the decision rests on. The `stage` is chosen in Python only.

## Open questions
- **Re-keying an orphaned log.** A framework upgrade that moves the data-definition hash leaves the
  log under the old folder. `definition.json` holds what a tool needs to find and re-key it; the
  tool is not designed; it belongs to the 1.0 hardening ([roadmap](../roadmap.md) → Stage 3).
