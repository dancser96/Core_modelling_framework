# The bank build: questions and answers

**What this is:** short answers to the questions a data scientist or a reviewer asks about the
environment adapter, `register` and its versions, and inference with its scores. Each gives the
rule and its reason and names the doc that owns the detail; when the two disagree, the owner is
right.

**Related:** [getting started](getting_started.md) · [the move into the bank](bank_move.md) ·
[environment adapter](../components/environment.md) · [lifecycle](../components/lifecycle.md)
(`register`, the versions) · [inference](../components/inference.md) (the scores) ·
[audit log](../components/audit_log.md) (the decisions, the sign-off) ·
[model bundle](../components/model_bundle.md) · [environment and bank
parity](../context/environment.md) · [modelling FAQ](modelling_faq.md) · [EDA and Feature Checks
FAQ](eda_fc_faq.md) · D-142, D-143, D-144

## Where things live

**Where do registered versions and scores go, on a laptop and inside the bank?**
Under the environment file's `roots.shared`: null on a laptop, which means `roots.data`, and an
`hdfs://` path inside the bank. No code and no use-case config changes between the two
([environment](../components/environment.md#where-each-thing-is-stored)).

**Why does the local tier stay on the workspace's disk?**
Nobody else reads it: the audit log, EDA, Feature Checks and the runs never leave the workspace.
Spark runs with a local master there, so it writes a run's tables to that disk as on a laptop. HDFS
holds what leaves a workspace, and the model input where its source entry puts it
([environment](../components/environment.md#where-each-thing-is-stored)).

**Why must a path on HDFS carry `hdfs://`?**
Because a path without a scheme always means the workspace's disk. Inside the bank the session's
default file system is HDFS, so without this rule Python and Spark would read one string as two
places ([environment](../components/environment.md#how-a-path-reaches-storage), D-144 (b)).

**How does the feature store come in?**
Its extract is preprocessed for now and saved as a dataset, which the environment file maps like any
other source, a path or a table (OD-26).

**Why does Python move files through the Spark session and not through `hdfs dfs`?**
`register` and the scores rest on a create that refuses an existing file and a rename that refuses
an existing name, and only the Hadoop library makes both atomic on HDFS. The command line checks
first and acts second, so two people can both pass the check, and it cannot be tested outside the
bank. The cost: `register`, the listings and the scores need a Spark session
([environment](../components/environment.md#requirements-and-design-constraints), D-144 (a)).

## The session and the code inside the bank

**What are the `driver` and `executors` modes for?**
They say where scoring's Python steps run (`spark.python_on`). `driver`, the default, needs nothing
on Spark's workers; `executors` is faster at size but needs the framework and the model libraries
importable there. The scores are the same, so switching reruns nothing
([environment](../components/environment.md#where-the-python-steps-run), D-144 (d)).

**Why is a session refused when `PYSPARK_SUBMIT_ARGS` sets the driver's memory?**
The session's settings live in the environment file, which no zip contains, so they are not redone by
hand after each one. The session is checked against the file, and a driver memory or
`spark.driver.extra*` value left in the workspace that contradicts it is refused, naming both. After
changing the driver memory restart the kernel, since the JVM outlives `spark.stop()`
([environment](../components/environment.md#requirements-and-design-constraints), D-144 (e)).

**How does `core_modelling` become importable inside?**
By an editable install of the branch's folder or, as the fallback, `<branch>/src` on `PYTHONPATH`
([the steps](bank_move.md)). The install takes `--no-deps`, because one library inside imports
without package metadata under its name and pip would install another over it. The pins are the
versions the workspace has, so what was verified outside holds on what runs inside
([environment and bank parity](../context/environment.md)).

**What is the environment check for?**
It is the first thing run in a new workspace: one row per check (the session, the package, the
storage operations on each root, each source, the workers' Python, every pinned library), each saying
what its result decides. A failure is a row with the error's message, so one screen shows what to
fix.
- **A `source` row fails:** the path or table name is wrong, or it is the model input and
  `save_model_input` has not written it yet, which is normal on a first day.
- **A library is off its pin:** `check --install` (`INSTALL = True` in notebook
  `00_environment_check`) installs the pins of those libraries only. Restart the kernel and run the
  check again.

([environment](../components/environment.md#the-environment-check))

**How does a fix for a problem found inside the bank come back?**
In words: the error, verbatim or as an example where it holds a name from inside. It is never patched
in the branch; the fix comes with the next zip, so the two copies do not drift apart
([the move into the bank](bank_move.md)).

**Why does every zip carry its own version number?**
0.x runs from a branch, so the number is what says which code wrote a record or a score row. A zip of
fixes raises the patch number. No git hash is stored: a commit id from outside means nothing inside
(D-144 (f)).

## Register

**Why must the run be named, evaluated and signed off?**
A gated step never guesses: people train several runs and keep one that is often not the latest.
Evaluation writes the card, the drift reference and the report a version carries, and the feature
sign-off is the one gate a person passes before a model is kept (`CLAUDE.md` §4.13)
([lifecycle](../components/lifecycle.md)).

**Why does a registered version name no run?**
A run number means nothing outside its workspace: two people on one use case can both have an `r007`.
A version is named `v001`, `v002`, … and identified by its hashes. Only its copy of the audit log names
runs, and the link from a version back to its run is in the workspace's log alone (D-142 (b), (c)).

**Why does `register` check so much?**
Each check guards one way a version could document or score the wrong thing: a sign-off from another
log, a card about another model, files of another framework version, a config changed after training,
a feature decision the signer has not seen, a copy damaged on its way. A published version never
changes, so it is checked before ([lifecycle](../components/lifecycle.md)).

**What happens to decisions made after the run was trained?**
They are not applied: a run is registered as it was trained.
- **The signer has not seen it:** a final feature was excluded after the sign-off, or is held by a
  Feature Checks result, or an `include`, later than it. The run is refused. Sign it off again to
  register it as trained, settle the decision (`include`, `keep`), or train again to apply it.
- **The sign-off came after it:** the decision is named in the printout, the record and the card.

Correcting a reason (`decide --update-reason N`) adds no entry, so it needs no new sign-off
([lifecycle](../components/lifecycle.md), D-142 (a)).

**`register` says the data definition has no Feature Checks result. Why does that stop it?**
Without the result nobody can say whether a final feature is held. An EDA rerun removes it: run
Feature Checks again, then register. If the new result holds a final feature, the sign-off is older
than the result and the case above applies.

**What does a sign-off cover?**
Every run of the data definition whose final features match in name and order, kind, declared level
order and monotone direction. A retrain that changes only hyperparameters stays covered, because a
person defends features, not hyperparameters. How an unordered categorical is coded is not covered:
that follows from the data ([audit log](../components/audit_log.md), D-125 (c)).

**What does a version hold, and why no table of clients?**
The model and what documents it: the bundle, the config, the card, the reports, the drift reference,
the whole audit log and Feature Checks' findings. Tables at the grain of a client (the scores, the
out-of-fold predictions) stay in the workspace ([lifecycle](../components/lifecycle.md), D-142 (d)).

**Which EDA and Feature Checks reports does a version carry?**
The ones the run was trained against. An EDA rerun replaces its report, so Training copies both into
the run folder and `register` ships those copies.

**What is the one-page card for?**
Discussing a model from one printed page. It renders `model_card.json` with no numbers of its own;
`register` writes the version's copy with the registered parts filled
([reporting](../components/reporting.md#the-one-page-card)).

**Two people register the same use case at once. What happens?**
One gets the number. The other fails naming it, publishes nothing, and takes the next number when run
again. No retry is built, since the case is rare. Only HDFS makes the refusal certain; on a disk
Hadoop checks first and acts second.

**A registration was killed after publishing. Is the version lost?**
No: only its `register` entry in the local audit log is missing. Register the run again: it finds the
version, writes the entry and publishes nothing.

**When is a run number given again?**
Only once nothing points at it: the next number is one above the highest among the run folders and
the runs the audit logs name. So the number of a signed-off or registered run is never given again,
also after its folder is deleted, while a deleted run that no entry names leaves its number free once
no higher one exists ([model bundle](../components/model_bundle.md)).

**How is a version retired, and is its number given again?**
By removing its folder by hand; a `retire` command is on the
[Phase 3 wishlist](../roadmap.md#phase-3-wishlist). The workspace that registered it never gives the
number again, since its log names the version; another workspace may.

**How do I read a registered version's reports?**
Fetch it: a browser cannot open a file on HDFS. `fetch_registered` copies the version to a local
folder and checks every file; notebook `06_register` does it for you.

## Framework versions and upgrades

**Why is a run trained by another framework number refused?**
0.x changes its formats in place (D-007 (c)), so a reader of one minor number cannot be trusted on
what another wrote. A run is evaluated, compared and registered, and a version scored, only by the
framework's own major and minor number (`0.7` of `0.7.2`); patch versions are one. The message names
the way out: use that framework version, or train the run again with this one.

**Can I score a model registered before an upgrade?**
After a patch upgrade, yes. After a minor one the use case stays on the version it pinned, or the model
is trained and registered again. From release 1.0 every later framework version must read and score
every registered version, since a use case often stalls after its first models and is picked up later
(D-047). A config field added later with a default does not stand in the way: a stored config is hashed
as it is stored. What is still open is a stored config that a later library pin or a renamed view makes
invalid (OD-31).

## Inference

**Why can only a registered version be scored?**
Registering costs a sign-off, not a promotion, so a model is registered before it is scored. An
unregistered run is scored by Evaluation alone; there is no dev mode (D-143 (a)).

**What names the models to score, and why is no config read?**
The use cases' names. Each scores its latest version unless `versions={use case: version}` names
another, and the batch's record says how each was chosen. A version carries its own resolved config,
so an edited config cannot seem to change what a model scores
([inference](../components/inference.md)).

**Why must the period be named, and why may any period be scored?**
A step that publishes does not guess. Any period the sources hold may be scored; one that is not after
the model's validation period gets a warning, not a refusal, since it is a weak but valid choice. A
backfill is one call per period.

**Why does a batch hold more clients than Evaluation stored for the same period?**
Inference scores every eligible client, and a client whose target window has not closed is the one a
score is for. Evaluation measures, so its validation rows have a known label. A client both hold gets
the same score.

**Can one call read another table for a source?**
Yes: `sources=` (CLI `--source`) replaces one source for one call, such as a corrected copy. Editing the
environment file is not free: another path is other data (D-137), so EDA, Feature Checks and the runs
made so far would be refused. At scoring newer data is the point, so there it is a warning only.

**Why is a use case refused when a source has no row at the period?**
Its features would be null on every row, and the scores would look valid. A partial drop is not
refused: it shows in the matched share beside the window's range.

**Which checks refuse, which convert, and which only record?**
What makes a score wrong by construction is refused: a missing feature, duplicate keys, no eligible
row, a failed hash, a score out of range. A type that converts without loss is converted with a
warning. What makes a score questionable (row counts, null and unseen-level shares, the mean score) is
recorded and printed, and judging it is Monitoring's. A row whose features are all null is scored
([inference](../components/inference.md), D-143 (c)).

**Why are a batch's null shares compared with the test split's, not train's?**
The train frame is counted after sampling, so under negative downsampling its null share depends on
the outcome, and its unseen-level share is zero by construction. The test split is unsampled and held
out of fitting.

**Why does a failed use case not stop the others?**
Each use case has its own scores folder, so a failed one is simply absent for the period. The call
publishes the others and ends as an error naming the failed ones. What can be refused before scoring (a
missing version, another entity's, an unknown override) stops the whole call, every refusal named at
once. Whether a failure should publish nothing instead is OD-30.

**What happens when a source changes after a model is registered?**
- **The content is corrected:** score the period again. It is a new batch beside the old one, and
  `read_scores` takes the newest. Changed values are not detected; the appendix of notebook
  `07_inference` holds the lines to copy that score a stored batch again and count the rows that differ.
- **The table moves:** change its entry in the environment file. Each batch then records a warning that
  the source is read from elsewhere than it was trained on.
- **The schema changes:** a missing feature column fails that use case; a changed type is converted
  when nothing is lost and refused otherwise.

**What does a reinference guarantee?**
`from_batch` scores a stored call's use cases again with the same versions, and is refused when a
version now holds another model. On the batch's own period it warns when a source entry, the row count,
a model library or the framework version differs from the stored batch's. Without such a warning it
reproduces the batch as far as the code checks: equal values are not compared, so it assumes a source
period never changes once loaded (`CLAUDE.md` §4.10). It does not reuse a source override of the
stored batch ([inference](../components/inference.md)).

## The scores table

**Why these folders, and why is the batch id not just the version?**
One use case's folder is one table that any engine reads, split by `period=` and `scoring_batch_id=`;
the framework builds no Hive table over it. The id is the call's time and the version, so a period
scored again sits beside the earlier batch, and the newest batch is the largest id
([inference](../components/inference.md), D-143 (e)).

**Why is the period a folder and not also a column in the files?**
Spark, Hive and Impala read the folder as the column, and a reader of one period opens one folder.
pandas and pyarrow fail on a table that has it in both places.

**Which columns does a row carry, and why not more?**
What a consumer needs to use a score and to trace it; the rest is in the batch's record, `_batch.json`.
`margin` is there so that a later recalibration needs no rescoring. Columns are only ever added at the
end, because Impala matches a file's columns to a table's by position (D-143 (f)).

**Why is the id column's name a setting?**
Inside the framework the key is `unit_id` in every domain; the published table uses the consumer's
name for it (`scores.id_column`). Fix it before the first batch: after a rename an engine sees two id
columns in one folder.

**Why are `product` and `activity` config fields, not derived from the use case or the target?**
Two use cases can share one product, and one target rule serves an acquisition and an activation, so
deriving either would be a guess. They are optional labels a person writes; setting one after training
needs no retrain, and `register` freezes them into the version (D-128).

## Targets

**Why does `flag_goes_down` only count a 1 becoming 0?**
It mirrors `flag_goes_up`: a holder cannot acquire and a non-holder cannot leave. A client whose row
disappears at closing has no label, so the source has to code the closed state as 0 upstream
([target factory](../components/target_factory.md#the-rules)).

**Does a NaN in the target stop a run?**
No. It is no label, like a null: counted, printed and kept in the log. A target with no known value at
all fails ([target factory](../components/target_factory.md#reading-the-target-column)).
