# M2.4, the bank build: answers record
Every answered question of this stage, as asked, with the EDS's answer verbatim and its outcome
for the plan. The open round is `questions.md` in this folder. Deleted with the folder when the
EDS closes the stage (`worknotes/README.md`).

## Round 0: the scope (asked and answered 2026-12-11)

**Q789. Where does 0.x keep its artifacts inside the bank?**
- As asked. Default: the crunch's layout. The local tier (audit log, EDA, Feature Checks, runs)
  stays on the workspace disk; HDFS takes only what Spark writes, registered versions and
  scores. This replaces D-136 (the HDFS transport arrives for every artifact at once), which
  would rework every stage's IO right before the move and cannot be tested outside the bank.
- Answer: "Mostly agree with default, but at promote I also want the reports to be saved to
  HDFS".
- Outcome: the default stands. A registered version also holds the reports. Read as `register`,
  the step that writes to HDFS in M2.4 (`promote` is M3's); which reports, and whether the
  reading is right, is asked in the design round. D-136 edited; the roadmap's scope states it.

**Q790. Build the driver mode without waiting for a check inside the bank?**
- As asked. Default: yes. A short check inside before the build could drop the piece.
- Answer: "Default".
- Outcome: piece 3 of the scope is built; the first-day checks say which mode the bank's
  environment file sets.

**Q791. What must an upgrade of 0.x inside the bank keep?**
- As asked. Default: the ten use cases stay on 0.7.x, which takes only fixes that move no hash
  and no stored format. So no migration and no frozen run folder before 1.0. This also answers
  the frozen-run-folder reminder.
- Answer: "Default".
- Outcome: D-007 (c) and `CLAUDE.md` §2 edited: changes are made in place until release 1.0.
  `definition.json` beside each audit-log folder is built in M2.4 (piece 8), so a later version
  can re-key a log kept inside. The frozen run folder stays in M5.

**Q792. The crunch's Data Creation also built backward-rollup feature columns; the framework
builds targets only.**
- As asked. Default: the ten use cases read the crunch's enriched panel or the mart as sources,
  and nothing is built for rollups.
- Answer: "Default".
- Outcome: nothing built; the roadmap's left-out table says so.

**Q793. Dates.**
- As asked. Default: M2.4 12-14 to 12-23, the move at its close or in the first working days of
  January, M2.5 to about the end of January, and release 1.0 dated when M4 closes. 02-19 no
  longer holds; this goes to the CDS at the next check-in.
- Answer: "Yeah, these are reasonable yardsticks for now".
- Outcome: the roadmap's dates stand as yardsticks, not commitments.

## Round 1: the design (asked 2026-12-11, answered 2026-12-14)
Each question as asked, then the answer verbatim and its outcome. `[last free change]` marks
an answer that moves a hash or a stored format. Q847 to Q865 are round 2, in `questions.md`.

**The EDS on the round itself:** "Why were questions ordered in this way, where many of them
were pointing at “future” questions? Assuming ordered reading, this made my job much harder.
Also, besides recording answers and updating outstanding questions, make sure there are no
design parts that did not get discussed, feel free to come up with new questions"
Outcome: round 2 is ordered so that no question refers to a later one, each says in plain
words what it is about, and it adds the parts of the design that round 1 left out.

### A. Reading your answers, and the frame of the stage

**Q794. "At promote" in your answer to Q789 means `register`.** M2.4's step that writes to HDFS
is `register`; `promote` is M3's (D-033: register keeps a defended model, promote picks one for
production).
Default: yes, the reports travel at `register`.

**Answer:** "Default"
**Outcome:** The reports and the version travel at `register`.

**Q795. Which reports travel with a registered version?** The model results report and the model
card page are the run's own. The EDA and Feature Checks reports belong to the data definition
and are rewritten by a rerun, so the ones on disk may be newer than the run.
- (a) the run's own two;
- (b) those, plus the EDA and Feature Checks reports when their run tokens are still the ones
  the run was trained against; otherwise the record says "not available: rerun since training";
- (c) all four, whatever their tokens.
Default: (b). About 18 MB per version on synthetic data.

**Answer:** "When starting a training run, there has to be a “same data-defined” EDA and Feature Checks available, no? If yes, you should save a version of the report, otherwise what do those hashes even do if data/workflow is not retrievable? Like it’s basic workflow hygiene that when registering/promoting a version, all workflow parts are available"
**Outcome:** All four reports travel, each the one the run was trained against. A rerun of EDA replaces its report, so Training keeps a copy of both in the run folder when the run trains, and `register` ships those. The cost is asked as Q858.

**Q796. If the stage runs late, what gives?** The research added four things the scope table
does not name and that cannot be skipped: a builder for one period's eligible rows, a place for
Evaluation's scores table on a cluster, a type check at scoring, and a way to read a report back
from HDFS.
Default: the scope gives, the date holds, in this order: dev mode (Q835), the wheel packaging
(Q838), retire (Q818), the overview's extra columns (Q837), executor-mode polish. Never cut: the
register gate, the write-once batch, driver mode, the transport, the hardening.

**Answer:** "Nothing gives, I’ll just work more if needed"
**Outcome:** The whole scope is built; there is no cut order. Dev mode, the packaging and retire were each answered on their own (Q835, Q838, Q818).

### B. Where things live, and the transport

**Q797. Five facts only you have from inside the bank.** My assumption for each is the default.
1. The notebook's Spark session is a classic one (`spark.sparkContext` works), not Spark
   Connect. Assumed: classic, as in the crunch.
2. A source is one table or path holding every period, not one per monthly extract. Assumed:
   one table with a period column.
3. The workspace's disk outlives a session, and that is where the crunch kept its runs.
   Assumed: yes.
4. A data scientist can create folders under the HDFS sandpit, and others can read them by
   default. Assumed: yes to both.
5. How long one zip takes to get in. Assumed: days, so a fix found inside is costly.

**Answer:** "All your assumptions are right. Getting a zip in itself is quick, the problems would be a) the minor bits needing to be refixed every time within the bank environment and b) while I can download from GitHub as a zip, Security does get notified so would preferably minimize the number of times this has to be done."
**Outcome:** The five assumptions hold. The build aims at one zip: everything that differs inside sits in files no zip contains (Q850, Q851), and what can only be seen inside is looked at before the build (Q848).

**Q798. The transport's mechanism.** The roadmap says `hdfs dfs`; the evidence argues against
it.
- (a) The Hadoop file-system API through the Spark session's JVM. One code path for a local
  path and `hdfs://`; the exclusive operations a version number needs; tested outside the bank
  on the real classes; the same identity Spark already reads HDFS with. Costs: it uses two
  private attributes of the session (`_jvm`, `_jsc`), it does not exist under Spark Connect,
  and `register` and the listings then need a session.
- (b) `hdfs dfs` as subprocess calls. Proven by the crunch. No exclusive operation, a second or
  so per call, and outside the bank it runs only against a stand-in.
- (c) Both, chosen in the environment file. Twice the code and the tests.
Default: (a) alone. If Spark can read `hdfs://` there, this API works too, since Spark uses it.
The first-day check (Q839) proves it before any use case. Roadmap piece 1 changes its wording.

**Answer:** "I don’t understand the difference between the two options, please explain"
**Outcome:** Explained in chat on 2026-12-14 and restated as Q849.

**Q799. What a path means.** One rule, so Python and Spark never read one string two ways:
- the local tier (`roots.data`) is Python's and stays a bare local path; a URI is refused there,
  as today;
- everything Spark or the transport touches (the roots of Q800, a parquet source's path) is
  resolved by Hadoop. On a laptop a bare path is fine. When `spark.master` is not local, the
  loader refuses such a path without a scheme.
Default: as stated.

**Answer:** (one answer for Q799, Q800 and Q801) How I want this to work is that there will be a set hdfs path which effectively acts “on the same level” as the roots.data folder. Obviously, upstream model input could arrive from a different path, but otherwise everything “local” stays as it is right now on this Mac and when something gets “registered”, the relevant bundle gets pushed to hdfs, obviously losing the r007 identifier, replaced with proper names. The one difference is that when running in the bank, 05_model_input shouldn’t be local as that’s part of the target factory, should go straight to HDFS. If this doesn’t answer any parts of these three questions, feel free to restate.
**Outcome:** One HDFS root beside `roots.data`, with the same shape, replaces the three keys of Q800. The model input is already placed by the environment file's source entry, an HDFS path inside the bank. The open parts are restated: the root's name and content (Q853), the version's name (Q854), two workspaces on one use case (Q855).

**Q800. The environment file's roots.** Three places outside the local tier.
- (a) three keys: `roots.registered` (exists), `roots.scores` (new) and `roots.tables` (new: the
  tables Spark writes for the local tier, today only Evaluation's scores table, Q803). The
  example file shows all three under one sandpit folder. `roots.production` stays, null and
  unread, until M3.
- (b) one key, `roots.shared`, with fixed subfolders.
Default: (a). If the platform sets different permissions for registered models and scores
(OD-06: whether permissions differ per tier is the platform's to say), (b) cannot follow.

**Answer:** See Q799.
**Outcome:** One root, not three keys: Q853.

**Q801. The registered root's layout, version names, and two people registering at once.**
- `<roots.registered>/<use_case>/v003/`: use case first, as under `roots.data` (D-136: a root is
  one entity's area and the framework adds no entity segment). Entity, domain and split are in
  the version's record, not in the path.
- Versions are `v001`, `v002`, … per model key, written like runs (`r007`); the MLflow number is
  the same without the `v`.
- A version is written into a hidden sibling (`.tmp-<token>`) and published by one
  fail-if-exists rename. Whoever loses a race takes the next number, up to five tries, as the
  `run` entries do. A leftover `.tmp-` folder is named in a printed note and never deleted by
  the framework.
- Alternative: reserve a split segment now (`<use_case>/all/v003/`), for per-segment models.
Default: as listed, without the split segment; it is decided with the production tier in M3.

**Answer:** See Q799.
**Outcome:** Versions take proper names in place of `r007` (Q854). The hidden folder, the one rename that refuses an existing name and the next number on a clash were not objected to and are built as proposed.

**Q802. Making a registered version read-only.** HDFS lets an owner remove write permission and
put it back; a snapshot needs the superuser.
- (a) no permission change: immutable by construction (no code path overwrites, the rename
  refuses an existing target, every load verifies the hashes);
- (b) the framework also removes write permission after publishing.
Default: (a). Permission policy is the platform's (D-079: downstream operation questions go to
the platform / MLOps team).

**Answer:** "No permission change"
**Outcome:** As the default.

### C. The tables Spark writes for the local tier

**Q803. Evaluation's scores table on a cluster.** On a cluster Spark cannot write beside the run
folder on the workspace's disk.
- It moves to `<roots.tables>/<use_case>/06_models/r007/evaluation/scores`, the same relative
  place. `evaluation.json` records where it is; `compare_runs` reads it there.
- It is staged in a hidden sibling with `errorifexists` and renamed in by the transport, the
  pattern Evaluation has locally.
- `roots.tables: null` means "under `roots.data`", so a laptop keeps today's layout and
  existing runs stay readable. On a cluster a null value is refused.
- A run folder deleted by hand leaves its table on HDFS; nothing cleans it in 0.x.
Default: as listed.

**Answer:** "I don’t understand the question, please restate"
**Outcome:** Restated inside Q853 (its table's second row).

### D. Driver mode

**Q804. The setting's name, place and default.** One key in the environment file, entering no
hash, recorded in `evaluation.json` and in each batch's manifest:
`spark.python_on: driver | executors`.
- `driver`: the Python parts run on the driver in chunks. Works anywhere; what the crunch did.
- `executors`: Spark runs them on the executors. Faster at size; needs the libraries on every
  node.
Default: the key as named, `driver` as the default everywhere, the laptop included. The tests
and the run-through run both and assert equal scores to the last bit. Inside the bank it moves
to `executors` only after the first-day probe passes.

**Answer:** "Okay, but how will we reset this?"
**Outcome:** The key and its default stand. It is reset by changing one line of the environment file, read at the next call: it enters no hash, so nothing is rerun and no zip is needed. `check_environment` says when the executors are ready for `executors`.

**Q805. Chunk size on the driver.**
- (a) derived: a chunk is sized to stay inside `collect_budget_gb` (D-133: the budget the collect
  printout already uses) and the session's result limit; no new setting;
- (b) a new `chunk_rows` key.
Default: (a). Chunks are hash buckets of the client id over the pruned, persisted frame.

**Answer:** "Default"
**Outcome:** Chunks are derived; no new key.

**Q806. How driver-side scores get back into storage.**
- (a) each chunk's scores become a Spark frame and Spark writes them: one write path for both
  modes; the driver's JVM holds a use case's scores (about 200 MB for 5 million rows);
- (b) pyarrow writes a local parquet file per chunk and the transport copies it in: no JVM
  memory, but a second write path with its own type traps (pyarrow's nanosecond timestamps).
Default: (a).

**Answer:** "Default"
**Outcome:** Driver-side scores go back through a Spark frame and one Spark write.

**Q807. The two small executor-side pieces.**
- The baseline position of an ordered categorical (a pandas UDF today): the driver computes the
  position of each distinct value with the same Python function and Spark joins it. No Python
  on executors in either mode, and no second implementation of the level text.
- The encoding shares (a second pass through `mapInPandas` today): in driver mode they are
  counted from the chunks the scoring already encodes; in executor mode as today.
Default: as listed.

**Answer:** "Default"
**Outcome:** As listed.

### E. Register

**Q808. Does `register` need an evaluated run?** No doc says so; the card, the drift reference
and the report all come from Evaluation.
- (a) yes: `evaluation/` must exist and belong to this bundle (the same `model_hash`);
- (b) no: a trained, signed-off run registers without card and drift reference.
Default: (a).

**Answer:** "Default"
**Outcome:** `register` needs an evaluated run.

**Q809. Which run is registered.** People train several runs, compare, and keep one that is
often not the latest.
- (a) the run is always named: `register(cfg, entity, env, run="r006")`, no default;
- (b) default to the latest run of the current settings, as Evaluation does.
Default: (a): a gated step should not guess. Nothing compares the current config's training
settings with the run's, so an older run registers freely.

**Answer:** "Default"
**Outcome:** The run is always named.

**Q810. What `register` checks about the sign-off and the features.** [last free change]
Today, after `sign-off r007` and a later `exclude X` (X in r007's final list), r007 still lists
as signed off. Three checks:
1. a sign-off covers the run's feature signature (as today; D-125: a sign-off covers every run
   of the data definition with the same signature, because a person defends features, not
   hyperparameters);
2. against the audit log as it stands now, no final feature is excluded or held: refuse,
   naming the feature and the entry ("X was excluded in #31 after this run; train again or
   include X");
3. the signature widens from the names in order to each feature's name, kind, declared level
   order and monotone direction, so a sign-off stops covering a same-name run in which a
   feature became something else to the model.
For 3: (a) widen the signature (stored signatures change; free now); (b) leave it and compare
the two runs' encoders at `register` (needs the signed run's folder to still exist); (c) leave
it: names only.
Default: 1, 2 and 3 (a).

**Answer:** "I don’t understand this question in the sense that how could we have a “later exclude”? You mean user trains on something, then excludes a feature but does not retrain? What’s your suggestion on making sure a “known full run” is being signed off without overcomplicating? For example, could be that the training knows the length of audit log and only until then is it getting registered? If this, how could we add a warning that post-training exclusions are skipped?"
**Outcome:** Yes, that is the case meant. The EDS's direction is taken: a run is registered as it was trained, later entries are not applied to it, and `register` names them in a warning instead of refusing. Restated as Q856 (the later entries) and Q857 (what a sign-off covers).

**Q811. What a registered version holds.**
- (a) the whole run folder, frozen;
- (b) the model and its documentation, with no table at the grain of a client;
- (c) the least scoring needs: the bundle, the resolved config, the record.
Default: (b):
- `registration.json`: the record (Q814);
- `run.json` and `bundle/`, unchanged;
- `training/` and `evaluation/` without their per-row tables: the stage jsons, both resolved
  configs, the aggregate tables (the drift reference among them), the model results report,
  the model card as json and page;
- the per-run ledger and the `analysis/` copy;
- `decisions.json`: the audit log (Q812);
- `reports/`: the EDA and Feature Checks reports (Q795).
Left out: the out-of-fold table, the explanation sample's rows and Evaluation's scores table.
A registry holds models and what documents them; row-level client data stays in the workspace.
Scoring reads only the bundle and the resolved config, through a small reader of its own.

**Answer:** "Default"
**Outcome:** A version holds the model and its documentation, no table at the grain of a client.

**Q812. The audit-log part of a version.** The docs describe a slice: the entries up to
Training's marker, a later validation-period entry, Evaluation's marker and the sign-off. That
selection has gaps in its numbering, so the log's reader refuses it, and code that selects can
select wrongly.
- (a) the whole log as it stands at registration, one file, with the record naming the run's
  entries (its input 1–27, Training #28, Evaluation #29, the sign-off #30, `register` #31);
- (b) the slice as the docs describe it, with a reader of its own.
Default: (a). Q810's check 2 makes the whole log consistent with the model.

**Answer:** "Refer back to my answer on Q810"
**Outcome:** The whole log as one file, with the run's own entries named in the record: part of Q856.

**Q813. Integrity.**
- `registration.json` lists a SHA-256 for every file of the version.
- Every open verifies `model_hash` (as every loader does) and, new, recomputes the resolved
  config's hash against `run.json`'s: eligibility and features at scoring come from that file.
- `register` reads the version back from the registered root and checks every file before the
  publishing rename. A full check later is on demand.
Default: as listed.

**Answer:** "Default"
**Outcome:** As listed.

**Q814. The record, and the `registered` event.** D-111 asks for append-only events (UUID,
model key, version, hashes, framework version) from which tables are derived.
- (a) the record inside the version is the event. It is published in the same rename as the
  version, so neither exists without the other. It holds the event's UUID, the model key, the
  version, the run, every hash, the framework version, who and when, the product and activity
  (Q830), the headline metrics as long rows (D-016 (d)) and the file checksums. The listing
  reads these records. A separate events folder comes in M3 with the other event kinds.
- (b) event files in their own folder from the start: two writes, and a crash between them
  leaves a version the listing does not show.
Default: (a).

**Answer:** "I don’t understand the importance of this question"
**Outcome:** It is of low importance: only whether the fact "v003 was registered" is stored once, inside the version, or also in a separate events folder. The default (a) is taken: once; the events folder comes with the other event kinds in M3.

**Q815. The same run, or the same model, registered twice.**
Default: refused, naming the existing version; no force flag.

**Answer:** "Default"
**Outcome:** Refused, naming the existing version.

**Q816. The use case's own audit log gets a `register` entry.** The operation already exists in
the replay code and changes nothing in the resolved config. It is written after the version is
published, at the next free number with retries, as the `run` entries are. `list_runs` gains a
`registered` column and `show_run` a line.
Default: yes.

**Answer:** "Refer back to Q810, this is a possible solution"
**Outcome:** Yes: the log gets a `register` entry, which is how the log itself shows what was registered and when. Part of Q856.

**Q817. The model card's `sign_off`, `lifecycle` and model key.** Empty today.
- (a) filled in the registered copy only, and the page rendered again there; the run folder
  stays exactly as Evaluation wrote it;
- (b) the run folder's card is rewritten too.
Default: (a): `register` changes nothing in a run folder.

**Answer:** "Default"
**Outcome:** The card is filled in the registered copy only.

**Q818. Retiring a registered version.** If the latest version of a use case is a mistake,
"latest" (Q822) scores it.
- (a) not in M2.4: pin an earlier version for the batch, or register a better one. The
  `retired` event is M3's;
- (b) a thin `retire(use_case, version, reason)`: a small marker beside the versions, which
  "latest" and the listing respect. About forty lines.
Default: (a), with (b) the first thing added if the ten use cases need it.

**Answer:** "A registered version’s “retirement” is an easy hdfs dfs -rm -r, isn’t it? If yes, you can add to Phase 3 wishlist but honestly doesn’t seem to be urgent"
**Outcome:** Yes. Nothing is built; a `retire` command is on the Phase 3 wishlist. Two consequences are handled in the build: a removed version's number is never reused (the next number is one above the highest of the folders and of the log's `register` entries), and the listing shows a logged version whose folder is gone.

**Q819. Reading a registered version's reports.** A browser cannot open a file on HDFS.
Default: `fetch_registered(env, spark, use_case, version, to)` copies a version to a local
folder; notebook 06 shows the card from there.

**Answer:** "Default"
**Outcome:** `fetch_registered` copies a version to a local folder.

### F. Inference

**Q820. Where the commands sit.** `run` keeps its five stages; `register` and inference are
gated or take arguments of their own.
Default: commands beside `run`, never stages of it: `register`, `registered` (the listing),
`infer`, `overview`, `init`, `check`.

**Answer:** "What you’re suggesting with this effectively is that we can/should never infer on an unregistered model, right? I can go with it, it’s reasonable, but spell it out then"
**Outcome:** The commands as proposed. The rule is spelled out: inference scores registered versions only, and an unregistered run is scored only by Evaluation. It goes to a decision row, `inference.md`, `lifecycle.md`, `CLAUDE.md` §3 (which loses "dev mode"), notebook 07 and the message that refuses a run id.

**Q821. What names the models to score.**
- (a) use-case names, read from the registered root: `infer --period 2026-11 --use-cases a b`,
  or every use case with a registered version. No config file is read: a version carries its
  own resolved config. An edited config then cannot seem to affect scoring, and reinference
  needs no configs.
- (b) config paths, as every other command: `infer a.yml b.yml --period 2026-11`. The config
  gives the name, the entity and the labels; its eligibility and features are ignored in favour
  of the model's own, which has to be explained to every user.
Default: (a). The plan (use case, version, run, registered when) is printed before any scoring.

**Answer:** "Default"
**Outcome:** Models are named by use case from the registered versions; no config is read.

**Q822. Which version when none is named, and the config's `inference` section.**
[last free change]
- Version: (a) the latest registered version, since 0.x has no production tier; the manifest
  records what "latest" resolved to; (b) a version must be named for every use case.
- A dict `{use case: version}` names versions for a call (the crunch's lesson: a dict, never a
  positional list).
- The config's `inference.model: production` is read by nothing and now says the wrong thing.
  (i) remove the section, in place, and bring it back in M3 if it has content; (ii) keep it,
  unread.
Default: (a) and (i). `monitoring` stays reserved as it is.

**Answer:** "Default"
**Outcome:** The latest registered version, a dict to name versions, the `inference` section removed.

**Q823. What a batch is.** One call: one inference period, one entity, any number of use cases.
Its id is the UTC time and a short random token, `20261214T093015Z-3f9a`: it sorts by time and
partition discovery cannot read it as a number or a date.
Default: as stated; a backfill is one call per period.

**Answer:** "Default"
**Outcome:** One call: one period, one entity, any number of use cases.

**Q824. Which periods may be scored.**
Default: any period the sources hold. The manifest states where the period lies for each model
(after its validation period, on it, inside its observation window, where train clients are
scored in-sample, or before it) and prints a warning unless it is after. Nothing is refused on
this ground (the no-policing rule: a weak but valid setting gets a warning).

**Answer:** "Default"
**Outcome:** Any period; its relation to the model is stated.

**Q825. The sources at scoring, and "another table of the same schema".** Depends on Q797 (2).
- The model's logical source names are resolved through today's environment file.
- One optional argument overrides a logical name for the batch:
  `sources={"retail_mart": {format: table, table: …}}`. That is "another table", and it also
  covers a source that is one table per extract.
- The manifest records the physical sources read. A `sources_digest` other than the run's is
  recorded and printed, not refused. Evaluation refuses it, rightly, because there it means
  other data for the same run; at scoring other data is the point.
Default: as listed.

**Answer:** "I don’t understand what the question is here"
**Outcome:** Restated as Q859.

**Q826. A source that lacks the scored period** (the open question in `inference.md`).
- (a) refuse the use case when a joined source has no row at the period, naming the source;
  otherwise record each source's matched share beside the training window's and print it;
- (b) warn and score with nulls.
Default: (a). An all-null source gives scores that look valid and are not. A threshold on a
partial drop waits for Monitoring (M3).

**Answer:** "Default"
**Outcome:** A source without rows at the period refuses the use case.

**Q827. The checks at scoring.** [last free change, for the type row]
One line: refuse what makes a score wrong by construction, record what makes it questionable,
and leave the judging, with thresholds, to Monitoring (M3).

| Check | Today | Proposal |
|---|---|---|
| A final feature's column is missing | refused | refuse |
| Duplicate keys in a source | refused at the read | refuse |
| A feature's raw type differs from training's (text, number, boolean, date) | partly: a category arriving as a number scores as `__other__` | refuse; Training records each final feature's raw type in the bundle, beside its kind |
| A source has no row at the period | scored as nulls | Q826 |
| No eligible row | not checked | refuse |
| The version's hashes | not checked | refuse (Q813) |
| A score that is NaN or infinite; a probability outside 0 to 1 | not checked | refuse |
| Eligible rows beside the window's per-period range | — | record, print |
| Null and unseen-level share per feature, beside training's | computed, dropped | record, print the largest moves |
| Mean score beside the training base rate | — | record, print |
| PSI per feature and of the score | — | not in M2.4: Monitoring |

Default: the table as proposed.

**Answer:** "Default, with one question: Plain refusing “A feature's raw type differs from training's (text, number, boolean, date)” could be a bit restrictive, could there be a build-in try to convert to the required raw type and if successful, score but warn?"
**Outcome:** The table as proposed, with the type row changed: a conversion that loses nothing is made, scored and warned about, and recorded in the batch's record. That is text to number when every non-null value parses, and a whole number to text for a categorical. It is refused when a value would be lost, or when a converted categorical matches no level the model was trained on.

**Q828. One use case of a batch fails.**
- (a) all or nothing, with everything named at once: the checks that need no scoring run for
  every use case first and list every refusal together; a failure during scoring publishes
  nothing. The person reruns without the failing use case, and the manifest shows what the
  batch holds;
- (b) publish what passed; the manifest lists what failed;
- (c) a severity per check.
Default: (a). Both (a) and (b) are established practice; (b) is the crunch's T6 when the
reader does not look at the manifest.

**Answer:** "Go with b) for now, but do save this dilemma for future reconsideration, I will have to ask LDS/CDS about this"
**Outcome:** (b): what passed is published. The dilemma is kept as OD-30. Where a failure is recorded under the use-case-first layout is asked as Q864.

**Q829. The scores table's columns in 0.x.** One row per eligible unit, use case and batch.
- the score: `unit_id` (text), `period` (a date, the inference period; the docs' `infer_date`
  becomes `period`), `score`, `score_raw`, `margin` (doubles);
- the task: `task`, `score_component` (null; D-016 (d) reserves both for later tasks);
- the model key and labels: `entity`, `domain`, `use_case`, `split`, `product`, `activity`;
- the trace: `model_version`, `run_id`, `model_hash`, `scoring_batch_id`;
- D-007 (b): `framework_version`, `schema_version`.
No timestamp column: the batch id and the manifest carry the time, and a timestamp is the
type Hive and Impala read differently.
Default: as listed. `score_raw` and `margin` stay so a later recalibration needs no rescoring.
The shape is thin and promises nothing until M3.

**Answer:** "What the “retail output” should contain as columns are: customer_id, product (use case), activity (retention/activation/build), score, source ([the unit's acronym, left out of the repo]), date_refreshed. In addition, we can obviously save other columns, like period, score_raw and trace, git hash etc, but try to keep it both lean and “full” for scoring tables"
**Outcome:** Restated around the six columns as Q863; the id column's name is Q861.

**Q830. `product` and `activity` as config fields, now.** [last free change]
D-128 said they come as explicit optional fields when the master layer first needs them. The
refreshed insights feed a consumer table that carries both.
Default: add both now as optional top-level fields beside `domain`; `register` freezes them
into the record; every score row carries them, null when unset. They enter the config hash and
not the data-definition hash, so no EDA or Feature Checks folder moves.

**Answer:** "How is product different than use_case for you? Also, if activity is as I mean it in Q829, should that be coupled with data.target?"
**Outcome:** Answered and restated as Q860.

**Q831. The layout of the scores and the manifests (settles OD-18).**
- `<roots.scores>/table/scoring_batch_id=<id>/use_case=<name>/part-*.parquet`
- A batch is written into `<roots.scores>/table/.staging-<id>/`, one use case after another,
  read back and counted, then published by one rename: a batch appears whole or not at all.
- The manifest:
  - (a) inside the batch, at the batch level, as `_batch.json`. It is published in the same
    rename. Spark and pyarrow skip the underscore, and a Hive table partitioned by batch and
    use case never lists that level;
  - (b) in a sibling folder, `<roots.scores>/batches/<id>.json` (OD-18's leaning: separate
    them). Two steps: a crash between them leaves scores a Hive table shows and the framework
    does not.
- Alternative layout: use case and period first, each rerun replacing its slice. It keeps no
  history, and Spark's replace is delete-then-rename per partition.
Default: the batch-first layout with (a). The setup guide gives the statement for an external
Hive table as text; the framework creates no table.

**Answer:** "I’ve discussed this with the LDS and we’ll go with the alternative layout. The argument being that while it’s a good feature that we can score multiple UCs at once, we do not want to own the infrastructure of how it’s going to be consumed, what hive table are built on it etc, we just want to say look, we have a use case, we have a model, we have scored, do what you want with it. One note here though that UC used layout still doesn’t have to be “replacing”, we should be able to store earlier scores too. Overall, the goal is to have a layout which makes it fairly easy pattern-wise to build stuff on top of it"
**Outcome:** The use case comes first, earlier scores are kept, and the framework builds no Hive table. This settles OD-18's direction. The exact folder pattern is asked as Q862.

**Q832. A rerun, and "the current scores".**
Default: a rerun is a new batch; nothing is replaced or deleted. `read_scores(env, spark,
period=None, use_cases=None)` returns the newest batch per use case and period. Whoever reads
the folder directly picks the batch themselves.

**Answer:** "Default"
**Outcome:** A rerun is a new batch; `read_scores` gives the newest per period.

**Q833. The batch manifest's content.**
- the batch: id, its schema version, start and end, who, the framework and Spark versions,
  `python_on`, the entity, the period, any source override, the batch it was reinferred from;
- per use case: the model key; the version and how it was chosen (named or latest); the run and
  every hash; the framework version that registered it; the physical sources read; where the
  period lies for the model (Q824); the eligibility log, rows in and out per step; the rows
  scored and the rows read back; each source's matched share; null and unseen share per
  feature; the score's mean, range and deciles; the warnings.
Default: as listed. It is called the **batch manifest**, apart from the bundle's
`manifest.json`.

**Answer:** "Default"
**Outcome:** As listed, one record per use case and batch under the new layout.

**Q834. Reinference.** The docs use it for two things.
Default: one argument, `from_batch=<id>`, takes the use cases and versions from that batch's
manifest. With the same period it reproduces the batch (a test asserts equal scores); with
another period or a source override it rescores the same models on new data.

**Answer:** "Default"
**Outcome:** `from_batch=<id>`.

**Q835. Dev mode: scoring a local, unregistered run.** The docs promise it; the crunch could
score its latest local run.
- (a) not in M2.4. Evaluation already scores a local run on the validation period, and
  registering costs a sign-off;
- (b) a thin one, writing under the local `07_model_output/`, never to the shared scores.
Default: (a).

**Answer:** "I’d refer to Q820 here, and I do feel that as “registration” is not a high-effort task (unlike promote), we can say the user has to get to that point before scoring."
**Outcome:** No dev mode: a model is registered before it is scored (see Q820).

**Q836. The framework version at scoring.** D-007 (c): a registered version is scored with the
version that registered it.
Default: refuse a version registered by another minor version (0.7 against 0.8), naming both;
patch versions score freely.

**Answer:** "Default"
**Outcome:** Another minor version is refused.

### G. Many use cases

**Q837. The overview.** `overview(configs, env, spark)` and `overview a.yml b.yml …`: one row
per config and entity.
- always: the data definition; whether EDA and Feature Checks ran; the latest run and whether
  it is trained, evaluated, signed off; the registered versions (the latest and how many);
- extra: the headline metric on validation; the last scored period and batch.
Default: all of them, the extras first to go (Q796). It is not the model inventory (OD-14),
which stays in M3 and M4.

**Answer:** "What is this overview?"
**Outcome:** Explained and restated as Q865.

### H. For users

**Q838. How 0.x is installed inside the bank, and `init`.** D-137 says the notebooks ship
inside the wheel and `init` copies them out. That needs `notebooks/` and two config files moved
under `src/core_modelling/`, and new setup cells.
- (a) for 0.x everyone works from a clone of the internal repo with an editable install, as
  the EDS does. `init <folder> --config <name>` copies the notebooks from the clone into a
  folder per use case, sets the config's name in their setup cells, and copies the template to
  `conf/local/<name>.yml` if absent. On a wheel install it refuses, saying so. The packaging
  moves to M5 with the release mechanics (OD-04);
- (b) the packaging now, as D-137 says.
Default: (a). D-137's sentence changes to "M5".

**Answer:** "This 0.X will be just a branch of a repo, none of the Nexus packaging will happen now"
**Outcome:** (a): 0.x runs from a branch of the internal repo; no packaging before M5, and D-137's sentence changes. What `init` makes and where a use case's files sit is asked as Q851.

**Q839. The notebooks, and a first-day check.**
- `06_register`, per use case: what the gate would refuse and why, register, the versions, the
  card from a fetched copy.
- `07_inference`, one for all use cases: the plan, the run, the manifest in short, the score's
  distribution per use case, a reinference.
- New: `check_environment(env, spark)` with a notebook `00_environment_check`: the first-day
  checks of the roadmap as one table (the session's settings, a write-and-rename round trip on
  each root, the executor probe, the library versions), each row saying what its result
  decides. Results come back in words, so one screen of text is the cheapest way out.
Default: all three.

**Answer:** "Default"
**Outcome:** Notebooks 06, 07 and the environment check.

### I. Shapes and names

**Q840. The public names, and the version.**
- functions: `register`, `list_registered`, `fetch_registered`, `run_inference`, `read_scores`,
  `overview`, `check_environment`;
- CLI: `register`, `registered`, `infer`, `overview`, `init`, `check`;
- the stage closes at 0.7.0.
Default: as listed.

**Answer:** "Default"
**Outcome:** The names as listed; the stage closes at 0.7.0.

**Q841. Terms to define in the glossary before the code uses them.**
- **workspace**: a session's local disk inside the bank, where the local tier lives;
- **sandpit**: everywhere a data scientist may write, so the workspace and the HDFS area with
  the registered tier, the scores and the tables (today's entry reads as HDFS only in places);
- **registered root**, **driver mode**, **transport**, **batch manifest**;
- **overview**: the cross-config listing, not the model inventory;
- **reinference**: Q834's meaning.
"Dev mode" and "audit-log slice" leave the docs if Q835 and Q812 take their defaults.
Default: as listed.

**Answer:** "Default"
**Outcome:** The terms as listed; "dev mode" and "audit-log slice" leave the docs.

### J. Before the move

**Q842. The pinned draws and the level-factor hash** (decided under OD-29). [last free change]
- One golden value per Spark draw under the pinned Spark: the train sampling, the plain folds,
  Evaluation's bootstrap weights (the client split has one). One golden vector per numpy
  stream in use.
- Training's level-factor bootstrap moves from pandas' hash to SHA-256 of the salted client
  text. Its intervals change once, and with them possibly a selection near the bar.
Default: as listed.

**Answer:** "I don’t understand, please explain"
**Outcome:** Explained in chat on 2026-12-14. It confirmed the details of what the EDS decided under OD-29 on 2026-11-24, so it is built as listed. For speed the new hash is SHA-256 once per client and a fixed integer mix per replicate.

**Q843. `definition.json` beside each audit-log folder.** [last free change]
- (a) the full data-definition hash, `hash_version`, the config's `schema_version`, the
  framework version, the use case and entity, and the hashed fields themselves as plain data,
  so a later version can recompute the hash and re-key the folder;
- (b) the same without the fields.
Default: (a). Written once by whoever starts the log, never rewritten.

**Answer:** "Default, but at the end of this you’ll have to do a review that there’s no duplicate stuff in all this sons, seems a bit too much for me at this point"
**Outcome:** (a). The build plan's last major step holds a review of every JSON file the framework writes: its fields, its owner, and each duplicate removed.

**Q844. Notebooks 04 and 05 carry outputs and home paths.**
Default: I clear both at the start of the build; the test then passes and the names scan runs.

**Answer:** "Yes, clear them"
**Outcome:** Done on 2026-12-14: 65 and 183 outputs cleared, and the notebook test passes.

### K. Tests and the run-through

**Q845. What cannot be tested outside the bank.**
- Tested here: the transport on local paths through the real Hadoop classes; the split of
  places, with `roots.tables`, `roots.registered` and `roots.scores` on a second local folder;
  both `python_on` modes.
- First run inside: the identity and permissions, a real NameNode's rename, how a bare path
  resolves, the executors' Python. `check_environment` runs them on day one.
Default: accepted, and written into the review guide and the setup guide.

**Answer:** "Before the move, provide me a list of things to test"
**Outcome:** The build plan's last major step delivers the list of what to test inside the bank, with the setup guide.

**Q846. The run-through.** On the canonical preset: the two use cases that share a model input
and the regression use case, from their configs to registered versions, one batch, a
reinference and the overview, in both modes, timed.
Default: as listed.

**Answer:** "Default"
**Outcome:** As listed.

## Round 2: the design, second round (asked and answered 2026-12-14)
Each question as asked, the EDS's answer as given, and the outcome. Three answers were
questions back (Q853, Q862, Q863); they and what the two cells showed are round 3, Q866
to Q873, in [questions](questions.md).

### A. The use cases and the bank

**Q847. Can the ten use cases' targets be written in the config?** **new**
The config can build exactly two kinds of target today:
- `flag_goes_up` (binary): a 0/1 column is 0 at the observation period and 1 in some period of
  the target window;
- `forward_sum` (regression): the sum of a column over the target window.

Not built: a flag going down, a count going up, a threshold on a forward sum or amount. The last
two are planned for M4 (D-091: the count rule, the amount rules and the thresholds on sums are
separate rules by release 1.0).

Against the activities you named: acquisition and activation fit `flag_goes_up` when the source
has a 0/1 flag per period. Retention is a flag going down, unless the source has a "closed" flag
that goes up. Build is a forward sum, or a threshold on one. The crunch built its targets by
hand in the Data Creation notebook, and the one crunch config that left the bank names a forward
transaction count as "the raw signal the target was built from": that is a threshold on a
forward count, which the config cannot say.
- (a) You give me one line per use case: the activity and how its target was defined (no names
  from inside the bank are needed). Each missing rule is built in M2.4, before `register`: one
  small function in the per-task table, with a test against the synthetic data's known truth.
- (b) One general rule instead, `existing_column`: the target is a column built upstream, as in
  the crunch's enriched panel. Quick, but the framework can then no longer guarantee that the
  target lies strictly after the observation period, nor exclude the columns it was built from;
  both become the person's word (`CLAUDE.md` §4.1, §4.6).

Default: (a). My guess at what is missing: a threshold on a forward sum or count, and a flag
going down. (b) only for a target that no rule can express.

**Answer:** "All these ten use cases will be flag_goes_up, so we are covered on that front, maybe just add a flag_goes_down option to cover churn"
**Outcome:** Nothing is missing for the ten use cases. `flag_goes_down` is added in M2.4 as the mirror of `flag_goes_up`: 1 when the flag is 1 at t and 0 in some period t+1 … t+w, with the same null rules. The count, amount and threshold rules stay with M4 (D-091).

**Q848. A short trip inside before the build.** **new**
Four things the build rests on can only be seen inside the bank. Seeing them now costs two cells
typed by hand and no zip; finding them out after the move costs a zip each. The cells are at the
end of this file; both ran on local Spark on 2026-12-14. Tell me, in words:
1. cell A's eight lines: whether Python can create, rename and be refused on HDFS through the
   Spark session; what a path without `hdfs://` means there; the session's result limit;
2. cell B's lines: which Python and which libraries the executors have;
3. whether the devcontainer has a terminal in which `python -m core_modelling …` could start its
   own Spark session, or only notebooks; and how the crunch got its session;
4. how the crunch's code was made importable: `pip install -e`, or a path added in the notebook;
5. roughly the workspace's free disk and the driver's memory.

What each decides: 1, whether the file transport of Q849 works as it is; 2, whether the Python
steps may run on the executors from the first day; 3 and 4, what the setup guide and the
notebooks' first cell say; 5, the chunk size in driver mode and how many runs fit on the disk.
Default: yes, as soon as you can. The build does not wait for it: it builds the defaults below,
and a surprise changes them while that is still cheap.

**Answer:** "Attaching the outputs; If the question for 3 is whether code can create its spark session, then yes. 4 - it’s not “importable” for now as said before and 5. We can set this, can be a few GB easily, no issues"
**Outcome:** Both cells ran inside the bank on 2026-12-14; their output is recorded below this question, without names from inside. 3: code can start its own Spark session, so the command line is usable. 4: the crunch's code was not installed, its path was added; how `core_modelling` becomes importable is Q869. 5: memory and disk can be set to a few GB, so neither limits the design.

**The cells' output inside the bank** (2026-12-14; read from two photos, names from inside left out)
- Cell A, first pass, all as hoped:
  - `defaultFS: hdfs://<nameservice> | file system of the path: hdfs://<nameservice>`;
  - `a bare path means: hdfs://<nameservice>/user/<user>/cm_probe`, so a path without a scheme
    is the user's HDFS home there;
  - `second create refused, as it should: FileAlreadyExistsException`;
  - `rename onto an existing folder refused, as it should: FileAlreadyExistsException`;
  - `left in the folder: ['a', 'b']`; `result limit: 10g`.
- Cell A, a second pass in the same notebook cell (the traceback's line 37 is the cell's line 8
  plus the cell's 29 lines): the two first lines printed again, then `fs.mkdirs(Path(base, "a"))`
  raised a `Py4JJavaError` whose message is not in the photo. A `kinit` was typed in the
  terminal. Asked as Q867.
- Cell B: `64 tasks`, one distinct line: the workspace's own host, `python 3.11.13 | pandas 2.2.3 |
  pyarrow 19.0.1 | numpy 2.4.6 | scipy 1.17.1 | lightgbm 4.7.0 | xgboost 3.2.0 | catboost 1.2.10`.
  Every task ran on the workspace machine, and four versions are newer than the repo's pins
  (numpy 2.3.5, scipy 1.16.2, lightgbm 4.6.0, catboost 1.2.8). Asked as Q866 and Q868.

**Q849. The transport: how Python moves files to and from HDFS** (Q798, explained).
Both options do one job: copy a registered version to HDFS, list versions, rename a folder.
- (b) **The command line.** For every operation the code starts the `hdfs dfs` program, as you
  would in a terminal, and reads what it prints. The crunch did this.
- (a) **The library.** The Spark session is a Java program that already holds Hadoop's file
  library and already talks to HDFS as you. PySpark lets Python call that library directly, with
  no second program.

Three differences matter:
1. **Two people registering at the same moment.** HDFS can do "create this folder only if it is
   not there" as one indivisible step, but only through the library. The command line looks
   first and writes second, so both people can pass the look. And when a folder is moved onto
   one that exists, the command puts it inside (`v003/v003/`) and reports success.
2. **Testing.** The library runs the same code on a laptop folder and on HDFS, so what the tests
   check here is what runs inside. The command line can be tested here only against an
   imitation; its first real run is inside the bank, and a fix is a zip.
3. **Speed.** Each command starts a Java program, about a second; one `register` is dozens of
   operations.

The cost of (a): it reaches the library through two internal attributes of the session
(`spark._jvm`, `spark._jsc`). That is common practice and fixed with the pinned Spark version,
but it is not an official interface. `register` and the listings need a Spark session.
- (c) Both, chosen in the environment file: an insurance in case (a) fails inside. About twice
  the code, and the insurance is the part that cannot be tested here.

Default: (a) alone. It is the same library Spark reads your tables with, and cell A of Q848
shows in a minute whether it works inside.

**Answer:** "Default"
**Outcome:** (a), the Hadoop library alone. Cell A confirmed inside the bank that a second create and a rename onto an existing folder are both refused.

**Q850. What had to be fixed again after each zip during the crunch?** **new**
You said the cost of a zip is the small things redone inside every time. Each of them should get
a home that a new zip never touches.
My guess at the list: paths and table names, Spark session settings, thread counts, the numpy
shim, a line in a notebook's first cell. The first three are settings of the environment file
today, the shim is in the package, and the last is covered by Q851.
Default: the guess is complete. If something else was redone (a library call that behaves
differently inside, a permission step, an edit in a `.py` file), name it, and it gets a setting
or a fix before the move.

**Answer:** "Yeah, pretty much this and some PYSPARK_SUBMIT_ARGS and SparkSession.builder extra settings; I might copy out a “default” version but the issue is that it’s not the same here as in the bank"
**Outcome:** The list is complete with two additions: `PYSPARK_SUBMIT_ARGS` and the session builder's extra settings. The environment file's `spark.extra` takes any `spark.*` setting before the session starts, and PySpark reads a `PYSPARK_SUBMIT_ARGS` set in the workspace by itself. Which options they hold is asked in Q866.

**Q851. Where your own files live inside the bank, and what `init` makes.** **new**
Inside, a zip's contents are copied over the branch of the internal repo. What you add inside
(the environment file, the ten configs with real table names, your notebook copies) must sit
where no zip writes, and should be committable inside.
- (a) One top-level folder that the outside repo does not have, `use_cases/`:
  - `use_cases/environment.yml`, one for the team;
  - `use_cases/<name>/<name>.yml` and that use case's notebook copies.

  `init use_cases/<name>` makes a use case's folder from the config template and the notebooks,
  with the config's name set in the notebooks' first cell. A new zip replaces everything else
  and touches none of it. Outside, the folder is ignored by git, so the zip never holds it.
- (b) As today: the configs and the environment file in `conf/local/`, the notebooks edited in
  `notebooks/`. Git ignores `conf/local/` inside too (the ignore file arrives with the zip), so
  the configs are not versioned, and a new zip overwrites the edited notebooks.
- (c) A second internal repo for the use cases. The cleanest; it needs a repo.

Default: (a). The audit log is not affected: it stays under the data root, beside EDA and
Feature Checks.

**Answer:** "Don’t sweat over it, until it gets released these will live on their separate branch probably never merged to develop"
**Outcome:** No folder convention is built. The use cases' files live on their own branch of the internal repo; `init <folder> --config <name>` (Q838) writes into the folder it is given.

**Q852. How a fix made inside the bank comes back out.** **new**
Code flows one way; a change made inside is reported in words and applied here again
(`docs/context/environment.md`). If several people patch the branch, the next zip overwrites
their patches or the two copies drift apart, as with the crunch.
Default: inside, the data scientists edit only `use_cases/` (Q851). A fix to the framework is
made inside by you alone, and you tell me the change in words the same day, so the repo here
gets the same fix and the next zip holds it. The setup guide tells the others to report, not to
patch.

**Answer:** "Yeah, as you mentioned, structural fixes I’ll either show as example or verbatim"
**Outcome:** As proposed. A structural fix comes back as an example or verbatim.

### B. The HDFS side

**Q853. The one HDFS root** (Q799, Q800, Q801 and Q803, as you answered them, with what is left).
Your rule: one set HDFS path beside `roots.data`, of the same shape; local work stays local;
`register` pushes to HDFS under a proper name; the model input goes straight to HDFS in the bank.
It becomes:
- **One new key** in the environment file, `roots.shared`. In the bank it is an `hdfs://…` path.
  On the Mac it stays empty, which means "the same folder as `roots.data`", so nothing moves
  there. The unused key `roots.registered` goes; `roots.production` stays reserved for M3.
- **Under it,** the data root's own shape, `<use_case>/<layer>/`:

| Path under `roots.shared` | Holds | Written by |
|---|---|---|
| `<use_case>/06_models/v003/` | a registered version: the run's bundle and its documentation, without the name `r007` | `register` |
| `<use_case>/06_models/r007/evaluation/scores` | Evaluation's table for a local run, one row per client and period | Evaluation |
| `<use_case>/07_model_output/…` | the scores | inference |

- **The second row is Q803, restated.** Evaluation saves the score of every test and validation
  row as a table and computes every metric from it. Spark writes that table, and on a cluster
  the files are written by Spark's workers, so it cannot land on the workspace's disk: the same
  reason as for the model input. It is the only other table Spark writes. It takes the run
  folder's own relative path, on HDFS.
- **The model input** is already placed by the environment file: its `sources` entry for the
  model input's name gives the path or table. In the bank that entry is an HDFS path, by
  convention `<roots.shared>/05_model_input/<name>`. M2.4 adds only that its small sidecar file
  is read and written through the transport.
- **A path under `roots.shared` must start with `hdfs://`** (or another scheme) whenever Spark
  is not local. Without one, Python reads it as the workspace's disk and Spark as HDFS.
- **Two people registering one use case at once:** each version is written to a hidden folder
  and published by one rename that refuses an existing name; whoever loses takes the next
  number. Proposed in Q801 and not objected to.

Default: as listed, the key named `roots.shared`.

**Answer:** "Why would the registered model have vXXX but evaluation keep the rXXX naming, why isn’t it in one folder? What do you mean by hidden folder here?"
**Outcome:** Not settled; answered in chat and asked again as Q866. The `r007` row was never part of a registered version: it was a local run's working table, put on HDFS on the assumption that Spark's workers cannot write to the workspace's disk, which cell B contradicts. "Hidden folder" meant a temporary folder whose name starts with `_`, renamed to `v003` when the copy is complete. Not objected to and kept: the key `roots.shared`, the data root's shape under it, `roots.registered` removed, the model input placed by its source entry.

**Q854. A registered version's name.** You said a registered model loses `r007` and gets a
proper name. Which one?
- (a) A running number per use case: `v001`, `v002`, … The record inside says which run it was,
  who registered it and when, with an optional one-line note (`--note "Q4 refresh"`).
- (b) The date and a counter: `2026-12-14_1`.
- (c) A name typed by the person.

Default: (a). It is short, sorts, and cannot clash or be misspelt. Every score row then says
`v003`.

**Answer:** "If the bundle will contain all identifier hashes, then yes, (a)"
**Outcome:** (a): `v001`, `v002`, … per use case, with an optional note. The version's record holds every identity: the config hash, the data-definition hash, the sources digest, the feature signature, the model hash and the framework version.

**Q855. One use case worked from two workspaces.** **new**
Run numbers (`r007`) are counted per workspace. If two people work the same use case under one
`roots.shared`, both have an `r007`, and their Evaluation tables (Q853, second row) want the
same HDFS path. Registered versions and scores cannot clash: each is published by a rename that
refuses an existing name.
- (a) A use case is worked from one workspace at a time. Evaluation refuses, by name, to write
  over a table that belongs to another run, instead of replacing it.
- (b) The user name joins the path of the run tables: `<use_case>/06_models/<user>/r007/…`. Two
  people can work one use case; the path no longer mirrors the local one.

Default: (a), as in the crunch. The model input is not affected: two people with the same data
definition read the same table.

**Answer:** "Default, also when registering the number of local versions should not matter"
**Outcome:** (a). A version's number is the next free one under the use case's registered folder and never depends on run numbers. If Q866 keeps Evaluation's table in the workspace, nothing on HDFS is named by a run number and the refusal has nothing left to guard.

### C. Register

**Q856. Decisions made after a run was trained** (Q810, Q812 and Q816 together).
The case: r007 is trained (entry #28 of the audit log), evaluated (#29) and signed off (#30).
Then someone adds `exclude income_band` (#31), a feature r007 uses, and registers r007 without
training again. Today nothing notices.
Your proposal, which I take: a run is registered as it was trained. Its place in the log is
known (entries 1 to 27 made it, and #28 is its training entry). Later entries are not applied to
it, and `register` says so.
- **The warning.** `register` compares r007's final features with what the candidates would be
  today, from the log and the Feature Checks flags as they stand. For each final feature that
  would now be excluded or held it prints one line: "income_band: excluded in #31, after r007
  was trained. r007 still uses it. Train again to apply it." It registers anyway, and the
  version's record keeps the list.
- **The log in the version.** The whole audit log as it stands, as one file. The record names
  r007's own entries: its input 1–27, training #28, evaluation #29, sign-off #30. No selection
  of entries is built.
- **The `register` entry.** After the version is published the log gets an entry (#32: r007 is
  v003), so the log itself shows what was registered and when; `list_runs` shows it too.

Default: as listed.

**Answer:** "Default, but with the note I made earlier, registration should not contain references to local versions"
**Outcome:** As listed, and a version's folder, record, card and score rows never name the run. What that means for the content of the files copied from the run (report titles, a field in the run's records, the audit log's entries) is Q870.

**Q857. What a sign-off covers** (the other half of Q810).
A sign-off is matched to a run by its final features' names, in order (D-125: a sign-off covers
every run of the data definition with the same feature list, because a person defends features,
not hyperparameters). So after `sign-off r007`, a later run r008 with the same names is covered
too, also when `income_band` was an ordered category (low < mid < high) in r007 and is
unordered, or forced to move the score the other way, in r008. The name is the same; to the
model it is another feature.
- (a) The match also takes each feature's kind, declared level order and monotone direction.
  r008 above then needs its own sign-off, and a retrain that changes only hyperparameters stays
  covered. About ten lines. Sign-offs stored so far stop matching, which costs nothing now: none
  exist inside the bank.
- (b) A sign-off covers only the run it names. The simplest to explain; every retrain needs a
  new sign-off.
- (c) Leave it: names only.

Default: (a).

**Answer:** "Default"
**Outcome:** (a): the sign-off match also takes each feature's kind, declared level order and monotone direction.

**Q858. The EDA and Feature Checks reports in a registered version** (your answer to Q795).
You are right: Training needs both for the same data definition, and a registered version should
hold them. The only catch was that a rerun of EDA replaces its report, so at `register` the one
on disk may be newer than the run. The fix is to keep them when the run trains: Training copies
both reports into the run folder, beside the copy of their tables it already keeps. `register`
then always ships all four reports, each the one the run was trained against.
Cost: about 12 MB more per run on synthetic data (26 to 38 MB), on the workspace's disk.
Default: yes.

**Answer:** "Default"
**Outcome:** Yes: Training copies the EDA and Feature Checks reports into the run folder.

### D. Scoring

**Q859. Scoring from another table than the one the environment file names** (Q825, restated).
A model's config names its sources by a logical name (`retail_mart`), and the environment file
says which table that is. When November is scored with a model trained in August, scoring looks
the name up in the environment file as it is that day and reads November from that table. That
part needs no answer.
The question is the exception: must one scoring call be able to read a different table for a
source (a corrected copy, a one-off extract) without the environment file being edited? Editing
the file is not free: changing a source's entry changes the identity of the data, and EDA,
Feature Checks and every run made so far are then refused (D-137: another path or table is other
data).
- (a) Yes: an optional argument for one call, `sources={"retail_mart": {format: table,
  table: …}}`. About fifteen lines.
- (b) No: scoring always reads the environment file's tables.

Default: (a). Either way the batch's record names the physical tables read, and a difference
from the tables the model was trained on is printed, not refused: at scoring, newer data is the
point.

**Answer:** "Default if you say it’s a lean optionality"
**Outcome:** (a). It is lean: one optional argument of the scoring call, about fifteen lines, no config or environment field. The batch's record names the tables read.

**Q860. `product`, `activity` and `source`** (Q830, restated, with your two questions).
- **How `product` differs from `use_case`.** The use case's name identifies one model and its
  folders and is free text (`cc_acquisition`, later perhaps `cc_acquisition_students`).
  `product` is the consumer's word for what is sold (`credit_card`). Two use cases can share a
  product (acquisition and retention of one card), and a name can say more than the product.
  D-128 settled this earlier (product and activity are never parsed from the name; they become
  explicit optional config fields when the consumer's table first needs them). Your column list
  is that moment.
- **Whether `activity` should follow from `data.target`.** No. The target says how the label is
  computed (`rule: flag_goes_up` on a column); the activity says what the business does with
  the score. One rule serves two activities: a flag going up is an acquisition for one column
  and an activation for another. Deriving it would be a guess, so the person writes both and
  nothing checks one against the other.
- **`source`** is the same for every use case and is a name from inside the bank, so it belongs
  in the environment file, never in a config or in code.

Proposal:
- config, top level, both optional: `product: credit_card`, `activity: acquisition`. The
  template names the usual activities (acquisition, activation, retention, build) in a comment,
  not as a closed list. Neither enters the data-definition hash, so no EDA or Feature Checks
  folder moves;
- environment file: `scores.source: <the unit's name>`;
- `register` freezes product and activity into the version's record, and scoring takes them
  from there. Unset ones are null in the score rows, and `register` prints that the consumer's
  table expects them.

Default: as proposed.

**Answer:** "Default, but no need for the activity to be in a comment, we don’t know yet what default namings will be"
**Outcome:** As proposed, without the template's comment that named the usual activities: `product` and `activity` optional at the config's top level, `scores.source` in the environment file, frozen into the version's record at `register`.

**Q861. The name of the id column in the scores table.** **new**
Inside the framework the id is `unit_id` in every domain: the config maps the source's own key
name to it. The retail output calls it `customer_id`.
- (a) `unit_id` always. One name in every domain; whoever builds the retail output writes
  `unit_id AS customer_id` (D-016: the framework writes its own traceable scores table, and
  consumable tables are built outside it).
- (b) The name is a setting of the environment file (`scores.id_column: customer_id`, else
  `unit_id`). The bank's table says `customer_id` with no retail word in the code. It costs a
  setting, and tables written under two settings do not line up.
- (c) The source's own key name: whatever the mart calls it, not necessarily what the consumer
  expects.

Default: (a).

**Answer:** "unit_id name is confusing, let’s go with b) with default name being cif_id"
**Outcome:** (b): the scores table's id column is named by the environment file's `scores.id_column`, default `cif_id`. Read as an answer about the published table: inside the framework the key stays `unit_id`.

**Q862. The scores' folder pattern** (Q831: use case first and history kept, as you and the LDS
decided).
The plain Hive convention under each use case:
`<roots.shared>/<use_case>/07_model_output/period=2026-11-01/scoring_batch_id=20261214T093015Z-3f9a/part-*.parquet`
- **One folder per use case is one table.** The framework creates no Hive table; the setup guide
  gives the pattern.
- **`period=` and `scoring_batch_id=` folders** are read by Spark, Hive and Impala as two more
  columns, so pointing any of them at the use case's folder gives every period and batch with
  both filled. On local Spark the period came back as a date and the batch id as text.
- **History.** A rerun of a period is a new batch folder beside the old one; nothing is
  replaced. Batch ids start with the UTC time, so the latest batch of a period is the last by
  name, and `read_scores` returns that one per period.
- **Whole or absent.** A batch is written to a hidden folder beside the table and renamed in
  when complete, so nobody reads half a batch. Its record, `_batch.json`, sits inside the batch
  folder; Spark, Hive, Impala and pyarrow skip names that start with `_`.
- **Several use cases in one call** each get their own folder, with the same batch id.

Choices:
- (a) As above: the two columns live in the folder names only. Every tool's reading of such
  folders works. Someone who reads one batch folder alone does not get the two columns, but has
  typed them in the path.
- (b) The two columns are also inside the files, so one folder read alone is complete. Spark
  reads that correctly; pandas and pyarrow on the use case's folder fail on it (run on
  2026-12-14: the period is a date in the file and text in the path).
- (c) Only `scoring_batch_id=` folders, the period a plain column. One level less; "all of
  November" is then a filter, not a folder.

Default: (a).

**Answer:** "Why do we need a period=XXX subfolder if period will be a column in the scores table? I’m not saying we can’t, but need a justification (this would be option c) in your choices, I didn’t read them before drafting the answer)"
**Outcome:** Not settled; the justification is given in chat and the choice between (a) and (c) is asked again as Q871.

**Q863. The scores table's columns** (Q829, restated around your six).
One row per scored unit. The lean rule: a row carries what a consumer needs to use a score and
to trace it; everything else about a batch is in its record, found by the batch id.

| Column | Type | What |
|---|---|---|
| `unit_id` (Q861) | text | the consumer's `customer_id` |
| `product`, `activity` | text | the config's labels (Q860) |
| `score` | double | the calibrated probability; for a regression the predicted value |
| `source` | text | the environment file's `scores.source` (Q860) |
| `date_refreshed` | date | the day the batch ran, in UTC |
| `use_case` | text | the model's name |
| `model_version` | text | `v003` |
| `model_hash` | text | the exact model, also if a version's folder is ever removed |
| `margin` | double | the model's output before calibration, so a later recalibration needs no rescoring |
| `framework_version`, `schema_version` | text, integer | which version wrote the row and in which shape (D-007 (b): shared tables carry both) |
| `period` | date | the scored period, from the folder name (Q862) |
| `scoring_batch_id` | text | the batch, from the folder name (Q862) |

- **Left out of my first list,** and where each lives instead: `score_raw` (the uncalibrated
  probability, which `margin` gives back), `entity`, `domain`, `split`, `run_id`, `task` and
  `score_component`. All are in the batch's record or the version's record. The last two were
  reserved for tasks with several outputs per unit (D-016 (d)); they are added when such a task
  is built.
- **No git hash:** inside the bank the code arrives as a zip, so a commit id from outside means
  nothing there. `framework_version` and `model_hash` are the trace.
- **Columns are only ever added at the end,** because Impala by default matches a file's
  columns to a table's by position, not by name.

Default: as listed.

**Answer:** "What is split and score_component here? On the git hash, assuming in the future it will be a Nexus product, should we have the version saved instead of git hash?"
**Outcome:** Not settled; both columns are explained in chat and the list is asked again as Q872. The row carries `framework_version`, the package's version, and the framework stores no git hash anywhere.

**Q864. A use case that fails in a scoring call** (after your Q828: publish what passed). **new**
With one folder per use case, the ones that pass are published one by one and nothing on HDFS
spans use cases. A failed use case simply has no batch folder for that period. Where is the
failure itself recorded?
- (a) Not on HDFS. The call finishes the other use cases, prints one table (use case, version,
  rows, published or failed and why) and ends as an error naming the failed ones, so neither a
  script nor a notebook cell can miss it.
- (b) Also a small record per call, `<roots.shared>/_scoring_calls/<batch id>.json`, with every
  use case of the call and its outcome.

Default: (a). The dilemma you take to the LDS and the CDS (all or nothing against publishing
what passed) is kept as OD-30 in the roadmap.

**Answer:** "Default"
**Outcome:** (a): a failed use case is not recorded on HDFS; the call publishes the others, prints the table and ends as an error naming the failed ones.

### E. Many use cases

**Q865. The overview** (Q837, explained).
With ten use cases in work, it is the one table that says where each stands: one row per use
case, read from its config and its folders.
- Columns: the use case; its data definition; whether EDA and Feature Checks ran; the latest
  run and whether it is trained, evaluated and signed off; the registered versions (the latest
  and how many); the headline metric on validation; the last scored period.
- It is `overview(configs, env, spark)` and one notebook cell, about a hundred lines, and it
  reads only what the stages already wrote. It is piece 6 of M2.4's scope ("ten use cases are
  worked side by side").
- It is not the model inventory for governance, which stays in M3 and M4.

Choices: (a) build it as described; (b) leave it out, since `list_runs` and the registered
listing answer the same per use case.
Default: (a).

**Answer:** "Leave it out, we’ll design a printable one-pager model card callable instead"
**Outcome:** (b): no overview in M2.4. The function, the command, the notebook cell and the glossary term of Q840 and Q841 are not built, and the run-through of Q846 loses it. When the one-page model card is designed is Q873.

**The EDS's closing remark:** "Record answers, then get back with still outstanding points"

## Round 3: what was left (asked and answered 2026-12-14)
Each question as asked, the EDS's answer as given, and the outcome. With it the design
rounds are closed; open is only the versions list of Q868.

**The EDS's note on Q848:** "Q848. Two notes, that the 10GB was set by me and that as you see in the picture, fs.mkdirs ran into a Py4JJavaError"
**Outcome:** The 10 GB result limit is the crunch session's own setting, not the workspace's. The `mkdirs` error is the second pass of Q867; the first pass ran every step.

### A. What the two cells showed

Read from the two photos; the full lines are in [answers](answers.md) under Q848.
- **Cell A, first pass: everything as hoped.** Python creates, renames and is refused on HDFS
  through the Spark session. A second create and a rename onto an existing folder both stop
  with `FileAlreadyExistsException`, which is what `register` and the scores rest on. The
  session's result limit is 10 GB.
- **A path without a scheme means your HDFS home there** (`/user/<you>/…`), not the workspace's
  disk. On the Mac it means the disk.
- **Cell B: all 64 tasks ran on the workspace machine itself,** with Python 3.11.13 and all
  seven libraries.

**Q866. Where Spark runs inside the bank, and your question on Q853.**
You asked why a registered model is `v003` while Evaluation's table keeps `r007`, and why the
two are not in one folder. They are two different things:
- `v003` is a registered version.
- The `r007` row was never part of one. It is a working table of a local, unregistered run:
  Evaluation saves the score of every test and validation row and computes its metrics from
  that. I had put it on HDFS for one reason: I assumed Spark's workers sit on other machines,
  which cannot write to the workspace's disk.

Cell B says that assumption is wrong for the bank: every task ran on the workspace machine.
If the session always runs that way (a `local[…]` master), Spark writes that table into the
run folder on the workspace's disk, as on the Mac. Then:
- no run number ever appears on HDFS: it holds registered versions and scores, plus the model
  input at the place its source entry names;
- two people with an `r007` each (Q855) have nothing left to clash on;
- "local work stays local" holds without an exception.

"Hidden folder" meant a temporary folder whose name starts with `_` (`_incoming-<id>`), a
name Spark, Hive and Impala skip. `register` copies a version into it, checks the copy and
renames it to `v003` in one step. Nobody reads a half-copied version, two people cannot both
become `v003`, and nothing stays hidden.

What I need, in words:
1. the session's master (`spark.sparkContext.master` prints it);
2. the option names inside `PYSPARK_SUBMIT_ARGS` and the builder's extra settings, names only
   (`--driver-memory`, `spark.sql.shuffle.partitions`, …), so I can check that each has a place
   in the environment file (Q850).

Default: the master is local. Evaluation's table stays in the run folder, and every path on the
workspace's disk is handed to Spark with `file://` in front. If the master turns out to be a
cluster's, I come back with one question on where that table goes.

**Answer:** "1. prints ‘local[*]’ / 2. Attaching pictures"
**Outcome:** The master is local, so the default holds: Evaluation's table stays in the run folder on the workspace's disk, every path there is handed to Spark with `file://` in front, and no run number reaches HDFS. The crunch's settings, read from two photos: `PYSPARK_SUBMIT_ARGS` held `--driver-memory 10g` and `--conf spark.driver.extraJavaOptions=-Xss1G`; the builder set `spark.driver.maxResultSize` and five `spark.executor.*` keys (cores, memory, memoryOverheadFactor, extraJavaOptions, instances). Under a local master the executor keys start nothing: the whole session ran in the 10 GB driver. The three that act have a place in the environment file (`driver_memory`, and `spark.extra` for the result limit and the Java option), checked on local Spark on 2026-12-14: the JVM started with the stack size given through `spark.extra`.

**Q867. Cell A ran twice in one notebook cell, and the second pass failed.**
The traceback names line 37, which is the cell's line 8 plus its 29 lines, so the code was in
the cell twice. The first pass printed all eight lines. The second printed two and stopped at
`fs.mkdirs(…)` with a Java error whose message is cut off in the photo; a `kinit` was typed in
the terminal.
It may be nothing (another folder, a ticket that had to be renewed). It may also be that making
a folder right after removing it is refused, which is what the transport does when it clears a
failed copy.
What I need: the last lines of that traceback (the Java exception's name and message), and
whether the second pass pointed at the same folder.
Default: nothing changes in the design, and "run cell A twice" joins the list of things to
test inside (Q845).

**Answer:** "Attaching the traceback"
**Outcome:** No design change. The error is `AccessControlException: Permission denied: user=<user>, access=WRITE, inode="/"`: HDFS checked the root folder, so the second copy of the code pointed at a path whose first folder does not exist (most likely the cell's placeholder line, unchanged). The first pass ran all its steps on the folder it was given. Taken into the build: a transport error opens with the Java exception's class and message, and the environment check writes into each root and shows that message when it fails. The stack names Ranger as HDFS's authoriser, which fits the rule that the framework changes no permission (Q802).

**Q868. The workspace's libraries are newer than the repo's pins.**
Cell B's line, as I read the photo: numpy 2.4.6, scipy 1.17.1, lightgbm 4.7.0 and catboost
1.2.10. The repo pins numpy 2.3.5, scipy 1.16.2, lightgbm 4.6.0 and catboost 1.2.8. pandas,
pyarrow and xgboost match. Everything verified so far was verified on the pins: the models'
save-and-load round trips, identical models across thread counts, FLAML's behaviour.
- (a) The pins follow the workspace. You bring the versions of the sixteen pinned packages
  (`pip list`; a photo is enough). I move the pins, reinstall here, and run the full suite and
  the round-trip checks once, before the zip.
- (b) The pins stay, and differences are found inside.

Default: (a). It is a dependency change, so `requirements.txt` is not touched before you say so.

**Answer:** "Default a), tell me what to run"
**Outcome:** (a): the pins follow the workspace. The cell to run is given in chat and in [questions](questions.md) ("The cells": cell C); the pins, a reinstall, the full suite and the round-trip checks follow when its output arrives.

**Q869. How `core_modelling` becomes importable inside.**
You said the crunch's code was not installed: each notebook added its folder to the path. The
framework's notebooks and its command line both start with `import core_modelling`, and they
find the repo's folders from where that import came from. Spark's Python workers need the same
import only when the Python steps run on them (`python_on: executors`), which cell B makes
possible; the default, `driver`, does not need it.
- (a) One command per workspace, from the branch's folder:
  `pip install -e . --no-deps --no-build-isolation`. It needs no internet when `setuptools` is
  in the image. Whether the image allows it is not known.
- (b) No install: `<branch>/src` is put on `PYTHONPATH` where the workspace sets its
  environment, so notebooks, the terminal and Spark's workers all see it.

Default: the code needs only that the import works, so nothing is built for either. The setup
guide gives (a) first and (b) as the fallback, and the environment check prints where the
package was imported from and whether Spark's workers can import it.

**Answer:** "Default"
**Outcome:** Both ways of importing are supported and nothing is built for either; the setup guide gives the editable install first and `PYTHONPATH` as the fallback, and the environment check prints where the package was imported from.

### B. Register

**Q870. What "no reference to a local run" covers inside a version** (your note on Q856).
Settled by your answers: a version's folder, its record, its card and every score row name the
model by `v003` and its hashes, never by `r007`, and version numbers do not depend on run
numbers.
What is left is the content of the files a version copies from the run. The run's number is
inside them in three places:
1. the title and a summary line of the Training and Evaluation reports ("Evaluation:
   cc_acquisition run r007");
2. a `run_id` field in the run's JSON records;
3. the audit log, whose entries name every run of the data definition (r001 … r007): that is
   the history it keeps.

Choices:
- (a) Copy byte for byte. The number stays inside the copied files as a label nothing reads.
- (b) Documents stop printing run numbers, locally too. A report's title names the use case,
  the entity, the model's short hash and when it was trained, and `register` writes the
  version's records without the field. Only the audit log still names runs. Locally, a run's
  number is its folder's name and what `list_runs` shows. About thirty lines, and three titles
  in the tests.
- (c) `register` writes the reports again with `v003` in place of `r007`. Not advised: the
  registered reports would no longer be the files that were signed off, and rendering them
  needs Spark.

Default: (b), with the audit log as the one exception. It is copied whole and unedited, and the
version's record points into it by entry number (#28), not by run number. The link from `v003`
back to `r007` then exists only in the workspace: the log's `register` entry, written after the
copy is taken.

**Answer:** "Default"
**Outcome:** (b): documents stop printing run numbers, locally too (a title names the use case, the entity, the model's short hash and when it was trained); `register` writes the version's records without the field; the audit log is copied whole and is the one exception; the link from a version back to its run exists only in the workspace's log.

### C. The scores

**Q871. Why a `period=` folder when the period is a column** (your question on Q862).
In a table split by period, the folder is the column. Spark, Hive and Impala read
`period=2026-11-01/` as a `period` column holding that date for every row inside. The table has
the column either way; it is stored once in the folder's name instead of once per row.

What the folder buys:
1. A reader asking for one period opens that folder only. With the period inside the files,
   every batch of every period is opened to find the rows.
2. Listing a use case's folder shows which periods are scored; listing a period shows its
   batches, and the latest is the last name. No file is opened.
3. One period is archived or removed as one folder.

What it costs: someone who opens one file by its full path with pandas does not see the period;
it is in the path they typed. Keeping the period in both places is what failed in pandas when
I ran it.
How much it matters: little for ten monthly use cases, which have a few dozen batches each;
more for a daily use case or after some years.
The batch folder is needed in every choice: a batch is published by renaming one folder, the
only all-or-nothing step HDFS has.
- (a) `period=…/scoring_batch_id=…/`, both in the folder names only.
- (c) Yours: `scoring_batch_id=…/` only, the period a column inside the files.

Default: (a). "One period of one use case" is what every consumer will ask for, and a table on
top is one standard statement (`PARTITIONED BY (period, scoring_batch_id)`). (c) works at
today's size; say (c) and it is built that way.

**Answer:** "Default"
**Outcome:** (a): `period=…/scoring_batch_id=…/`, both in the folder names only. OD-18 closes.

**Q872. The scores table's columns** (your questions on Q863).
- **`split`** is a column of Evaluation's own table: whether a client was in train, test or
  validation. A scored client belongs to none of them, so the scores table has no such column.
- **`score_component`** is reserved for a later kind of model that gives several numbers per
  client (one probability per class, one value per quantile). Each number would be a row, and
  this column would say which. The two tasks built today give one number per client, so the
  column is not in the table.
- **The version, not a git hash:** yes, and that is what the row has. `framework_version` is
  the package's version (`0.7.0`), the number a Nexus package will carry. The framework stores
  no git hash anywhere.

One addition, so that the version alone says which code wrote a row while 0.x is a branch:
every zip that goes in carries its own version (`0.7.0`, then `0.7.1`).
Default: the thirteen columns of Q863, the id column named by `scores.id_column` (default
`cif_id`, Q861), and one version per zip.

**Answer:** "Defaultl"
**Outcome:** The thirteen columns of Q863, the id column named by `scores.id_column` (default `cif_id`), and one version number per zip.

### D. In place of the overview

**Q873. The printable one-page model card** (your answer to Q865).
The overview is out of M2.4. Is the one-pager that replaces it part of the bank build, or
designed after the move?
Default: after the move, as an M3 backlog item. Everything it would print is in the card's
record already, and notebook 06 shows the card of a registered version, so nothing in M2.4
waits for it.

**Answer:** "Try to have it now, this definitely can be a rudimentary version but much easier to collaborate if this is done"
**Outcome:** In M2.4, as a first, simple version. Its content is asked as Q874.

**Q874. What the one-page model card shows** (your answer to Q873: have it now, in a simple
version).
The card that exists is a long page of tables, built from one record, `model_card.json`. The
one-pager is a second, short rendering of that same record: no new numbers, no chart in this
version, no new library, sized for one A4 page and printed from the browser.
Proposed content, top to bottom:
1. **Header:** the use case, product, activity and entity; the version (`v003`, or "not
   registered"); the model family; when it was trained and when registered.
2. **What it predicts:** the target's rule, column and window; who is scored (the eligibility
   steps, a line each); what the score means.
3. **Data:** the observation window and the validation period; rows and events in train, test
   and validation.
4. **Performance:** the decision's metric and AUC on test and validation with their intervals,
   beside each declared baseline.
5. **Features:** how many are final, and the eight with the largest share with their
   direction; how many are held or excluded.
6. **To know:** the warnings, five at most; who signed off and when.
7. **Footer:** the model, config and data-definition hashes and the framework version.

Where it comes from: Evaluation writes it beside the card for every evaluated run, `register`
writes it into the version with the registered fields filled, and one function renders it
from any `model_card.json`.
Default: as listed.

**Answer:** "Default"
**Outcome:** The one-page card as listed: seven blocks from the card's record, tables and text only, written by Evaluation and by `register`, and rendered by one function from any card record.

## After round 3 (2026-12-14)

**Q867, confirmed.** The EDS: "you were right, I double-copied cell A and B and did not adjust
SANDPIT param in the second (for A)". The second pass pointed at the placeholder; nothing else
was wrong.

**Q868, cell C's output** (read from a photo; no name from inside is in it).

| What | Inside the bank | The repo's pin | Moves |
|---|---|---|---|
| Python | 3.11.13 | 3.11 | no |
| Spark and `pyspark` | 3.5.8 | 3.4.3 | **yes, a minor version** |
| Java | 11.0.25 | 11 | no |
| Hadoop (in the session) | 3.3.4 | 3.3.4, from PySpark's jars | no |
| numpy | 2.4.6 | 2.3.5 | yes |
| pandas | 2.2.3 | 2.2.3 | no |
| pyarrow | 19.0.1 | 19.0.1 | no |
| scikit-learn | 1.9.1 | 1.8.0 | yes |
| lightgbm | 4.7.0 | 4.6.0 | yes |
| catboost | 1.2.10 | 1.2.8 | yes |
| xgboost | no package of that name; the import gave 3.2.0 in cell B | 3.2.0 | no; see below |
| flaml | 2.7.0 | 2.7.0 | no |
| shap | 0.51.0 | 0.50.0 | yes |
| pydantic | 2.14.1 | 2.12.5 | yes |
| pyyaml | 6.0.3 | 6.0.3 | no |
| matplotlib | 3.11.2 | 3.10.8 | yes |
| scipy | 1.17.1 | 1.16.2 | yes |
| plotly | 7.1.0 | 6.3.1 | **yes, a major version** |
| jinja2 | 3.1.6 | 3.1.6 | no |
| optuna | not installed | not pinned | no: nothing in 0.x imports it |
| setuptools, pip | 84.0.0, 26.2.1 | not pinned | — |

**Outcome:** ten pins move, under the answer already given to Q868 (the pins follow the
workspace). Three things the output adds:
1. **Spark is 3.5.8, not 3.4.3.** Every statement in the repo that names 3.4.3 moves
   (`CLAUDE.md` §5, `docs/context/environment.md`, the traps that cite it, the round-1 sources
   read at tag `v3.4.3`), and the golden values of the seeded draws are pinned under 3.5.8.
2. **`xgboost` imports but has no package metadata under that name** (cell B imported 3.2.0;
   cell C's `importlib.metadata.version("xgboost")` found nothing), which is what a build
   installed under another package name gives (unverified which). Training reads every
   library's version through that same call (`training/run.py`, `model/bundle.py`,
   `model/scoring.py`), so inside the bank every Training run would stop there. The build reads
   a library's version from the imported module instead. For the same reason an editable
   install inside is made with `--no-deps`, and the ranges in `pyproject.toml` move with the
   pins (`plotly<7` today).
3. **The workspace's versions install together on the laptop** (a throwaway environment,
   2026-12-14), and the package imports under them. The default suite passes unchanged there
   (1,377 passed, none failed, 26 min 17 s), and the four families train end to end with the
   bundle's round trip (4 passed, 14 min 48 s). The eleven canonical-size synthetic checks
   were not run, and the laptop's `xgboost` has its metadata, so outcome 2 is not reproduced
   outside.

## Review 1 (2026-12-15): the EDS's remarks on step 1, verbatim
Answered in chat on 2026-12-15. The EDS: "Only adding extra remarks to the points I have
something to add, otherwise accepted as-is for fixes". Each outcome is below its remark.

- **A217.** "Does this mean that a full dataframe will be refused if there is one empty row, or
  just the row will get Null value?"
  **Outcome:** neither; "empty rows" meant a frame with no rows at all, and a row with nulls
  is scored. Reworded in the message (`NO_ROWS`), the docstrings and the docs.
- **A205.** "“scores.id_column that clashes with a scores column” this sounds like such a
  low-probability scenario, is this check really needed? If yes, group similar edge-case naming
  checks together as much as possible to implement in a process-light and code-light manner"
  **Outcome:** no check of its own. Step 3's `scores_table` checks once that the table's
  column names are unique, before anything is scored (in driver mode Spark's own refusal
  would come at the write, after the scoring).
- **A207.** "What does this mean"
  The answer: two people register one use case at once, both prepare the same number, the
  exclusive rename lets one through, and the other was to rewrite its files with the next
  number and try again. The EDS: "This is incredibly unlikely to happen in the short-medium
  term".
  **Outcome:** no rewrite and no retry is built. The second registration fails naming the
  number and is run again (`lifecycle.md` → Publishing, the plan's m2.8 and A207).
- **A210.** "Does flag_go_up also only do 0 -> 1? If yes, why, and if no, why does
  flag_goes_down only cover 1 -> 0?"
  **Outcome:** yes, the two mirror each other: a holder cannot acquire and a non-holder
  cannot leave. A210 reworded: `occurrences` counts each rule's own event.
- **Q875.** "Similarly to A217, what do you mean by “loud fail”? If all targets are NaN, they
  should fail, yes, and generally NaN shouldn’t be a “known” target, but I don’t want a lot
  failure just because there are a few NaNs in a multimillion row dataset"
  **Outcome:** a NaN target is no label, like a null; a few never stop a run, and no known
  target at all fails. Found while answering: Target Factory stops today on one NaN
  (`_check_flag_column`, `_check_amount_column`), and `_check_flag_target` lets a NaN in a
  ready-made target through as known. Built in step 2 (m2.1, with the ML auditor).
- **Q876.** "No rearrangement until the last M2.4 major step finishes"
  **Outcome:** settled. `environment.py` stays one module, and no module is split or moved,
  until M2.4's last major step is done.
- "“A path without a scheme always means the workspace's disk; a path on HDFS carries hdfs://”
  does this mean you do a literal check whether it starts with “hdfs”? If yes, could be an
  issue, because feature store might not get loaded like that (it is loaded similarly as this
  one will be, through Nexus)"
  The answer: the check is a pattern for any `scheme://`, not "hdfs", and a table source
  never meets it. Asked back as **Q877**: how is the feature store read inside? The EDS: it
  is imported as a client class of the feature store's own Python package (the import path
  is not repeated here), "but on a second thought, FS extraction has to be preprocessed (for
  now) anyways, which will require an additional example notebook (created in bank already).
  I don’t know yet how this will transfer to production".
  **Outcome:** nothing to build: the preprocessed extract is a source like any other (a path
  or a table), as OD-26 leans. The production route stays open in OD-26.
- "@contextmanager is deprecated according to VSCode"
  **Outcome:** the editor's stubs deprecate the annotation `-> Iterator[None]` under the
  decorator, not the decorator; `_java_errors` returns `Generator[None, None, None]` now.
- "What is _URI?"
  **Outcome:** the pattern "opens with a scheme"; renamed `_HAS_SCHEME`, with a comment.
- "Conceptually, what do we need to “count” in scoring.py and why do we need many functions for
  that?"
  **Outcome:** explained, no change: per feature and group, the scored rows with a null and
  with a level the encoder never saw; one function counts, one runs it on Spark's workers,
  one orders the result for both modes.
- "Why should “PYSPARK_SUBMIT_ARGS="--driver-memory 1g pyspark-shell"” be refused?"
  **Outcome:** explained, no change: it is refused only where it contradicts the environment
  file's driver memory; the review guide's line says so now.

The EDS also asked for the two workflow changes proposed after step 1's `/efficiency` (the
context gauge from 200k; the `code-reviewer` as the full reader of a delegated code diff), and
that step 2 is not started yet.

## Review 2 (2026-12-16): the EDS's first remarks on step 2, verbatim
Answered in chat on 2026-12-16; the outcomes below are the answers given, and the edits wait
for the EDS's go. The EDS also said: "If it's only the full-suite test left, don't do that
now" (the run was stopped: 1,417 of 1,496 passed, none failed) and "I will do the trials and
the whole workflow after the last stage is done so make sure you keep those bits" (the "To
try" lists stay in the review guides and are gathered in the plan's m4.5).

- **Q878.** "Why is your default no for this? For me what seems logical is that if we can only
  register signed off versions, with no later changes, we should refuse something where the
  "last action" is not a sign-off, no?"
  **Answer:** the default followed D-142 (a) as settled (a run is registered as trained, a
  later decision is named). The EDS's rule is the better one: the sign-off is the one gate a
  person passes, and a decision after it is one the signer has not seen. Proposed: `register`
  refuses a run when an `exclude` or an open flag on one of its final features is later than
  the sign-off in force; signing off again, or settling the decision, lifts it. Decisions
  between training and the sign-off stay named in the record and on the card. **Outcome:**
  waits for the EDS's go.
- **Q879.** "Default" **Outcome:** the signature does not cover an unordered categorical's
  coding or its kept levels.
- **Q880.** "What do you mean by mixed value types here? Why should they be refused instead of
  handled?"
  **Answer:** one column holding values of different Python types at once (text beside
  numbers, say). A column read from Spark has one type, so the refusal can only meet a frame
  built by hand in pandas; scoring compares each arriving column's type with the one stored at
  training (D-143 (c)), and such a column has none. **Outcome:** waits for the EDS's go
  (default: keep the refusal).
- "Why are we "Refuse a run another minor framework version trained" but not if another major
  framework version?"
  **Answer:** it does refuse another major version: the comparison is on the major and minor
  part together (`0.7` of `0.7.2`). The wording is to be made plain.
- "Will we able to score a model that is registered by a previous framework version?"
  **Answer:** by a patch version of the same minor version, yes; by another minor version, no
  in 0.x (D-143 (a)): the use case stays on the version it pinned (D-047), or the model is
  trained and registered again. From 1.0 the stored formats are read across versions (D-007).
- "Can you explain a bit why we are making so many (sometimes seemingly redundant) checks at
  register.py? Intuitively, it doesn't seem like such a hard step for me, you ado a few runs,
  play around, then have something you want to save, is this not overengineered?"
  **Answer:** given in chat (what each check guards, and the three a lighter `register` could
  drop). **Outcome:** waits for the EDS's word on which, if any, to drop.
- "Where will it "register" on this laptop and how will the switch be that in the bank it
  should go to hdfs?"
  **Answer:** under `roots.shared` of the environment file; unset, it is `roots.data`, so on
  the laptop `data/<use_case>/06_models/v001/` beside the run folders. Inside, the bank's
  environment file sets `roots.shared` to an `hdfs://` path; no code or config of a use case
  changes.

### The EDS's second answers (2026-12-16), verbatim
- "Q880. Okay, keep the refusal" **Outcome:** the refusal stays (A231).
- "“Scoring a model registered by a previous framework version.” Okay, it’s true that it
  doesn’t matter a lot what happens with 0.X but being able to run (infer) on an updated
  framework with a registered model is very important late, because in my experience it can
  often happen that a use case doesn’t exactly get properly promoted and ran in production, it
  “stalls” after an MVP stage with priorities always shifting but then later they have to be
  reused, and one key selling point of this framework is to make this accessible and to have
  even the MVP versions up to a decent standard"
  **Outcome:** from release 1.0 every registered version, not only the production one, is
  read and scored by every later framework version (D-047 extended, D-143 (a) points to it;
  the roadmap's 1.0 hardening and backlog name it; `lifecycle.md` → Limits). 0.x keeps the
  refusal.
- "Q881. Yes." **Outcome:** built. `register` refuses a run when an `exclude` or an open flag
  on a final feature is later than the sign-off in force (`_check_signed_after`); signing off
  again registers it as trained; decisions between training and the sign-off stay named
  (D-142 (a) reworded).
- "Q882. Drop the staged copy check only" **Outcome:** `_check_staged` and its test are
  removed; the read-back of the copy and the lost-entry recovery stay. `lifecycle.md` → Limits
  names the case it guarded.
- "Q883. Run them now" **Outcome:** in the log entry of 2026-12-16.

### The EDS's word on steps 2, 3 and 4 (2026-12-16), verbatim
- "Start Step 4 build. I will review step 3 and 4 together so build one review file for the
  two. You can take step 2 as reviewed, but don't delete the worknotes"
  **Outcome:** step 2 is taken as reviewed and its contract is final for 0.7; `review_2.md`
  and its "To try" list stay until the stage closes. Step 3's guide became the guide of steps
  3 and 4 (`review_3_4.md`); its defaults A237 to A256 and questions Q884 to Q889 stay open
  there for the joint review. Step 4 started on 2026-12-16.

## Review 3 and 4 (2026-12-17): the EDS's remarks on steps 3 and 4, verbatim
First, on the guide's form: "So you've just copied review 4 in front of review 3 when I have
asked you to combine it in a logical stepwise order, please do that" **Outcome:** `review_3_4.md`
merged along the path a use case takes (five parts, the same in every section).

Then the remarks (the numbers are the guide's defaults and questions). Each outcome below is
what was answered in chat on 2026-12-17; **the fix round waits for the EDS's go**.

- "A262. Can you please explain it better, and what the implications are?"
- "A247. But does this mean that if upstream data changes, scoring will be refused? If yes,
  that’s a problem as we don’t really want refusals on things that’s outside the scope of this
  framework (unless really necessary, like the mixed-type columns)"
  **Outcome:** no: the binding compares the record with the version's own files only.
- "A237. Why is this needed?"
- "A253. I don’t understand t, why are we covering same-second edge cases again?"
  **Outcome:** proposed to drop the refusal with the batch id's new form (Q899).
- "Q890. Change all defaults to 60 everywhere" **Outcome:** `training.max_iter` defaults to 60
  at both automation levels (it was 200 at `assisted`); no example sets it.
- "Q891. Default" · "Q892. Default" · "Q887. Default" · "Q886. Default"
  **Outcome:** the defaults stand.
- "Q893. No, the user’s job to register once things are wrapped up, if we don’t allow changes,
  we are not allowing back-and-forths either" **Outcome:** a flag or an `exclude` on a final
  feature whose entry is later than the sign-off refuses the run until it is signed off again,
  by entry number alone.
- "Q894. Why are we allowing two exclusions on the same feature at all, what’s the point?"
  **Outcome:** proposed that `decide` refuses an `exclude` of a feature already excluded (Q900).
- "Q895. Ignore these parts, one of the key LDS feedbacks will be to simplify entities, but
  that will be in another chat after this is closed" **Outcome:** nothing changes for entities
  in this stage; their simplification is a chat of its own after M2.4 closes.
- "Q896. Yes" **Outcome:** `init` takes `--entity` and sets the notebooks' `ENTITY` lines, and
  `USE_CASES` in `07_inference` from the config's name.
- "Q897. How I think of this is that right before I move the code, you will write a guide of
  things to change in the bank (like bank_setup.md), then I’ll do that and feed back for you
  the key points and additional required fixes" **Outcome:** the local version label and the
  rules for a fix made inside are dropped; the move's guide ends with what to feed back.
- "Q898. For now, yes, it will be an as-is migration, doesn’t matter what it overwrites or not,
  this is also why I’m not hung upon you touching so many files with every change request, it
  just doesn’t matter for now." **Outcome:** the guide's steps for a later zip are dropped.
- "Q889. Yes, I don’t even see why there should be calls with no use case named"
  **Outcome:** proposed that a call names its use cases (Q901).
- "Q884. It is most definitely a data issue, but 99% unseen would also be one so no real reason
  to treat them differently, warning in monitoring" **Outcome:** the refusal of a converted
  categorical with no trained level is dropped; the unseen share is recorded as for any
  feature, and its threshold is Monitoring's.
- "Q888. Default, but how will this happen in practice? Like we have a registered model, then
  source changes, then we rescore, what happens?"
- "When does the environment_check run? Important, because in my opinion it should be a
  recursive, at least with library versions, that if they don’t match, retry updating those to
  match versions, not just fail" **Outcome:** answered; no automatic install proposed (Q902).
- "Model_card_page: Performance should show train-test-validation metrics, not just
  test-validation. Also, include some more performance data concisely on evaluation slices. In
  the meantime, what is pruning_differs_per_client?" **Outcome:** proposed in Q903.
- "Section 2 in the inference notebook doesn’t print anything even though it says “check”"
  **Outcome:** the cell displays the outcome table.
- "What’s the point of Reinference in the inference notebook? It’s quite unlikely that a user
  will have to competing inputs to check differences against, much more likely that there will
  be one input but it’s changing upstream (see other comments). We can keep it as a reference,
  but only in defined appendix and if the code isn’t a lot that produces this"
  **Outcome:** the notebook's section becomes an appendix; the framework's `from_batch` is Q904.
- "What is “The plan” in inference.md and why is it called like that? Update: From the code I
  understand what step this is, but I don’t like the naming" **Outcome:** a rename, Q905.
- "Refusing “A version's file, model or config hash differs”. As I said in other places too, a
  primary goal is backwards compatibility, so shouldn’t we make a bit more effort trying to be
  able to use earlier-trained models rather than plain refusing (therefore requiring full
  retraining? Maybe you mean something else here, then please explain"
- "My issue with the 07_model_output folder is that while everything else runs at v001, it has
  a completely different batch id. Even if we you don’t think we should just use
  scoring_batch_id=v001 (tell me why though), can we at least not make it timestamp+v001
  instead of something else? Also, does the timestamp really have to be on seconds?"
  **Outcome:** Q899.
- "For the bank setup guide, first of all, I don’t understand the section 1. As I have already
  said, I will download the zip, unzip it, then just add all the contents into a new branch of
  the repo we are using, I don’t get why all these steps you provided are required. Then also
  this guide serves two purposes that has to be separated; one of them the things I have to
  test to make sure things are working and the other is an intro guide for a new user.
  Separate the two, make them concise" **Outcome:** two guides (Q906 for their names).
- "I have just started to rerun the entire workflow notebooks again (because versions moved)
  and I have deleted r001 to r006 and still training notebook is writing r007, why?"
  **Outcome:** by design: a run number is never given twice, and the audit log still names
  r001 to r006.

### The EDS's second answers on review 3 and 4 (2026-12-17), verbatim
The questions Q899 to Q906 were asked in chat on 2026-12-17: Q899 the batch id as the call's
time and the version, the random token and the same-second refusal dropped; Q900 `decide`
refusing an `exclude` of an excluded feature; Q901 a scoring call must name its use cases;
Q902 no automatic install of a pinned library by `check`; Q903 the one-page card with a train
column (Training's out-of-fold value), a slices table (configured slices plus top 5, 10 and
20%) and considerations as sentences; Q904 keep `from_batch`; Q905 "the plan" renamed to
"choosing the versions" (`choose_versions`, `inference/choice.py`, printed as "To score:");
Q906 two guides, `getting_started.md` and `bank_move.md`, in place of `bank_setup.md`.

- "A247. Is config’s definition of the data only what the data section parameters of the
  config are then?" **Outcome:** answered in chat: the entity, the task, the entity's sources,
  `data.keys`, `data.eligibility`, `data.target`, `time.period`, `time.observation_window`,
  `time.target_window` and `features.candidates`.
- "“r007 after deleting r001 to r006”: your answer to this made me realize that you keep the
  runs in the audit log; should we not tidy up the audit log to its effective items when
  registering? I’m not sure what other redundant bits I’d find, but I don’t know why we need
  to keep olds runs in an audit log" **Outcome:** open; answered in chat with Q907.
- "“What I will change on your go”: agree to all those points, make the changes"
  **Outcome:** built in the review's fix round (2026-12-17).
- "Q899. Default" · "Q901. Default" · "Q904. Default" · "Q905. Default" · "Q906. Default"
  **Outcome:** built as proposed.
- "Q900. Okay, now I understand the reason. As the reasoning is a non-decisive text with
  effectively only documentation purposes could we have a simple function update_reasoning
  which could do this inplace (so no new log entry) and then refuse the re-entry, with this
  solving both sides of concerns?" **Outcome:** built: `update_reason` rewrites a person's
  decision entry's reason in place (`decide --update-reason N --reason …`), and a second
  `exclude` of an excluded feature is refused.
- "Q902. Check should get a parameter as default set to False, which if reset to True tries to
  install it. There is no External internet, but even on the VM pip install works, just
  instead of the internet it searches the provisioned libraries" **Outcome:** built:
  `check_environment(env, spark, install=False)`, `check --install`, notebook 00's `INSTALL`.
- "Q903. Default, but only configured slices for slices table" **Outcome:** built with the
  configured slices only.
- "Proceed with all changes as proposed or directed, except for the still open few points"

### The EDS's third remarks on review 3 and 4 (2026-12-17), verbatim
- **Q907** (should the audit log be cut to its effective entries at registration; default: no
  for the working log, the registered copy could be cut). "My problem with your recommendation
  is that you don't try to balance human laziness and readability with "correctness";
  unfortunately the competing alternative here would be that a user just simply deletes the
  decisions folder and then redo once, then khalas it's done, and we would be actually losing
  loads of information. It's better for us to provide easy reset options and tidy output rather
  than being too strict and risk incorrect usage. What do you think?" **Outcome:** agreed in
  chat; proposed as Q908 to Q910 (a tidy view, a tidy registered copy, a reset that keeps the
  decisions in force and the old log as one file). Nothing built until the EDS's word.
- "Getting started: As point 2 is not mandatory (one can just stay where she is), mark the
  alternative as optional too" **Outcome:** done. Read as: `init` into a folder of its own is one
  way and staying in the branch is the other; `getting_started.md` §2 gives both, each marked
  optional.
- "Please rework the bank_move with the following assumption: Note in a section what I must
  change before getting started with anything; then in another section what I would have to
  test/pay attention to as I go onwards doing the first of the use cases; I don't want to "test
  hdfs" with no actual output until I have something" **Outcome:** done. `bank_move.md` §1 is
  what to change first, §2 what to look at stage by stage on the first use case (the check's
  storage rows are read, not tested), §3 the three things off its path (a second user, a table
  over the scores, the pinned draws), §4 what to feed back.

### The EDS's word on the tidy (2026-12-17), verbatim
"Q908 to Q910 default, build it"
- **Q908** (one command that tidies the log in place: `decide --tidy` saves the whole log as one
  file beside the folder, then cuts the folder down to the entries in force, each keeping its
  number; run numbers start again above the highest run kept; price: the log no longer demands
  numbers 1 to n). **Outcome:** default, built.
- **Q909** (a registered version carries only the entries in force for its run, with the working
  log's numbers; the working log is not touched by registering). **Outcome:** default, built.
- **Q910** (the tidy also drops the Evaluation entries of deleted runs, so a later card no longer
  says the validation period moved for them; the saved whole log still holds them). **Outcome:**
  default, built.
- One point differs from what the questions said, for `CLAUDE.md` §4.4: not only the latest
  Feature Checks run entry is kept, but also each earlier one that compared a period no kept one
  compared, so a period whose drift was looked at stays refused as a validation period.
- A second point differs, after the code review: decisions and reverts are never dropped (the
  questions said "reverts and what they undid" go). A run on disk may have been trained between
  a decision and its revert, and the version would then carry no entry saying who excluded the
  feature and why. What goes is only what stages wrote: earlier flags, Feature Checks runs that
  add no compared period, deleted runs' run and sign-off entries.

