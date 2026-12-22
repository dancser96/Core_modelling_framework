# The bank build: questions and answers

**What this is:** short answers to the questions a data scientist or a reviewer asks about the
bank build (M2.4): the environment adapter and the transport, `register` and the registered
versions, and inference with its scores. Each answer gives the rule and its reason and names the
doc that owns the detail; when the two disagree, the owner is right. **Status:** M2.4 is
built (the environment adapter, `register`, inference, notebook `07_inference`, the guide to the
move and the guide to getting started), in the EDS's review.

**Related:** [getting started](getting_started.md) · [the move into the bank](bank_move.md) · [environment adapter](../components/environment.md) ·
[lifecycle](../components/lifecycle.md) (`register`, the versions) ·
[inference](../components/inference.md) (the scores) ·
[environment and bank parity](../context/environment.md) · [model bundle](../components/model_bundle.md) ·
[config](../components/config.md#decision-audit-log-d-125) (the audit log, the sign-off) ·
[reporting](../components/reporting.md#the-one-page-card) (the one-page card) ·
[modelling FAQ](modelling_faq.md) · [EDA and Feature Checks FAQ](eda_fc_faq.md) · D-142, D-143,
D-144

## Where things live

**Where do registered versions and scores go, on a laptop and inside the bank?**
Both go under the environment file's `roots.shared`. On a laptop it is null, which means
`roots.data`: a version lands in `<roots.data>/<use_case>/06_models/v001/` beside the run
folders, and the scores in `<roots.data>/<use_case>/07_model_output/`. Inside the bank the
environment file sets `roots.shared` to an `hdfs://` path. No code and no use-case config
changes between the two ([environment](../components/environment.md#where-each-thing-is-stored)).

**Why does the local tier stay on the workspace's disk?**
The audit log, EDA, Feature Checks and the runs never leave the workspace, as the crunch's runs
never did. Inside the bank Spark runs with a local master on the workspace machine, so Spark
writes a run folder's tables (Evaluation's scores table among them) to that disk as on a laptop.
HDFS holds only what leaves a workspace, plus the model input where its source entry puts it
([environment](../components/environment.md#where-each-thing-is-stored), D-144 (e)).

**Why must a path on HDFS carry `hdfs://`?**
A path without a scheme always means the workspace's disk, and the adapter puts `file://` in
front before Spark or Hadoop sees it. Inside the bank the session's default file system is HDFS:
Hadoop resolves an absolute path without a scheme on it (a relative one against the user's HDFS
home, and the framework refuses relative paths), so without this rule Python and Spark would
read one string as two places. A `roots.shared` without a scheme is refused wherever the default file
system is not the disk ([environment](../components/environment.md#how-a-path-reaches-storage),
D-144 (b)).

**Is the check a literal match on `hdfs`, and what about the feature store?**
No: it matches any `scheme://`, and a source that is a table never meets it. The feature store's
extract is preprocessed for now and saved as a dataset, which the environment file maps like any
other source, a path or a table (OD-26).

**Why does Python move files through the Spark session and not through `hdfs dfs`?**
`register` and the scores rest on two operations that only the Hadoop library makes atomic on
HDFS: a create that refuses an existing file and a rename that refuses an existing name. The
command line checks first and acts second, so two people can both pass the check. The library
also runs the same code on a laptop
folder and on HDFS, so the tests here check what runs inside; each command would start a Java
program of its own. Both refusals were seen on HDFS inside the bank, from the two Hadoop calls
typed in a workspace cell; the framework's own code has not run on HDFS yet. The cost: `register`, the
listings and the scores need a Spark session
([environment](../components/environment.md#requirements-and-design-constraints), requirement 4;
D-144 (a)).

## The session and the code inside the bank

**What are the `driver` and `executors` modes for?**
They say where scoring's Python steps run (`spark.python_on`). `driver`, the default everywhere,
scores in chunks on the driver and needs nothing on Spark's workers, as the crunch did.
`executors` scores inside Spark's partitions, which is faster at size but needs the framework
and the model libraries importable on every worker. Both give the same scores to the last bit
(one exception no feature has today:
[requirement 6](../components/environment.md#requirements-and-design-constraints)), and the key enters no hash, so switching
is one line of the environment file, read at the next call, with nothing rerun. Inside the bank
it may move to `executors` only once the environment check's `python workers` row passes. In driver mode the driver holds every score until the one write, so
`spark.driver_memory` must cover them
([environment](../components/environment.md#where-the-python-steps-run), D-144 (d)).

**Where do the session's settings live, and why is a session refused when
`PYSPARK_SUBMIT_ARGS` sets the driver's memory?**
In the environment file, which no zip contains: the crunch redid its paths, table names,
session settings and thread counts by hand after every zip, and each now has a key there
(`driver_memory`, and `spark.extra` for any other `spark.*` setting). Under a local master the
crunch's `spark.executor.*` settings started nothing, so the bank block of the example file has
none. The session is checked against the file, a new one as well as a running one, so a
`PYSPARK_SUBMIT_ARGS` left in the workspace that contradicts it is refused, naming both values.
A changed driver memory needs a kernel restart: the JVM outlives `spark.stop()`
([environment](../components/environment.md#requirements-and-design-constraints), requirement 1;
D-144 (e)).

**How does `core_modelling` become importable inside?**
By an editable install from the branch's folder (`pip install -e . --no-deps
--no-build-isolation`) or, as the fallback, by putting `<branch>/src` on `PYTHONPATH`. The code
needs only that the import works, and the environment check prints where the package came from.
`--no-deps` because one library inside imports without package metadata under its name, which is
also why the framework reads every library's version from the imported module
([environment](../components/environment.md#code-and-versions-inside-the-bank); the steps:
[the move into the bank](bank_move.md#copy-in-and-make-it-importable)). The pins are
the versions the workspace has installed, so what was verified here (the save-and-load round
trips, FLAML's behaviour) holds on what runs inside
([environment and bank parity](../context/environment.md#seen-inside-the-bank-2026-12-14),
D-144 (f)).

**What is the environment check for?**
It is the first thing run in a new workspace, before any use case: one row per check (the session
against the file, the package, the default file system, the storage operations on each root
and two more on the root publishing goes to, the workers' Python, every pinned library), each
saying what its result decides. A check
the workspace refuses is a failed row carrying the error's message, so one screen shows what to
fix; any other error is a bug and is raised. A session that differs from the file stops before
the table, naming the fix. A library not at its pin is installed at it by `check --install`
(`INSTALL = True` in notebook `00_environment_check`): one `pip install`, which inside the bank
finds the provisioned libraries, not the internet; the kernel is then restarted and the check
run again ([environment](../components/environment.md#the-environment-check); what each row
decides: [the move into the bank](bank_move.md#2-through-the-first-use-case-what-to-look-at)).

**How does a fix for a problem found inside the bank come back?**
Code flows one way: nothing comes out of the bank except in words. A problem is fed back as the
error, verbatim or as an example where it holds a name from inside, and never patched in the
branch: the fix is made in the repo outside and comes with the next zip, so the two copies do
not drift apart as the crunch's did
([the move into the bank](bank_move.md#4-what-to-feed-back)).

**Why does every zip carry its own version number?**
0.x runs from a branch, not from a package, so the number is what says which code wrote a record
or a score row; a zip of fixes raises the patch number (0.8.1). The framework stores no git
hash: a commit id from outside means nothing inside ([inference](../components/inference.md#the-framework-version),
[the move into the bank](bank_move.md#4-what-to-feed-back), D-144 (f)).

## Register

**Why must the run be named, evaluated and signed off?**
A gated step never guesses: people train several runs and keep one that is often not the latest,
so there is no "latest run" default. Evaluation writes the card, the drift reference and the
model results report a version carries, and the feature sign-off is the one gate a person passes
before a model is kept (`CLAUDE.md` §4.13)
([lifecycle](../components/lifecycle.md#the-gate)).

**Why does a registered version name no run?**
A run number means nothing outside its workspace, and two workspaces count their own, so two
people on one use case can both have an `r007`. A version is named `v001`, `v002`, … per use
case and identified by its hashes; reports and cards print the model's short hash and its
training time, locally too. Only the version's copy of the audit log (the entries in force for
the run) names runs, and the link from a version back to its run exists in the workspace's log
alone
([lifecycle](../components/lifecycle.md#the-versions-name), D-142 (b), (c)).

**Why does `register` check so much, and what was dropped?**
Each check guards one way a version could document or score the wrong thing:
- the run is the config's entity and data definition, so the sign-off is read from its own
  audit log;
- Evaluation scored the bundle's model, in this framework's formats, so the card and the drift
  reference describe that model;
- the run was trained by this major and minor framework number;
- the resolved config still has its recorded hash, since eligibility and features at scoring
  come from that file;
- a person's sign-off covers the run, and no decision on its features is newer than it;
- the run and its model are registered once;
- the copy on the shared root is read back and checked before the publishing rename, since a
  published version never changes.

Dropped: a check that the staged copy matched what the gate read. It guarded only an Evaluation
of the same run finishing in the seconds `register` runs; [lifecycle](../components/lifecycle.md#limits)
names that case.

**What happens to decisions made after the run was trained?**
A run is registered as it was trained: audit-log entries after its training entry are not
applied to it. A final feature the log would now exclude or hold refuses the run when that
entry is later than the sign-off, because the signer has not seen it; signing off again
registers the run as trained, and training again applies the decision in a new run. A decision
the sign-off already followed is named in the printout, the record and the card. Entry numbers
are compared: a run is registered once the work on it is wrapped up, so a flag a stage rerun
writes again after the sign-off needs a new sign-off too. A decision's reason is corrected in
place (`decide --update-reason N`), which appends no entry
([lifecycle](../components/lifecycle.md#the-gate), D-142 (a)).

**What does a sign-off cover?**
Every run of the data definition whose final features match in name and order, kind, declared
level order and monotone direction. A retrain that changes only hyperparameters stays covered,
because a person defends features, not hyperparameters; a feature that became something else to
the model needs a new sign-off. How an unordered categorical is coded and which levels the
encoder kept are not covered: they follow from the data and a training setting
([lifecycle](../components/lifecycle.md#the-gate), D-125 (c)).

**What does a version hold, and why no table of clients?**
The model and its documentation: the bundle, the resolved config, the model card in both forms
(its sign-off and registration filled in this copy only, since `register` never writes the run
folder), the drift reference, the three reports (EDA, Feature Checks, model results), the
audit-log entries in force for the run as one file and `registration.json`.
A registry holds models and what documents them; tables at the grain of a client (the scores,
the out-of-fold predictions, the explanation sample) stay in the workspace
([lifecycle](../components/lifecycle.md#the-contract-of-m24-a-registered-version), D-142 (d)).

**Why does a version carry the EDA and Feature Checks reports, and which ones?**
Every part of the work travels with the version, or the hashes that tie a model to its data
knowledge point at nothing. An EDA rerun replaces its report, so Training copies both reports
into the run folder when the run trains, and `register` ships those: always the ones the run was
trained against ([lifecycle](../components/lifecycle.md#the-contract-of-m24-a-registered-version)).

**What is the one-page card for?**
Discussing a model with others from one printed page. It is a second, short rendering of the
card's record, with no new numbers; Evaluation writes it for every evaluated run, and `register`
writes it into the version with the registered parts filled. No overview across use cases is
built ([reporting](../components/reporting.md#the-one-page-card),
[roadmap](../roadmap.md#m24-the-bank-build-exact-scope), row 6).

**Two people register the same use case at once. What happens?**
Each version is staged under a temporary name and published by one rename that refuses an
existing name, so only one becomes `v003`. The other fails naming the number, publishes
nothing, and takes the next number when run again. No retry is built: two registrations of one
use case in the same seconds are rare. Only HDFS makes the refusal certain; on a disk Hadoop
checks first and acts second ([lifecycle](../components/lifecycle.md#publishing)).

**A registration was killed after publishing. Is the version lost?**
No. The version is published whole, and only its `register` entry in the local audit log is
missing. Registering the run again finds the version that holds this run's own model, writes
the entry and publishes nothing ([lifecycle](../components/lifecycle.md#registered-once)).

**When is a run number given again?**
Only once nothing points at it. A sign-off or a `register` entry must never point at another
model than the one it was written for, so the next number is one above the highest among the
run folders and the runs the log names: deleting run folders alone does not give their numbers
again. A [tidy](../components/config.md#tidying-the-log) removes the entries of deleted,
unregistered runs, and after it their numbers are free
([model bundle](../components/model_bundle.md#requirements-and-design-constraints),
requirement 6).

**How is a version retired, and is its number given again?**
By removing its folder by hand; 0.x has no command for it, and a `retire` command is on the
[Phase 3 wishlist](../roadmap.md#phase-3-wishlist). The workspace that registered it never gives
the number again, since the next number is one above the highest of the folders and of the log's
`register` entries. Another workspace, whose log does not name it, may give a removed number
again ([lifecycle](../components/lifecycle.md#the-versions-name)).

**How do I read a registered version's reports?**
`fetch_registered` copies the version to a local folder and checks every file there: a browser
cannot open a file on HDFS. Notebook `06_register` fetches to
`<roots.data>/<use_case>/08_reporting/<version>`
([lifecycle](../components/lifecycle.md#reading-fetching-and-retiring)).

## Framework versions and upgrades

**Why is a run trained by another framework number refused, and can I score a model registered
before an upgrade?**
In 0.x a run is registered, and a version scored, only by the framework's own major and minor
number (`0.7` of `0.7.2`); patch versions are one. 0.x changes its formats in place and promises
nothing across minor numbers (D-007 (c)), so a reader of 0.8 cannot be trusted on what 0.7
wrote ([lifecycle](../components/lifecycle.md#the-gate),
[inference](../components/inference.md#the-framework-version)). After a patch upgrade a
registered model scores; after a minor one the use case stays on the version it pinned (D-047),
or the model is trained and registered again under the new one. From release
1.0 every registered version, not only the production one, must be read and scored by every
later framework version: a use case often stalls after its first models and is picked up later,
and then it must score without training anew (D-047). Today's obstacle is that opening a version
recomputes its resolved config's hash with the reader's code, so one config field added with a
default would refuse every earlier version. The 1.0 hardening has two candidate remedies:
- verify an older version by its files' hashes and the scheme numbers it stores, recomputing
  its config hash only under the scheme that wrote it;
- store a small scoring fixture in each version (rows with their expected scores), which a
  later framework rescores before it publishes.

([roadmap](../roadmap.md#stage-3-the-sweep-and-release-10-m5),
[config](../components/config.md#across-releases))

## Inference

**Why can only a registered version be scored?**
Registering costs a sign-off, not a promotion, so a model is registered before it is scored.
An unregistered run is scored only by Evaluation, on its validation period; there is no dev mode
([inference](../components/inference.md#choosing-the-versions), D-143 (a)).

**What names the models to score, and why is no config read?**
The use cases' names, which every call gives (a reinference takes the stored call's; a call
naming none is refused): each scores its latest version, the highest number, unless a mapping
`{use case: version}` names another (never a positional list). 0.x has no production tier, so
the latest registered version is the candidate, and the batch's record says how each was
chosen. A version carries its own resolved config, and eligibility and features come from it
(`CLAUDE.md` §4.9), so an edited config cannot seem to change what a model scores, and a
reinference needs no configs ([inference](../components/inference.md#choosing-the-versions)).

**Why must the period be named, and why may any period be scored?**
The period is an argument of the call, never a setting or a default (D-088), as the run is at
`register`: a step that publishes does not guess. Any period the sources hold may be scored, and its place against the model's window is stated, with a warning
unless it lies after the validation period: a weak but valid choice gets a warning, not a
refusal (`CLAUDE.md` §3). A backfill is one call per period
([inference](../components/inference.md#the-period)).

**Why does a batch hold more clients than Evaluation stored for the same period?**
Inference scores every eligible client of the period, with or without a known label: a client
whose target window has not closed is the one a score is for. Evaluation measures, so its
validation rows are the eligible clients with a known label only. Every client both hold gets
the same score and margin
([inference](../components/inference.md#the-rows-scored),
[evaluation](../components/evaluation.md#scoring-and-the-scores-table)).

**Can one call read another table for a source?**
Yes: `sources=` (CLI `--source`) replaces one source for one call, such as a corrected copy or a
one-off extract. Editing the environment file is not free: another path or table is other data
(D-137), so EDA, Feature Checks and every run made so far would be refused. A source read from
elsewhere than the model was trained on is a warning, never a refusal, since at scoring newer
data is the point; Evaluation refuses it, since there it means other data for the same run
([inference](../components/inference.md#the-sources)).

**Why is a use case refused when a source has no row at the period?**
An all-null source gives scores that look valid and are not. A partial drop is not refused: it
shows in the matched share beside the window's range
([inference](../components/inference.md#the-rows-scored)).

**Which checks refuse, which convert, and which only record?**
What makes a score wrong by construction is refused: a missing feature, duplicate keys, no
eligible row, a failed hash, a score that is not a number or out of range. A type that converts
without loss is converted, scored and warned about: plain refusal would be too strict for a
number that arrives as text. What makes a score questionable (row counts, null and unseen-level
shares, the mean score) is recorded and printed, a categorical none of whose values the model
saw included, and judging it with thresholds is Monitoring's
([inference](../components/inference.md#the-checks), D-143 (c)).

**Is a frame refused when one row is empty?**
No. A row with nulls is scored, and its nulls are counted; only a frame with no rows at all is
refused, in both modes ([environment](../components/environment.md#requirements-and-design-constraints), requirement 6).

**What does scoring count, and why three functions for it?**
Per feature and group, the scored rows with a null and with a level the encoder never saw: the
shares the batch is compared on. One function counts a chunk, one runs it on Spark's workers,
and one orders the result the same way for both modes, so `driver` and `executors` return one
table ([environment](../components/environment.md#where-the-python-steps-run)).

**Why is a categorical with values of mixed types refused at training?**
Scoring compares each arriving column's type with the one stored at training, and a column
holding text beside numbers has none. A column read from Spark has one type, so the refusal only
meets a frame built by hand in pandas; the fix is upstream
([model bundle](../components/model_bundle.md#the-encoder)).

**Why are a batch's null shares compared with the test split's, not train's?**
The train frame is counted after sampling, so under negative downsampling its null share
depends on the outcome, and a categorical's unseen share in train is zero by construction. The
test split is unsampled and held out of fitting
([lifecycle](../components/lifecycle.md#the-contract-of-m24-a-registered-version), the
`scoring_reference` row).

**Why does a failed use case not stop the others?**
Each use case has its own scores folder, so nothing on the shared root spans use cases, and a
failed one has no batch for that period, except after an error late in the publish, which the
failure line says. The call publishes the others, prints the
outcome table and ends as an error naming the failed ones, which neither a script nor a notebook
cell can miss. What can be refused before anything is scored (a missing or unreadable chosen
version, another entity's, another framework number's, an unknown override) stops the whole
call, every refusal named at once. Whether a failure during scoring should publish nothing
instead stays open (OD-30) ([inference](../components/inference.md#when-a-use-case-fails),
D-143 (d), (i)).

**What happens when a source changes after a model is registered?**
Scoring goes on; what changes is what the batch records:
- **The content is corrected:** score the period again. It is a new batch beside the old one,
  and the readers take the newest. Changed values are not detected, so compare the two batches
  (the appendix of notebook `07_inference`).
- **The table moves:** change its entry in the environment file; each batch then carries a
  recorded warning that the source is read from elsewhere than it was trained on. A one-off
  correction table needs no edit: `--source name=table` for one call.
- **The schema changes:** a missing feature column fails that use case loudly; a changed type
  is converted when nothing is lost and refused otherwise.

([inference](../components/inference.md#the-sources),
[the checks](../components/inference.md#the-checks))

**What does a reinference guarantee?**
`from_batch`, a stored call's time or any of its batch ids, scores the stored call's use cases
with the same versions; it is refused when a
version now holds another model. On the batch's own period, with no reinference and no
model-library warning printed, it reproduces the batch as far as the code checks: the same
entries and the same row count. Equal values are not compared, so it assumes a source period
never changes once loaded (`CLAUDE.md` §4.10). It reuses no source override of the stored batch:
that table may be gone ([inference](../components/inference.md#reinference)).

## The scores table

**Why is the use case the first folder, with history kept?**
The framework does not own how scores are consumed: it publishes one table per use case, in a
layout any engine reads and builds on, and builds no Hive table itself. A rerun is a new batch
beside the old one, so nothing is replaced, and `read_scores` returns the newest batch per
period ([inference](../components/inference.md#the-folders-and-why), D-143 (e)).

**Why is the batch id not just the version?**
A batch id is the call's time and the version (`20261217T010203Z-v001`). The version in it says
which model gave the batch; the time lets a period scored again with the same version sit beside
the earlier batch instead of overwriting it. The time comes first, so the newest batch of a
period is the largest id ([inference](../components/inference.md#the-folders-and-why)).

**Why a `period=` folder when the period is a column?**
In a table split by period the folder is the column: Spark, Hive and Impala read `period=` as a
column holding that date. A reader of one period then opens one folder, a listing shows the
scored periods without opening a file, and a period is archived as one folder. The period is not
also inside the files, because pandas and pyarrow fail on a folder that has it in both places.
The batch folder is needed in any layout: renaming one folder is HDFS's only all-or-nothing step
([inference](../components/inference.md#the-folders-and-why)).

**Which columns does a row carry, and why not more?**
What a consumer needs to use a score and to trace it: the id, `product`, `activity`, `score`,
`source` and `date_refreshed` for the consumer, then `use_case`, `model_version`, `model_hash`,
`margin`, `framework_version` and `schema_version`, and the two partition columns. `margin` lets
a later recalibration skip rescoring. The entity, the domain, the task and the version's other
hashes are in the batch's record, found by the batch id. A scored client is in no split, and a
second score per client comes only with a task that has one. Columns are only ever added at the
end, because Impala matches a file's columns to a table's by position by default
([inference](../components/inference.md#the-contract-of-m24-the-scores-and-the-batchs-record),
D-143 (f)).

**Why is the id column's name a setting?**
Inside the framework the key is `unit_id` in every domain; the published table uses the
consumer's name for it, set by the environment file's `scores.id_column`, so the logic names no
domain's word. The default name is one domain's word, chosen as the default on purpose, and
it is a setting (D-143 (f)). The name is fixed per use case's folder: a rename means a new folder, or an engine
sees two id columns. A name that clashes with another scores column, ignoring case, is refused
by the one check that the columns are unique, before anything is scored; no check of its own is
built for so rare a case ([inference](../components/inference.md#the-contract-of-m24-the-scores-and-the-batchs-record)).

**Why are `product` and `activity` config fields, not derived from the use case or the target?**
The use case's name identifies one model and its folders; `product` is the consumer's word for
what is sold, and two use cases can share one. The target says how a label is computed, and the
activity what the business does with the score: one rule serves an acquisition and an
activation. Deriving either would be a guess, so both are optional labels a person writes. They
enter neither the data-definition nor the resolved-input hash, so one set after training needs
no retrain, and `register` freezes them into the version
([config](../components/config.md#layout-d-129), D-128).

## Targets

**Why does `flag_goes_down` only count a 1 becoming 0?**
It mirrors `flag_goes_up`: a holder cannot acquire and a non-holder cannot leave. A client whose
row disappears at closing has no label, so a source that drops closed products has to code the
closed state as 0 upstream ([target factory](../components/target_factory.md#interface)).

**Does a NaN in the target stop a run?**
No. A NaN in a float target column is no label, like a null: it is counted and printed, and a
few never stop a run. A target with no known value at all fails
([target factory](../components/target_factory.md#interface)).
