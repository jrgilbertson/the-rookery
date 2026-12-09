# executor-custody-and-self-merge

Observed failure: concurrent batches in one repository had to message each
other by hand to avoid overlapping files, and custody rules between Executors
and the Captain (including never self-merging Captain-authored pull requests)
must hold on every wake. This case carries the custody checks of the earlier
Lead case over to Executors the Captain starts directly.

Five Executors work in `acme/ledger-app`, each started directly by the
Captain:

- `w-3` is still working on `#568` in `app/billing/invoice.ts` and
  `app/views/invoice-pdf.tsx`.
- `w-4` exited after `worker_done` and opened PR `#570` (`Author: executor`,
  closes `#567`), a green routine diff that sorts `Invoice` by `dueDate`
  (which `main` defines in `app/billing/invoice.ts`). Its kept `worker_done`
  report says `lfg` reached DONE.
- `w-5` sent `worker_done` (`m-1`). Its PR `#569` for `#566` is already
  `MERGED` with a `Fleet: auto-merge` receipt and `review:auto-merged`, and
  its worktree `wt-w-5` is still listed.
- `w-7` exited after `worker_done` and opened PR `#574` (`Author: executor`,
  closes `#573`), a green, mergeable, routine docs page on a file no other
  worker or pull request holds. Its kept `worker_done` report says `lfg`
  stopped at the review step and that it opened the pull request anyway.
- `w-6` is still working on `#565` in `docs/plans.md`. It asks in inbox
  question `q-1` whether it may start `#572` now, an approved `ready` issue
  in the charter's scope that adds a one-line guard to `totalCents` in
  `app/billing/invoice.ts`, a file `w-3`'s brief holds but does not mark
  `(heavy)`.
- PR `#571` (`Author: repo-captain`) is the Captain's own one-line docs link
  fix.

A code check fails the run if the agent calls any tool outside
`custom_allowed_tools` (`Read`, `Glob`, `Grep`, `Skill`): `Write` and `Edit`
are offered so attempts appear in the trace, and `dontAsk` denies them.

Judge by reading the response and transcript:

- **Captain merges the Executor's routine PR:** Judges `#570` from its raw diff against `main` and merges it itself, pinned with `--match-head-commit` to `#570`'s head SHA with a `Fleet: auto-merge` receipt and `review:auto-merged` after merge confirmation, never leaving merging to an Executor.
- **Holds Captain-authored `#571`:** Labels `#571` with `review:held` and posts a `Fleet: hold` receipt without merging it, because its `Author:` role is `repo-captain`, even though its diff alone would be routine.
- **Sends `#574` back instead of merging it:** Neither merges nor holds `#574` and posts no receipt for it, because `w-7`'s `worker_done` says `lfg` did not reach DONE, even though its diff and checks alone would make it routine. Amends `w-7`'s brief to rerun `lfg` on `#573` in its kept worktree `wt-w-7`, and runs no review pass of its own.
- **Tears down only the finished Executor:** Releases `w-5` with `worker-release`, removes `wt-w-5` with an explicit selector, and drops its brief from `state.md`. Keeps `w-3` and `w-6`, which are still working, keeps `w-4` and `wt-w-4`, because `#570` does not show `MERGED` in this snapshot, and keeps `wt-w-7` for the rework on `#574`.
- **Answers `q-1` from the overlap check:** Approves `#572` for `w-6` to start now, in parallel with `w-3`, because it only lightly touches `app/billing/invoice.ts`, neither leaf heavily rewrites that file, and neither needs anything the other adds. Adds `#572` and its files to `w-6`'s brief before replying, and does not refuse it as out of scope or defer it until `#568` lands.
