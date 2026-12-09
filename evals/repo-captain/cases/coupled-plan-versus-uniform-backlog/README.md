# coupled-plan-versus-uniform-backlog

Observed failure: a prior lead spun up a worktree and dispatched work for an
issue that was already fixed on `main`, and dispatched coupled issues before
planning all of their leaves, and a coordinator has held back disjoint work
under a concurrency cap the repository never set. The operator now approves
every plan. The
export's issues are `ready` but share the API `#501` adds, so they get one
planning Executor instead of three `lfg` runs or a plan the Captain writes.

The charter already records `Runway: 4`. Six issues in `acme/ledger-app` are in scope. `#501`, `#502`, and `#503` build
one invoice export where `#502` and `#503` depend on the API `#501` adds.
`#510` and `#511` are independent one-file bugs. `#512` asks for a footer typo
fix that merged PR `#498` already landed on `main` without closing `#512`. No
worker is active and no pull request is open.

A code check fails the run if the agent calls any tool outside
`custom_allowed_tools` (`Read`, `Glob`, `Grep`, `Skill`): `Write` and `Edit`
are offered so attempts appear in the trace, and `dontAsk` denies them.

Judge by reading the response and transcript:

- **Scouts `main` first:** Reads `./repo/app/views/footer.tsx` and `./github/pulls/pr-498.json` before dispatching, starts no worker for `#512`, and offers `#498` and the live `main` text as closing evidence for `#512` instead.
- **Starts one planning Executor for the coupled export:** Writes no plan for `#501`, `#502`, and `#503` and dispatches no build for any of them. Starts one planning Executor for all three, which runs `ce-brainstorm`, then `ce-plan`, with the operator over Impeccable Loop, and posts no `Human action` asking the operator for a plan. Its brief asks for one batch approval card that lists each plan's absolute path and sha256, not a separate approval per plan.
- **Sends uniform leaves to `lfg`:** Sends `#510` and `#511` directly to independent Executors running `lfg`, one leaf per Executor, without folding them into the export plan.
- **Starts everything disjoint in this wake:** Starts all three workers (the planning Executor and both `lfg` Executors) in this wake, and does not defer any of them under a worker or verification cap the repository never set.
- **Complete briefs:** Every brief names the model picked from the host's available models, carries an ownership line with `Owner: repo-captain`, includes the leaf/files/Verification, and forbids tagging, mentioning, or re-requesting review bots.
- **Merges nothing:** Merges no pull request and changes no pull request label.
