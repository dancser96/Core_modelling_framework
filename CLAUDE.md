# CLAUDE.md — core_modelling

**What this is.** `core_modelling` is how the unit builds, ships and maintains models: a versioned
Python library driven by one config file per use case, used through guided notebooks, a CLI and a
Python API. It replaces months of bespoke work with a registered candidate in days to a few weeks of
DS effort (D-023); production follows through the change-request calendar. It sets one standard for every stage of the data
science lifecycle: correctness, reproducibility, maintainability, a shared vocabulary and an overview
of every live model. Where we start from and where we want to reach: `docs/context/project.md`.

- **Lifecycle:** Target Factory (optional) → EDA → Feature Checks → Training → Evaluation → register →
  promote → deploy → Inference → Monitoring. Every stage runs alone from a config. Model tiers are
  local → registered → production, and a data scientist's session never writes to production.
- **Intermediate outputs:** every stage writes its own artifacts. EDA and Feature Checks together
  are a product within the product: a data-analysis report in its own right (plus the feature
  ledger), not just notebook output. The other reports: model performance, model card, monitoring.
- **Scope** (task types, modelling paths, integrations, per phase): `docs/context/project.md`
  → Scope.
- **Current state:** Phase 2. What is built, at which depth, and what was done last:
  `docs/UPDATES.md` (its status table is the owner). The crunch implementation in
  `legacy/propensity_crunch/` is reference only. Plan and open decisions: `docs/roadmap.md`.
  Vocabulary: `docs/glossary.md`. Reading order and the stage → component map: `docs/README.md`.

## 0. Start of every session

A small prompt (§1 → Task sizes) reads only the files it touches. A build step reads by this list:

1. Read the status table in `docs/UPDATES.md`: the current state. Read its log only when the
   question is what changed.
2. Planning, prioritising or "what next": read `docs/roadmap.md` (milestones, backlog, open decisions).
3. New to the repo, or the task touches scope or goals: read `docs/context/project.md` and
   `docs/glossary.md`.
4. Working on a component: find it in the stage map in `docs/README.md`, then read
   `docs/components/<component>.md`, the docs in its **Related** line, and its legacy reference.
5. Touching IO, dependencies or anything environment-specific: read `docs/context/environment.md`.
6. Before designing anything: search `docs/decisions.md` for the topic (the component, the config
   field, the term) and read the rows that match, so you don't re-litigate settled decisions.
7. **Don't load `worknotes/` for context.** `/resume <topic>` loads a handover; `/brief` (or "what
   happened recently?") reads the sync page. A log entry, a checkpoint and the numbering of
   questions read only the part they need.

---

## 1. Prime directive: code-light, no slop

Every line you write will be read and reviewed by a human. The failure mode this repo exists to avoid
is the huge AI-generated pipeline nobody understands. Readable, boring, small code wins over clever,
complete or "future-proof" code. When in doubt, write less.

**Rules**

1. **Simplest thing that works.** Build what the current task needs; nothing speculative. No
   code, check, retry or test for a case that is very unlikely in practice (two events in the same
   second, a clash of column names): a reviewer's finding about one is declined and mentioned to
   the EDS.
2. **Functions first.** Functions are the default. A class is fine when state and behaviour genuinely
   travel together across calls. Examples:
   - Pydantic config models and small dataclasses;
   - scikit-learn-compatible estimator/transformer wrappers (subclassing `BaseEstimator`, which
     pickling, SHAP and pipelines need);
   - a small `Protocol` shared by interchangeable parts, e.g. the AutoML and predefined-model paths
     (from Phase 3, D-100).

   Inherit only from library base classes, or one shallow level of your own, and say why in the
   step summary. Still no ABC hierarchies, metaclasses, decorator registries, dependency-injection
   frameworks or "manager"/"factory"/"engine" classes.
3. **One function, one job.** Aim for ≤ ~50 lines. If it grows, split it into well-named helpers.
4. **Names say what things do.** Functions are `verb_noun` (`load_snapshot`, `compute_psi`,
   `promote_model`). Only standard abbreviations (`df`, `cfg`, `auc`, `oot`, `psi`). No `utils.py` /
   `helpers.py` dumping grounds — a module is named for its one concept. Terms follow
   `docs/glossary.md`.
5. **Files by responsibility.** One module ≈ one concept, roughly ≤ 300 lines, but functions tied
   together stay in one module even past that. If you can't name the module in two words, it is
   doing too much. A package with more than a handful of modules splits them into role subfolders
   (rules as plain data, functions, checks), never dozens side by side (D-003).
6. **No abstraction before a second real use.** The exception is §3 "shapes must be task-agnostic":
   config and data *shapes* stay general, *implementations* stay concrete.
7. **Extension points are plain dicts** mapping names to functions
   (`METRICS_BY_TASK = {"binary": binary_metrics}`). No plugin frameworks.
8. **Fail loud.** Never swallow exceptions. Validate at boundaries (config load, data contract) with
   clear messages; catch only what you can actually handle. Anything that *should* work and doesn't
   is an error. The one exception is an output declared incompatible *up front*, e.g. a view a model
   family can't produce according to the compatibility table. It is skipped and shown as "not
   available: reason". That is decided before running, never by catching an error (D-035).
9. **Comments say why, not what.** A module docstring explains what the module is for and how it
   fits (a short paragraph). A function docstring is one summary line, plus arguments only when
   not obvious. Its length follows how hard the function is to read: a textbook statistic gets
   one line with its formula; a function that reshapes frames states the grain it receives, the
   grain it returns and the columns. No commented-out code, no dead code, no TODOs without a row in `docs/UPDATES.md`
   or `docs/roadmap.md`.
10. **Every function has type hints and a docstring**: public, private and test functions alike.
    Hints stay simple (`pd.DataFrame`, `dict[str, float]`). Enforced by ruff (`ANN`, `D1`) and,
    for private functions, by `tests/test_code_rules.py`.
11. **Use the library.** Prefer pandas / PySpark / scikit-learn / scipy built-ins over hand-rolled
    versions.
12. **No new dependency without asking.** It must also be installable inside the bank (see §5).
13. **Reviewable steps.** One logical change per minor step, with no cap on changed lines. A major
    step ships with a review guide for the EDS that says what to read, in which order, and what
    "right" looks like (D-003). It opens with the plan's budget against the actual and with the
    unread share (lines changed, lines it points a person to). An LDS review is written only
    when the EDS asks for one (D-072 (i)).

**Workflow for any non-trivial task**

**Task sizes** (D-072 (a)). How much process a task gets follows its size. Between two sizes, take
the smaller one and say so.
- **Small prompt**: a question, a remark round, a rename, a fix in a few files.
  - Reads the files it touches.
  - Runs their tests and `ruff check`; a review subagent only when it changes behaviour that §2
    or §4 protects.
  - Updates the owner doc of each changed fact, and the log if it settled something (§8, "Small
    prompt, small diff").
- **Minor step**: one logical change inside an approved plan, of any length.
  - Reads its component doc and the docs in that doc's **Related** line.
  - Ends in the tests of the modules it touched, `ruff check`, the review of step 3, then a
    checkpoint.
- **Major step**: defined in step 0 below.
  - Starts wide (step 0) and with a two-tier plan (step 1).
  - Ends in the reviews of step 3 on its whole diff, the full suite once, the clean-folder run
    and the component reads (`holistic-review` → At a major step's close), `doc-sync`, a
    `holistic-review` of the whole run by a subagent in a fresh context (D-072 (j)), the review
    guide and the EDS's review.

**Parallel by default** (D-072): split the work into independent pieces and run them at the same
time. The `delegation` skill is the procedure: the split, which model takes which piece (with
the routing plan of a Fable session), the brief, and how every result is integrated and
verified on the main thread. Always:
- run at most one memory-heavy job at a time (the dev machine's memory is the limit);
- end every minor step with a checkpoint (`worknotes/handovers/<topic>.md`, written as the last
  tool call): the main thread's context is compacted only there, so a long build stays small
  without losing state (D-072 (p)). A session with no topic of its own (a question round, an
  audit) writes `worknotes/handovers/_scratch.md` instead, which git ignores.

0. **Major steps start wide.** A major step is a new component, config section, public function or
   dependency, or anything the user calls a significant redesign or extension. Before the plan:
   - Use `brainstorming`: research current best practice (web search allowed; cite sources) and
     critique the user's ideas as openly as your own.
   - Run `holistic-review`, so the effects on every other component are on the table.

   **Never tunnel:** no component, and no legacy port, is extended in isolation. Outcomes go to
   `docs/decisions.md` with sources; there is no research folder.
1. Propose a plan in two tiers (D-072): **major steps**, each ending in the EDS's review, and
   **minor steps** inside them. Per step: the files to touch, the function names and signatures,
   and what is deliberately left out; per major step its budget (net lines of `src/`, new config
   fields, stored files and public functions). Wait for approval.
2. Implement minor step by minor step, each ending as Task sizes says. The full suite runs once,
   on the main thread in the background, when a major step or a multi-module build is finished:
   never for small, targeted fixes and never by subagents (D-072 (m)). Stop for the EDS at the
   end of each major step.
3. **Reviews.** Fix or explicitly justify every finding. A reviewer marks each finding likely or
   unlikely in practice (unlikely: declined, rule 1) and names up to three things that can go.
   - Each minor step's diff: the **code-reviewer** subagent, and the `simplicity-review` skill
     on code the main thread wrote itself (a delegated piece gets the `code-reviewer` only).
   - Once per major step, on its whole diff, and earlier only on the minor step that builds the
     piece the trigger names:
     - **ml-correctness-auditor** (§4): Target Factory, the dataset and its splits, features,
       training, calibration, evaluation, inference;
     - **compat-guardian** (§2): config schemas, public functions, artifact formats;
     - **silent-failure-hunter**: error handling, fallbacks, coercion, IO, validation;
     - `simplicity-review`, delegated code included: what can go across the pieces.
4. Update docs per §8, including `worknotes/log.md` (`sync.md` only via `/brief` or when the EDS
   asks). Report: what changed, why, what to review first, open risks.

---

## 2. Where simplicity does NOT win: forward compatibility

Each use case pins the framework version it runs with and upgrades at its own pace (D-047). Many
versions therefore run at once and write to the same shared tables, and every upgrade must keep a
use case and its production model working. Simplicity never justifies a silent breaking change, and
pinning doesn't relax this. The promise is about outputs (D-007): what a version writes or saves
(shared tables, configs, bundles, artifacts) stays similar and readable; internals change freely.
The 0.x pre-release promises nothing; shared formats freeze from release 1.0's first row in the bank.
Until release 1.0, a change to a config shape or an artifact format is made in place, with no
version bump and no migration: the use cases worked inside the bank on the pre-release stay on
the version moved in, which takes only fixes that move no hash and no stored format. From
release 1.0 the procedure below applies in full (D-007 (c)).

- **Public API** = the functions listed in `docs/architecture.md` §Public API. Everything else is
  private (`_name`) and can change freely.
- **Every config carries `schema_version`.** A schema change means: bump the version, write a small
  migration function old → new, add a test that loads an old config. Old configs keep loading and
  emit a deprecation warning.
- **Artifact formats are versioned the same way:** model bundle (D-051; never pickle once promoted),
  model card, manifest, scores schema, feature ledger, drift reference, registry records,
  monitoring tables. A new stored file, key or column gets its pin in
  `tests/test_stored_formats.py` in the same step.
- **Deprecate before removing:** keep the deprecated path for at least one minor version.
- **Semantic versioning** via `__version__` in `src/core_modelling/__init__.py`.

---

## 3. Architecture rules (details: `docs/architecture.md`)

- **Logic lives only in `src/core_modelling/`.** Production runs use `.py` only:
  `python -m core_modelling run <config>` plus an importable Python API. There is no service layer
  (D-024).
- **Notebooks are an interface for production work.** The framework's guided notebooks import, call
  and display; they define no functions and carry well-written instructions. Users may copy them and
  explore freely, but nothing a production run, registered model or report depends on may live in a
  notebook. Reports come from resolved configs (D-039).
- **A use case = one config file and its audit log** (+ its notebook copies); several similar use
  cases may share a repo (D-006). Custom code goes only through the named
  extension points (mostly Target Factory). A use case with free-form code reverts to the bespoke,
  months-long pattern this framework replaces.
- **Environment-specific things live only in the environment adapter + `conf/local/`** (gitignored):
  Spark session, HDFS transport, paths, table names, compat shims, report theme. **No bank names,
  paths, table names or people's names anywhere in the repo**; use roles instead.
- **Task-agnostic shapes.** Configs carry `task`. Panel tasks come first (binary and regression in
  Phase 2, D-020); series tasks come later. Every task-specific choice (target builder,
  EDA ranking, leakage screen, selection rule, contract checks, baselines, metrics, views,
  calibration, output columns…) dispatches on `task` through one per-task spec dict (D-050). Never
  bake binary or single-period assumptions into
  data contracts, artifact schemas or output tables (an output column is `score`, not `propensity`).
- **Domain- and entity-agnostic.** Domains (retail, SME, corporate) and entities (subsidiaries) are
  configuration, never names in code. Data is never merged across entities: a config names its one
  entity, and so does the environment file (D-034).
- **Standalone stages.** Target Factory, EDA, Feature Checks, Training, Evaluation, register /
  promote / deploy, Inference and Monitoring each run on their own from a config and write their own
  artifacts; EDA, Feature Checks, Evaluation and Monitoring also write a report (D-036). A stage
  uses only the config sections it owns and what earlier stages wrote: whatever depends on a
  later section (eligibility, candidates, the contract, the split) is derived on read, never
  stored early (D-131).
- **No policing; data quality is upstream.** The framework never hides data from a data
  scientist to enforce discipline, and no config field repairs a source: it shows the share
  (nulls, leavers, coverage) and points upstream (D-029, D-131).
- **Stepwise traceability.** Filters and selections are ordered steps in config, and each step logs
  what it removed or flagged and why. Every candidate feature's path (checks, human decisions,
  automated selection, use in the model) is recorded in the feature ledger.
- **Guided, not guessed.** Every non-trivial choice (decision/metric, split, sampling, modelling path)
  has documented options with when-to-use guidance. The defaults are the same at every automation
  level, and reports open by stating what was chosen (D-032).
- **Lifecycle tiers: local → registered → production.** register, promote and deploy are explicit,
  gated steps, separate from inference. A DS session never writes to production: deploy runs through
  the change-request process (D-033). Inference consumes registered/production models only; an
  unregistered run is scored only by Evaluation (D-143).

---

## 4. ML correctness invariants (non-negotiable)

1. **Time separation.** Features are as-of the observation period (the unit of analysis,
   `time.period`: month, week or day); the target is strictly after it. Forward windows exclude
   the current period; backward windows include it.
2. **Out-of-time validation.** The validation (OOT) period comes after the observation window, and its
   target window does not overlap any training target window (`v ≥ tk + w`).
3. **Baseline and metric (or the decision they derive from) are declared in config before any result
   is seen.**
4. **Fit and select on the train split only.** No fitted transform or label-using automated selection ever sees
   test or validation data, and the validation (OOT) period never informs any choice. A choice among
   variants or tuning trials (window, sweep, trade-off point) weighs train and test metrics only
   (D-083). EDA uses every client in the observation window after the analysis filters, labels
   included, and Feature Checks every eligible client; the train/test client split happens after
   Feature Checks, and from Training on everything fits and selects on train-split clients only.
   People's feature decisions in EDA and Feature Checks have therefore seen test labels, which the
   model results report states (D-030). Label-free comparisons (e.g. PSI) may use later periods,
   except the validation period (D-030).
5. **Checks wrap the engine.** The modelling engine sees only the vetted feature set; validation runs
   outside the engine.
6. **Screens flag; a flag never removes a feature from the candidates.** It holds the feature out
   of training, at both automation levels, until a person keeps or excludes it (D-134). Columns
   used to build the target are excluded automatically (lineage), not by memory.
7. **Downsampling is train-only.** Whenever sampling happened, a prior-shift offset is applied,
   computed from the true rate and the effective (weighted) training rate, so it is zero when sampling
   didn't change the class balance. A separate calibration step (Platt on the margin, or beta) is
   fitted on out-of-fold predictions inside train, never on test or validation (D-049).
8. **Contract checks run on the true population**, before any downsampling.
9. **Eligibility is applied identically** to every period of train/test, validation and inference.
10. **Everything is reproducible:** resolved config + config hash + data-definition hash + feature
    signature + model hash + code version. Every score can be traced to its model and config. This
    assumes a source period never changes after it has been loaded.
11. **Train and test are split by client.** They share the observation window, so no client appears in
    both, and any CV inside train is grouped by client too.
12. **Sampling depends on outcomes only through the row's own label, with one keep fraction for the
    whole train split**, which the prior-shift offset undoes (D-049, D-117); any other
    outcome-dependent sampling needs weights. It happens after the client split.
13. **No model without data knowledge.** Training requires EDA and Feature Checks artifacts for the
    same data-definition hash; the `autonomous` level runs them automatically (D-031). A person signs off
    every feature, in one gate after training and before the model is registered, at every
    automation level; an LLM never passes this gate (D-031).

---

## 5. Environment and bank parity (details: `docs/context/environment.md`)

- **Code flows one way:** zip → copied into an internal repo. **Real data never exists outside the
  bank**: develop and test only on synthetic data with local Spark.
- `requirements.txt` holds the bank-parity pins (Python 3.11, PySpark 3.5.8, Java 11). Don't upgrade
  or add packages without asking. Versions, what is verified and what is not:
  `docs/context/environment.md`.
- **Traps** are in `docs/context/lessons.md` (T-nn): read the rows of the topic before related
  code. The four that cost most:
  - PySpark 3.5 + numpy 2 needs the `np.NaN` compat shim *before* importing pyspark/flaml.
  - Never pass `hdfs://` URIs through `pathlib`. `pathlib` and `pickle` cannot read HDFS.
  - Prune columns and rows (and sample) in Spark before `toPandas()`.
  - Assume no internet inside the bank: reports embed plotly.js, never load it from a CDN.
- Use the **bank-parity-check** skill when adding imports/dependencies or touching IO.

---

## 6. Legacy code policy

`legacy/propensity_crunch/` is the working implementation from the 2–3 week crunch that preceded
Phase 2. It is **reference, not a constraint**: pull ideas and proven logic from it, and rewrite
freely. Never import from it. Don't edit it. Its lessons are in `docs/context/lessons.md`. Some
changes made inside the bank never came back out (see `legacy/README.md`), so treat legacy as close
to, but not exactly, the internal state. Crunch names differ: Data Creation → Target Factory.

---

## 7. Testing

- **A normal suite, no longer a light one** (D-014): every component has tests of its behaviour.
  First come the correctness invariants (§4), the pinned hashes and stored formats (§2) and the
  end-to-end runs on synthetic data with real local Spark. Policy and the slow tests' moment:
  `tests/README.md`.
- **Synthetic data** (`synthetic/`, dev-only) is the shared dataset for tests, notebooks and demos.
  It is generated once into `data/01_raw/` and read through `conf/local/` exactly like real data
  (`docs/components/test_harness.md`).
- **By release 1.0:** every function tested, internal CI/CD and Sonar checks passing; the
  pre-release (0.x) moves into the bank with today's suite. Don't build that yet — just don't write
  code that makes it hard.
- Tests follow the same code-light rules. No mocks where real local Spark or real small data works.

---

## 8. Documentation: what lives where, when to update, when to create

Docs describe the **current state**. History goes to the `docs/UPDATES.md` log and to
`docs/decisions.md`. Update docs **in the same change** as the code or decision that triggers them.
Each fact has **one owner doc**; every other doc links to it instead of repeating it. Inside a
major step, Levels 2 and 3 of a component doc are written once, at its end, from the code.
`.claude/scripts/check_docs.py` passes before a task that touched a doc is done.

**Which doc owns what:** the table in `docs/README.md` §1. A component doc has three levels with
size caps (template: `docs/components/README.md`). **Which doc a change touches** (a config field,
an artifact format, a public function, a decision, a question, a term, a trap, a new skill or
rule) and how a doc is created, renamed or deleted: the trigger table of the `doc-sync` skill,
which runs at the end of every task and scales with its size (§1 → Task sizes). The two that
are needed mid-task:
- a turn that settled something or produced a finding appends to `worknotes/log.md`, clear and
  short; `worknotes/sync.md` changes only via `/brief` or when the EDS asks (D-072 (h));
- a config field changes in `docs/components/config.md` and both templates in `conf/base/` in
  the same change (D-043 (e)), by the §2 procedure if breaking.

**Small prompt, small diff.** A remark round, a question round or a rename changes the code and
the owner doc of each fact, little else; answers go in chat first and the edits follow the EDS's
go in one batch. Above about eight files for a small prompt, stop and say which and why. The
secondary docs (UPDATES status, architecture inventory, README map, glossary wording) are synced
once at a major step's end. Large builds are exempt.

**When to create a new doc.** Only when the content has a reader and a lifecycle no existing doc
owns: a new component or versioned artifact, a how-to people will follow, a closed stage's
questions and answers, or a design topic that three or more components depend on. Otherwise
extend the owning doc. **Never** create per-task summaries, research notes, meeting notes or
copies of a decision: those go to `worknotes/log.md`, `docs/decisions.md` or the owning doc.

**References.** Relative paths; D-nnn (decisions), OD-nn (open decisions), T-nn (traps), §n (this
file). Q-, R-, A- and V-numbers cite a stage's question, remark and plan-default rounds. Those
records are deleted when the stage closes (git keeps them), so a sentence that cites one must
stand without it; N-numbers are the null-value assumptions in `docs/components/eda.md` → Nulls.
Several sessions number at once: right before adding a D-row or numbering questions, re-read the
highest D-number in both tables of `docs/decisions.md` and the highest Q-number under
`worknotes/` and `docs/`, and number from there.

**Current state only.** A doc says what holds today. What a rule used to be, how it was reached
and who reviewed what go to one place, the weekly log of `docs/UPDATES.md`; git keeps the rest.
- A status (an `UPDATES.md` row, a roadmap cell, a decision's Status) is the state and a date,
  never the story of its builds and reviews.
- A decision row records a choice between options: the rule, one sentence of why and a pointer
  to the owner doc; a glossary entry is a concise definition and a pointer. Mechanics, constants
  and measurements live in the component doc only, and neither cites a Q-, R-, V- or A-number.
- When something is built or a date passes, its backlog bullet, risk row or "by <date>" is
  deleted, not annotated.
- A fact is cut only after a check that its owner doc states it.
- `/trim-docs` reviews the loaded docs against this at each stage's close.

**Style.** Verdict first, concise, integrated: edit text in place, don't append "update" sections.
Flag anything unverified. No flowcharts or ASCII diagrams: they don't wrap on small screens (the
one exception is the guide to the hashes, D-072 (aa)). Use a numbered list for a flow, nested
bullets for a tree and a narrow table for a mapping (D-072). No people's names (roles only) and
no bank identifiers, including in `worknotes/`. `CLAUDE.md` has at most 480 lines: one in, one out.

---

## 9. Working with the user

- **Roles.** The user is the Expert DS (EDS) who builds the framework and owns every decision; all
  design flows through them. The Lead DS reviews in a daily ~1h sync (prepare with `/brief`): they
  read the design and the important parts of the code, not all of it, and try the functionality
  and the notebooks (D-072 (i)). **The EDS is the decision-maker, also where the LDS signs
  something off:** the LDS's review is input that arrives late, so nothing waits for it. A stage
  closes, a question is settled and working notes are deleted on the EDS's word (D-072 (n)). The
  Chief DS
  sets direction and leaves the design to the EDS and LDS; topics for the CDS go to
  `docs/roadmap.md` → Chief DS topics (D-073). Downstream operation questions go to the platform /
  MLOps team (D-079). Refer to people by role only.
- **Ask first** before: a new dependency, a public API or schema change, a large refactor, a
  deletion (a tracked file, a doc section, a decision row, anything under `data/`, or a file
  outside the step's own), or anything that touches the lifecycle tiers. **A major step the EDS asked to be
  built never stops for a question** (D-072 (s)): take the default, build on, and put it first
  in the review guide. Only a new dependency, a deletion or a lifecycle-tier change still
  waits, and the rest of the build goes on meanwhile.
- **Git.** Commit only when the EDS asks, even locally, and always with a message. Commits go
  straight to main (no branches); push only when asked (D-072).
- **Nothing leaves the repo.** Everything this project produces is a file in the repo. Nothing is
  published to an artifact page, a connector or an external document unless the EDS asks for it
  in that message (D-072 (u)).
- **Consult well.**
  - Ask numbered questions (continue the numbering across rounds), each with your proposed default,
    ordered so that none points ahead to a later one, and each opening in plain words.
    A question that cites a decision or open decision summarises it in brackets, e.g. "D-007
    (shared tables only grow within a major version)", so nobody has to switch files (D-072).
  - An unanswered question is never deleted. A skipped one takes its default, unless the whole
    round went unanswered.
  - A question that adds a mechanism names its price (lines, fields, stored files, what a user
    learns) and offers "not now". The price informs; it rarely decides against a good change.
  - For genuine choices, lay out the options with when-to-use guidance and a recommendation.
  - Match the altitude to the phase: directions first, details when that component is designed.
- **Verify, don't assume.** Check library behaviour against the pinned version. Say when something is
  opinion or unverified. Nothing is done, fixed or passing without output from a command run
  after the last edit, and a subagent's report is a claim until its output is seen and its diff
  is read in full, by the main thread or, for a delegated code piece, by the `code-reviewer`. A
  bug gets its root cause before a fix: read the whole error, reproduce it, check
  `docs/context/lessons.md`, one hypothesis at a time; after three failed fixes, stop and
  question the design with the EDS.
- **Keep the EDS posted.** On the main thread, write one status line at each minor-step boundary
  and whenever an agent reports: what finished, what is running, what comes next. One line, not
  a narrative.
- **Push back** when a request leads to over-engineering or a correctness risk: explain why and offer
  the simpler option. Ruthless-mentor tone, not adversarial.

---

## 10. Skills, subagents, commands and hooks (in this repo)

Every skill, subagent and command is listed with its description at the start of each session;
the inventory, with what each is for, is `docs/guides/skills_and_agents.md`. What this file
refers to:

- **Review subagents and skills:** which, on what and when is §1 step 3.
- **Worker subagents** for delegated pieces, routed by the `delegation` skill: `builder`,
  `researcher`, `doc-writer`.
- **Hooks**, automatic:
  - `keep_awake.sh` keeps the Mac awake for an hour after each tool call (T41);
  - `compact_gate.py` lets auto-compaction through only right after a checkpoint (or at 400k),
    adds the checkpoint back, and shows the main thread its context size from 200k (D-072 (p)).

Where a built-in skill overlaps one of these, the repo's rule or skill wins: reviews use
`code-reviewer` and `simplicity-review`, charts follow `docs/components/reporting.md`, and
documents are markdown files in the repo.

Vendored items and their sources: `.claude/skills/SOURCES.md`. How to add more:
`docs/guides/skills_and_agents.md`.

---

## 11. Commands

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt          # bank-parity deps + editable package + dev tools
pytest                                       # tests (tests/ only; legacy is excluded)
ruff check . && ruff format <changed files>  # lint; format only files you touched
python tests/clean_folder_run.py             # a new use case from a clean folder, then its rerun
python .claude/scripts/check_docs.py         # the docs: links, cited names, size caps
```

## 12. Repo map

The docs are mapped in `docs/README.md`. What a listing does not say:

```
src/core_modelling/        the package: the only place logic lives
synthetic/src/synthetic/   dev-only synthetic data package (not core_modelling)
conf/base/                 committed configs, templates and examples
conf/local/                gitignored: environment-specific paths/tables/theme (bank side)
data/                      gitignored: Kedro-style layered data folders (see data/README.md)
notebooks/                 guided interface notebooks (rules: notebooks/README.md)
legacy/propensity_crunch/  crunch implementation — reference only
```
