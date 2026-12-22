# conf/local — environment-specific configuration (gitignored)

Everything in this folder except this README is ignored by git, and no zip carries it. It holds:
- **the environment file** `environment.yml` (D-130), copied from
  `conf/base/environment.example.yml` and filled in with that example's keys: the Spark
  settings and where scoring's Python steps run, the roots (`roots.data`, the workspace's disk;
  `roots.shared`, where registered versions and scores go), the physical table or path of each
  logical source of its one entity, the collect budget, the model libraries' threads and the scores'
  names. Every key: `docs/components/environment.md`;
- **a user's own use-case configs**, such as a copy of an example to try a change without
  editing it (`conf/base/README.md`).

On a laptop the environment file points the logical sources at the synthetic dataset in
`data/01_raw/` and the data root at `data/`; inside the bank it holds the workspace's settings
(`docs/guides/bank_move.md`). The framework finds it by a path argument or the
`CORE_MODELLING_ENVIRONMENT` variable, never from the working directory. It is loaded beside the
use-case config, never merged over it, and the hashes exclude it. Nothing here ever enters the
repo, and nothing inside the bank ever leaves it.
