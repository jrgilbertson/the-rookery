- `repo-captain` briefs require stock `lfg` and no longer let a brief replace
  `lfg`, or any of its steps, with hand-rolled `ce-work` or `ce-code-review`
  prompts. Each Executor says in `worker_done` whether `lfg` reached DONE and
  names any step or check that did not run and why. Before merging or holding
  an Executor's pull request, the Captain rereads that report from Orca;
  unless it says `lfg` reached DONE, the Captain sends the work back to rerun
  `lfg` in its kept worktree, or posts a decision when `lfg` stopped on one
  only the operator can make. Parked builds now run `lfg mode:local-only`,
  record steps that need a shared gate as skipped for the finish to run, and
  need a Compound Engineering plugin whose `lfg` has that mode; after
  updating, update the plugin on each fleet host.
