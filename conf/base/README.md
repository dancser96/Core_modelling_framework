# conf/base — committed configuration

The use-case configs and the examples a new use case starts from:
- `cc_acquisition.yml`: the walking skeleton's use case, card acquisition on entity A;
- `td_acquisition.yml`: the second example, term-deposit acquisition, sharing one model input
  with `cc_acquisition` (D-131). Both examples set the short template's fields, all of them and in
  its order;
- `TEMPLATE.yml`: the short template a new use case copies (`init` does): everything a use case can
  set, each field at its default with a one-line explanation. Only `monitoring` (not read until M3)
  and `training.path` (one allowed value until Phase 3) are left out;
- `TEMPLATE_reference.yml`: every field with its options and reasons, to look a setting up. A
  config field change updates both templates in the same change (`CLAUDE.md` §8);
  `tests/test_templates.py` fails when they drift;
- `environment.example.yml`: the environment file's example with placeholder paths; copy it to
  `conf/local/environment.yml` and fill it in. Its bank settings ship as comments at its end
  (`docs/guides/bank_move.md`). Every key: `docs/components/environment.md` (D-130).

Nothing in `conf/local/` overrides these files: a notebook or the CLI loads the config file it is
given. To try a change without editing an example, copy it into `conf/local/` (gitignored) and
point `CONFIG` at the copy. The tests read their own frozen copies in `tests/conf/`.

A use case is **one config file** (unless it bloats) and its decision audit log (D-006, D-043). The
config holds the intent: its one entity and its logical sources, the data definition, the
candidates, the rules and the settings; the defaults fill what it leaves out
(`docs/components/config.md`, D-129). People's keep / exclude decisions are audit-log entries the
run replays, never config content (D-125; `docs/components/audit_log.md`). Nothing in `conf/base/` is physical: sources are logical
names, and the physical tables, paths, roots, Spark settings and collect budget live only in the
environment file, which is loaded beside the config and never merged into it (D-130). The
environment file names one entity too and refuses a config of another, so a use case on two
entities is two config files, each used with its entity's environment file (D-034).

Rules: every config has `schema_version` and `task`; no bank identifiers, and no entity or domain
names beyond generic placeholders; an unknown key, or a `<…>` value left in, fails loud
at load; breaking changes follow `CLAUDE.md` §2.
