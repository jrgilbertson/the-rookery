- `repo-captain` planning Executors now stay open from planning until every
  pull request from their bundle merges or closes. The Captain starts and
  retries them with `--keep-open`, starts nothing for one whose card is open
  whatever its liveness reads, wakes it with `send` rather than retrying it
  once that card is answered, and their brief tells them to hold
  `worker_done` until the operator approves the bundle, so one planner owns
  every revision while the approval card is open. `Build` no longer releases
  the planner or removes its worktree early: each leaf records a `Planner:`
  link, and teardown closes the planner and its worktree once the last leaf
  referencing it closes. Before, a planner that reported done while its card
  was open could be revised by a second worker in the same worktree at the
  same time. A `managing-issues` preview too long for a Loop card now also
  goes to an outside-repository `preview.md`, which the Captain checks by
  SHA-256 before filing instead of asking the planner to write it out again.
