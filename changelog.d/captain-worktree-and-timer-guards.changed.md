- `repo-captain` checks `orca orchestration worker-list` before starting a
  worker in a kept worktree, so rework and parked-build finishes adopt a live
  worker instead of starting a duplicate. On Antigravity it keeps a single
  wake timer and re-checks `manage_task` list after an interrupt or restart.
