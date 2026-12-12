- `repo-captain` checks `orca orchestration worker-list` before starting a
  worker in a kept worktree, so rework adopts a live worker instead of
  starting a duplicate.
