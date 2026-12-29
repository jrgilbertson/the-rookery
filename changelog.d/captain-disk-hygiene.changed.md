- `captain` now keeps host disks clear. At startup it prunes stale worktree
  entries and removes this repository's clean worktrees whose pull request has
  merged and that no worker uses. Captains and workers keep scratch files, eval
  workspaces and `.xcresult` bundles under `/tmp/herdr-scratch/<task>/` and
  remove them when done. A Captain may now stop its own idle workers and remove
  their pushed worktrees when disk is short, as it already could for RAM, but
  not for work on hold or waiting. It checks for ignored files before removing
  any worktree, because Git deletes those without a warning.
