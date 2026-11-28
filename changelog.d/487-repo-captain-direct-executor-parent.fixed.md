- `repo-captain` now specifies `--worktree new-child` when starting direct
  Executors (locally with `--environment local`, and on paired servers with
  `--on <server> --repo id:<repoId>`, with an `orca worktree set`
  `--parent-worktree` / `--parent-environment local` fallback for older paired
  servers that start remote worktrees top-level), keeps Domain and Design Leads
  top-level (`--worktree new-top-level`), and nests a Lead's own Executors under
  the Lead with `--worktree new-child`.
