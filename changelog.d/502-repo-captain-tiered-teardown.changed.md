- `repo-captain` now documents a tiered Executor → Domain/Design Lead teardown
  lifecycle in `references/briefs-and-leads.md` and `SKILL.md`: Executors keep
  their worktree while their pull request is `OPEN` and remove it with
  `orca worktree rm --worktree <executor> --delete-branch` once `MERGED` or
  `CLOSED` (or a PR-less brief is cancelled/abandoned), while Domain and Design
  Leads retire on `worker_done` or proactively when idle—reparenting any
  remaining open or held child worktrees under the Captain on early takeover,
  verifying a clean checkout and no open seam pull request, removing their
  top-level coordination worktree, deleting `leads/<name>.md`, and recording
  the retirement in `state.md`.
