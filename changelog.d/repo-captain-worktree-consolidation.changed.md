- `repo-captain` consolidates planner and build worktrees to one checkout per
  active pull request or stack: the first eligible leaf reuses a clean,
  fast-forwardable planner worktree and deletes it on its own teardown, while
  multi-leaf siblings and delayed approved plans stage read-only into the
  Captain's owner-only outside-repo `$state/plans/` directory (tracked under
  active-only `Staged plans` in `state.md`) so build Executors copy them to a
  private `mktemp -d` working file for stock `lfg` and teardown deletes each
  staged file once every pull request in its leaf or stack closes.
