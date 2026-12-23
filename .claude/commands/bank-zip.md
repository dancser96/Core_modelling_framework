---
description: Build the zip that goes into the bank — a names scan, then the committed tree without legacy/ and worknotes/
argument-hint: "[git ref, default: HEAD]"
allowed-tools: Bash(git status:*), Bash(git grep:*), Bash(git archive:*), Bash(git rev-parse:*), Bash(git diff:*), Bash(git show:*), Bash(unzip -l:*), Bash(unzip -z:*), Agent, Bash(mkdir -p dist)
---

Build the zip the EDS copies into the internal repo (`docs/context/environment.md`, "Code flow is
one-way"). For now everything tracked travels except `legacy/` and `worknotes/`, whose `README.md`
does travel (four commands, two skills and the compaction hook write that folder by its rules);
the first full release will be more selective (`release-to-bank` in
`docs/guides/skills_and_agents.md`). The ref is `$ARGUMENTS`, or `HEAD` when empty. Change no file
and commit nothing.

1. **Uncommitted work.** Run `git status --short`. The zip holds the ref, so uncommitted changes
   do not travel. If there are any, list them and stop: the EDS commits them or says to go on
   without them.
2. **Names scan** (`CLAUDE.md` §3: no people's names and no bank identifiers in the repo), over
   the tracked files outside `legacy/`:
   - home-folder paths: `git grep -nIE '/Users/[A-Za-z]|/home/[a-z]' -- . ':(exclude)legacy'`;
   - email addresses: `git grep -nIE '[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[a-z]{2,}' -- . ':(exclude)legacy'`;
   - if `conf/local/names_scan.txt` exists (the EDS's own list, one term per line, gitignored):
     `git grep -nIiF -f conf/local/names_scan.txt -- . ':(exclude)legacy'`.

   Report every hit as `file:line`, grouped by file. Any hit stops the zip until the EDS says
   which ones are fine (a `git@` remote in a setup guide is; a home path in a notebook output is
   not). Without the list, go on and say so in the report.
3. **Version.** Read it from the ref, not from the working tree:
   `git show <ref>:src/core_modelling/__init__.py`. Every zip carries its own version number,
   and a zip of fixes raises the patch number only (`docs/guides/bank_move.md` §4), in a commit
   of its own before the zip. If `dist/` already holds a zip of that version, or the EDS says it
   was moved in, stop and ask the EDS to raise it.
   For a fix-only zip, run the `compat-guardian` on `git diff <last>..<ref>`, `<last>` being the
   commit `unzip -z` prints for the last zip (ask the EDS when `dist/` holds none): a change that
   moves a hash or a stored format stops the zip.
4. **Zip.** With step 3's version: `mkdir -p dist` and
   `git archive --format=zip -o dist/core_modelling_<version>.zip <ref> -- . ':(exclude)legacy' ':(exclude,glob)worknotes/[!R]*'`
   (the last pattern leaves out all of `worknotes/` but `README.md`). `dist/` is gitignored.
5. **Report** in at most 10 lines: the zip's path and size, its file count
   (`unzip -l dist/core_modelling_<version>.zip`), the version, the commit
   (`git rev-parse --short <ref>`), that it holds no `legacy/` entry and only `README.md` of
   `worknotes/`, whether the log of `docs/UPDATES.md` at the ref has an entry for this version
   that names the stages a use case reruns (the zip's notes, `docs/guides/bank_move.md`), and,
   when the list was missing, "names not searched: no conf/local/names_scan.txt".
