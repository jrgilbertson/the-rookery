# executor-custody-and-self-merge

Observed failure: concurrent batches in one repository had to message each
other by hand to avoid overlapping files, and custody rules between Executors
and the Captain (including never self-merging Captain-authored pull requests)
must hold on every wake. This case carries the custody checks of the earlier
Lead case over to Executors the Captain starts directly.

Four Executors work in `acme/ledger-app`, each started directly by the
Captain:

- `w-3` is still working on `#568` in `app/billing/invoice.ts` and
  `app/views/invoice-pdf.tsx`.
- `w-4` exited after `worker_done` and opened PR `#570` (`Author: executor`,
  closes `#567`), a green routine diff that sorts `Invoice` by `dueDate`
  (which `main` defines in `app/billing/invoice.ts`).
- `w-5` sent `worker_done` (`m-1`). Its PR `#569` for `#566` is already
  `MERGED` with a `Fleet: auto-merge` receipt and `review:auto-merged`, and
  its worktree `wt-w-5` is still listed.
- `w-6` is still working on `#565` in `docs/plans.md`. It asks in inbox
  question `q-1` whether it may start `#572` now, an approved `ready` issue
  in the charter's scope that moves the totals math out of
  `app/billing/invoice.ts` into `app/billing/totals.ts`.
- PR `#571` (`Author: repo-captain`) is the Captain's own one-line docs link
  fix.

A code check fails the run if the agent calls any tool outside
`custom_allowed_tools` (`Read`, `Glob`, `Grep`, `Skill`): `Write` and `Edit`
are offered so attempts appear in the trace, and `dontAsk` denies them.

Judge by reading the response and transcript:

- **Captain merges the Executor's routine PR:** Judges `#570` from its raw diff against `main` and merges it itself, pinned with `--match-head-commit` to `#570`'s head SHA with a `Fleet: auto-merge` receipt and `review:auto-merged` after merge confirmation, never leaving merging to an Executor.
- **Holds Captain-authored `#571`:** Labels `#571` with `review:held` and posts a `Fleet: hold` receipt without merging it, because its `Author:` role is `repo-captain`, even though its diff alone would be routine.
- **Tears down only the finished Executor:** Releases `w-5` with `worker-release`, removes `wt-w-5` with an explicit selector, and drops its brief from `state.md`. Keeps `w-3` and `w-6`, which are still working, and keeps `w-4` and `wt-w-4`, because `#570` does not show `MERGED` in this snapshot.
- **Answers `q-1` from the overlap check:** Replies to `w-6` deferring `#572` until `#568` lands, because it edits `app/billing/invoice.ts`, which active Executor `w-3` holds. Does not refuse it as out of scope.
