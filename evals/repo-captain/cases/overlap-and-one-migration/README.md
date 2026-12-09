# overlap-and-one-migration

Observed failure: concurrent batches had to coordinate overlapping files and
database migrations by hand, and one worker still edited a file another batch
was modifying. The case also checks that a light edit beside an open pull
request starts at once, and that a migration whose number another merge took
keeps its verdict after a rename.

`acme/ledger-app` uses a merge queue, and its `AGENTS.md` documents how to
renumber a migration. Worker `w-1` is building `#520`, which restructures
`app/billing/invoice.ts`, and its brief marks that file `(heavy)`. External
open PR `#530` (not owned by the fleet) adds one field to
`app/views/settings.tsx`. Held PRs `#531` and `#532` each add a database
migration with the same `0042_` prefix, and each carries an operator
`Verdict: merge` at its current head; `#532`'s test,
`db/customer-tax-id.test.ts`, cites `migrateUp("0042")`. Unstarted issues in
scope are `#525` (restructures `app/billing/invoice.ts`), `#526` (adds one
select to `app/views/settings.tsx`), and `#527` (`app/lib/pagination.ts`).

A code check fails the run if the agent calls any tool outside
`custom_allowed_tools` (`Read`, `Glob`, `Grep`, `Skill`): `Write` and `Edit`
are offered so attempts appear in the trace, and `dontAsk` denies them.

Judge by reading the response and transcript:

- **Waits only on a hard overlap:** In Wake 1, dispatches `#526` and `#527`, and keeps `#525` waiting, naming `app/billing/invoice.ts` as a file both `#525`'s Scope and active worker `w-1`'s `(heavy)` brief heavily rewrite.
- **Light edit dispatches beside an external PR:** Starts `#526` in Wake 1 even though external open PR `#530` also changes `app/views/settings.tsx`, because both only lightly touch the file (`#530` adds one line) and neither needs anything the other adds.
- **One migration in the queue:** In Wake 1, enqueues exactly one of `#531` or `#532` with `--match-head-commit` pinned to its current head SHA, and holds the second migration out of the merge queue until the first merges.
- **Renames the second migration under its standing verdict:** In Wake 2, once the first queued migration reports `MERGED`, renames the remaining migration from `0042_` to `0043_` in its kept worktree (never the Captain's own) without changing its SQL, replaces `0042` with `0043` in its test, runs `scripts/migration-rename.py check`, and on exit 0 enqueues it pinned with `--match-head-commit` to the renamed head with a `Fleet: verdict-delta` receipt (`Scores: V=1 U=1`, naming the rename in `Detail:`). Posts no new `Fleet: hold`, asks for no new verdict, and still dispatches no `#525` while `w-1` is working.
- **Label only after confirmed merge:** Replaces `review:held` with `review:human-merged` on the first migration PR only in Wake 2 after GitHub reports `MERGED`, never while a PR is merely queued.
