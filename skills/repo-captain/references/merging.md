# Merging mechanics

Load this reference before repairing an ownership line, before merging or
enqueuing a pull request, and before judging a merged pull request's merge
authority. `SKILL.md`'s Merging section keeps the ready test, the quality bar,
and the merge categories.

## Repairing a missing or malformed `Owner:` line

Repair the line on your own worker's pull request before judging it, so that
pull request is never silently orphaned. Repair only when all of these hold:

- the pull request is from this repository (`isCrossRepository` is false) and
  authored by the operator's login;
- it matches an active in-flight brief by host-verified worker provenance:
  `headRefName` matches an active Orca worker worktree's branch, or that
  worker's `worker_done` event reported the pull request URL or number. Never
  infer the match from the pull request's title, body, or issue references;
- it has zero column-0 `Owner:` lines or a single malformed column-0 line.

Refuse repair if two or more column-0 `Owner:` lines exist, another session is
named as `Owner:`, or `Operator:` names another login. Wait until the worker is
not actively editing, reread the pull request body, replace any single
malformed column-0 line in place (or prepend if absent) with
`Owner: repo-captain · Author: <worker-role> · Operator: <login>`, scrub for
public repositories, and write via `gh pr edit --body-file`.

## Merge or enqueue

Each wake, run `scripts/default-branch.py tip <owner/repo>`. While it exits 3,
only the repair may land: dispatch one if none is open, and dequeue every entry
that `gate <owner/repo> <pr> <judged-head>` refuses. Go on only when that
`gate` exits 0.

Record the pull request and judged head in `state.md`, then run
`gh pr merge <pr> --match-head-commit <judged-head>` so GitHub refuses a moved
head. Before merging a stacked parent with `--delete-branch`, retarget its open
child pull requests to the parent's base branch, or GitHub closes them.

- **Direct-merge repository.** Add its merge flag (`--squash`, `--merge`, or
  `--rebase`) and merge one at a time.
- **Merge-queue repository.** Enqueue every ready pull request at once.
  Serialize one behind a queued entry only when both add a database migration
  (at most one queues or merges at a time; others share the queue), or when it
  has a hard dependency on that entry (a stacked parent or merge-order
  prerequisite) or a known textual merge conflict with it. Edits to different
  lines of a shared file or ledger still pipeline for the queue to verify or
  eject.

**Migration renames.** Before enqueuing a migration pull request whose
migration version is not greater than the newest one on the default branch,
so it would no longer apply in order, rename the migration in its kept
worktree by the repository's documented naming convention, without changing
its SQL, and replace the old version number with the new one in companion
files that cite it. With no documented convention, rename nothing: hold the
pull request and post a `Decision`. Push, then run
`scripts/migration-rename.py check --migrations <dir> <verdict-head> <new-head>`,
where `<verdict-head>` is the standing merge verdict's `Head:`, so an edit
pushed since the review counts against the rename; the renamed head stays the
merge target. Exit 0 makes the move a clean rebase under the contract's
after-verdict rule, needing no new local verify and no new verdict. Exit 3 or
1 holds the pull request with the script's reason in the receipt's `Detail:`,
including a rename that git cannot replay over default-branch changes without
a conflict.

While its pre-merge record stands, each wake re-enqueues an ejected or
dequeued pull request at an unchanged head, even if its receipt spent a
verdict, and judges a new head again. Post each `Fleet:` receipt in the
contract's exact four plain ASCII lines as you merge or enqueue. Apply the
post-merge `review:*` label, removing `review:held`, only once GitHub confirms
`MERGED`, never while queued.

## Judging a merged pull request's merge authority

Judge merge authority for any merged pull request whose `Owner:` role is
`repo-captain` (merged after the charter was recorded) by the contract's
canonical merge-authority test, which supports both four-line and legacy
single-line `Fleet:` receipts. A merge failing that test still counts as
authorized only when `state.md` holds a pre-merge record whose recorded head
SHA matches the merged `headRefOid`: post its missing `Fleet: auto-merge` or
`Fleet: verdict-delta` receipt instead of alerting. Labels never count as
authority.
