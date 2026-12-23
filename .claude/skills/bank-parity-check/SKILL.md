---
name: bank-parity-check
description: Check that code will run inside the bank's environment (Python 3.11, PySpark 3.5.8, Java 11, numpy 2.4.6, pinned packages, raw HDFS, one-way code flow). Use this whenever adding or changing imports or dependencies, writing IO, path, Spark-session or file-transport code, using a library API you are not certain exists in the pinned version, or preparing a release zip.
---

# Bank parity check

The code is developed outside and copied into the bank as a zip. Anything that only works on the
laptop becomes a bug found weeks later that nobody can debug from outside. Pinned versions and
known traps: `docs/context/environment.md` and `docs/context/lessons.md`.

## Checklist

`CLAUDE.md` §5 (pins and known traps), §3 (environment and identifiers) and §2 (no pickle once
promoted, D-051) are the rules. Beyond their wording, check:

- [ ] **Dependencies.** Every import is in `requirements.txt` or the standard library. New package
      → stop and ask the user whether it exists internally.
- [ ] **API exists in the pinned version.** Verify signatures against the installed version
      (`pip show`, `help()` in the venv), not memory.
- [ ] **pandas-on-Spark** (`pyspark.pandas`) is not used at all.
- [ ] **HDFS.** Reads outside Spark go through the environment adapter's transport (T3).
- [ ] **Local I/O** helpers coerce `Path(x)` at the boundary (T4).
- [ ] **Write modes.** No overwrite inside loops; batch-scoped outputs written once (T6, T7).
- [ ] **Python 3.11 only.** No syntax or stdlib features beyond it.
- [ ] **Tests run on local Spark** with the pinned versions (not stubs).

## Output

List each item as ok / issue (file:line + fix). Anything uncertain gets flagged as "verify inside
the bank" with a one-line check the user can run internally.
