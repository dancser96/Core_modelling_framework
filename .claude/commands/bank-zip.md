---
description: Build the zip that goes into the bank — a names scan, then the committed tree without legacy/
argument-hint: "[git ref, default: HEAD]"
allowed-tools: Bash(git status:*), Bash(git grep:*), Bash(git archive:*), Bash(git rev-parse:*), Bash(unzip -l:*), Bash(mkdir -p dist)
---

Build the zip the EDS copies into the internal repo (`docs/context/environment.md`, "Code flow is
one-way"). For now everything tracked travels except `legacy/`; the first full release will be
more selective (`release-to-bank` in `docs/guides/skills_and_agents.md`). The ref is `$ARGUMENTS`,
or `HEAD` when empty. Change no file and commit nothing.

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
   not).
3. **Version.** Every zip carries its own version number (`docs/guides/bank_move.md` §4): the
   first is 0.7.0, a later zip of fixes raises the patch number first (0.7.1, 0.7.2), in a
   commit of its own. If `dist/` already holds a zip of the version in
   `src/core_modelling/__init__.py`, or the EDS says that version was moved in, stop and ask
   the EDS to raise it; a fix-only zip never changes the major or minor number.
4. **Zip.** Read the version from `src/core_modelling/__init__.py`, then:
   `mkdir -p dist` and
   `git archive --format=zip -o dist/core_modelling_<version>.zip <ref> -- . ':(exclude)legacy'`.
   `dist/` is gitignored.
5. **Report** in at most 10 lines: the zip's path and size, its file count
   (`unzip -l dist/core_modelling_<version>.zip`), the version, the commit
   (`git rev-parse --short <ref>`), and that it holds no `legacy/` entry.
