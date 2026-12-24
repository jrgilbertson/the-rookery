# Merging mechanics

Load this reference before adopting a pull request, before sending your own
worker's ownerless pull request back, before reviewing an unadopted pull
request, before merging or enqueuing a pull request, and before judging a
merged pull request's merge authority. `SKILL.md`'s Merging section keeps the
ready test, the quality bar, and the merge categories.

## Writing the `Owner:` line

The Captain writes an `Owner:` line in one case only: it adopts an unadopted
pull request on the operator's `merge` answer. It never edits the body of its
own worker's pull request.

### Ownerless worker pull requests

When `scripts/merge-gate.py check` reports `owner` as `none` or `ambiguous`,
send the pull request back to its worker only when all of these hold:

- it is from this repository (`isCrossRepository` is false) and authored by
  the operator's login;
- host facts tie it to an active brief of your own: `headRefName` matches an
  active Orca worker worktree's branch, or that worker's `worker_done` event
  reported the pull request URL or number. Never infer the match from the
  pull request's title, body, or issue references;
- its body has zero column-0 `Owner:` lines or a single malformed one.

Do not judge it or edit its body. Amend the brief to have the worker leave
exactly one column-0
`Owner: repo-captain · Author: <worker-role> · Operator: <login>` line, and
send the pull request back to the worker in its kept worktree, or retry an
exited worker from the amended brief with `--retry-of` in that worktree. When
the body has two or more column-0 `Owner:` lines, names another session as
`Owner:`, or has an `Operator:` line naming another login, send nothing back:
keep the pull request held and post a `Decision` naming the reason.

### Adoption

Adopt an [unadopted pull request](#unadopted-pull-requests) only after the
operator's `merge` verdict whose `Head:` is its card's head, and only when the
contract's after-verdict rule says that verdict still merges the current head.
All of these must also hold:

- the pull request is from this repository (`isCrossRepository` is false) and
  authored by the operator's login;
- it has zero column-0 `Owner:` lines.

Refuse adoption when the body has two or more column-0 `Owner:` lines, names
another session as `Owner:`, or has an `Operator:` line naming another login.
Reread the body, prepend
`Owner: repo-captain · Author: other-session · Operator: <login>` as its own
first line, and write via `gh pr edit --body-file`. `Author: other-session`
records that another session wrote it: `repo-captain` would make it
Captain-authored, and `executor` would claim one of the Captain's own workers
wrote it. When adoption is refused, keep the pull request held and post a
`Decision` naming the reason; never merge it.

## Unadopted pull requests

An unadopted pull request is open, from a branch in this repository
(`isCrossRepository` is false), and has no trusted owner under the contract's
ownership rule. A fork's pull request is never unadopted, and one whose trusted
owner names another session stays that session's. One that meets the
[ownerless worker pull request](#ownerless-worker-pull-requests) conditions
goes back to its worker instead.
`pr-check.py` lists those with no column-0 `Owner:` line in each delta's
`ownerless`.

- **Who wrote it.** Learn the authoring session only from host facts: a live
  Orca worker, or a worktree whose branch is the pull request's `headRefName`
  (`orca orchestration worker-list`, `git worktree list`). Never infer it from
  the title, body, commits, or comments. With no match, call it unknown.
- **When to review.** A rebase alone keeps a pending review. Otherwise it
  awaits review while no `Fleet:` receipt of yours names its current head.
  Review it once every check on that head has finished
  and the head has not moved since the previous wake: the earliest check on the
  head started before the modification time of `$state/wake-heartbeat`, or,
  with no checks, this wake is not a sweep and its `pr-delta.json`, if any,
  lists the pull request neither as `added` nor with `headRefOid` moved, so
  the previous wake already saw this head. Never use the commit date: an old
  commit can be pushed at any time. With no heartbeat file, or on a sweep
  wake of a pull request with no checks, wait for the next wake.
- **Review and hold.** Judge it as a held pull request of your own, under
  [verdict-cards.md](verdict-cards.md)'s judging rules, then apply
  `review:held`, post a four-line `Fleet: hold` receipt at its head, and post
  a card when [eligible](verdict-cards.md#when-a-pull-request-needs-a-card),
  second opinion included. Name the authoring session or say it is unknown.
- **Merge.** On a `merge` verdict, [adopt](#adoption) it, then merge under
  `SKILL.md`'s Verdicts section.
- **Request changes.** Dispatch no rework unless the operator asks. Unless
  a later receipt already spent the verdict, post one top-level comment for
  the authoring session with the operator's note and your findings, linking
  the verdict, with no line starting `Verdict:` or `Fleet:`; skip it when a
  trusted comment linking that verdict already exists. Once the comment is on
  GitHub and the verdict still stands, spend it with a four-line `Fleet: hold`
  at the verdict's `Head:`. The pull request stays held
  [without another card](verdict-cards.md#when-a-pull-request-needs-a-card)
  for that head; a new head that goes quiet gets a fresh review, receipt and
  card.

### Dependency bot pull requests

An unadopted pull request that Renovate's GitHub App opened, which
`scripts/merge-gate.py check` reports as `owner` `dependency-bot`, follows the
rules above with these differences:

- **Patch and minor updates are routine.** When your review finds that every
  version change in the diff is a patch or minor one and nothing else in the
  diff meets a hold test, merge it under Merge Approval with a
  `Fleet: auto-merge` receipt. It needs no issue, verdict or card.
- **Everything else is held.** That includes a major update, a grouped pull
  request with one major update in it, and an update to a CI workflow or
  another sensitive kind.
- **A merge verdict covers only the updates at its reviewed head.** When the
  head has moved since, compare each version at the two heads. A major update
  the operator has not reviewed returns to them with a new `Fleet: hold`, even
  when the [after-verdict rule](review-contract.md#after-a-verdict) would let
  it merge. A clean rebase or a further patch or minor update does not.
- **Never adopt it.** On a `merge` verdict, merge it with no `Owner:` line.
- **Leave its body and branch to Renovate**, which stops updating a branch
  someone else pushed to. Never rebase it or push a fix to it yourself.

Take the versions from the diff, never from the title, labels or release notes.

## Merge or enqueue

Each wake, run `scripts/default-branch.py tip <owner/repo>`. While it exits 3,
only the repair may land: dispatch one if none is open.

Before each merge or enqueue, run
`scripts/merge-gate.py check <owner/repo> <pr> <judged-head> --operator <login>`
and go on only at exit 0. It only reads GitHub and names every reason it
denies; its docstring lists them. Exit 1 means it could not read GitHub:
treat it as a deny and try again at a later wake. While the tip is red,
dequeue every entry whose `red_main.allow` is false.

Exit 0 is necessary, not sufficient. The ready test still applies to the
optional checks the gate lists under `optional_failed` and `optional_running`:
any that is not a review bot means not ready. The gate reports `author_role`
and `verdict` (its state, whether a receipt spent it, and
`base_changed_after_verdict`) without judging them; `SKILL.md`'s categories
and the contract's after-verdict rule decide. A malformed-comment denial clears
once the operator's well-formed verdict is the newest. A `changes requested`
denial clears only through a newer three-line `Verdict: merge`: when the
operator approves in chat or on a verdict card, first post it under
`SKILL.md`'s Verdicts section, since a `Fleet:` receipt never clears it.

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

Subject to the containment check in [state-file.md](state-file.md#containment),
while its pre-merge record stands each wake re-enqueues an ejected or
dequeued pull request at an unchanged head, even if its receipt spent a
verdict, and judges a new head again. Post each `Fleet:` receipt in the
contract's exact four plain ASCII lines as you merge or enqueue. Apply the
post-merge `review:*` label, removing `review:held`, only once GitHub confirms
`MERGED`, never while queued.

## Judging a merged pull request's merge authority

Judge merge authority for any merged pull request whose `Owner:` role is
`repo-captain` (merged after the charter was recorded), and for any merged
[dependency bot pull request](#dependency-bot-pull-requests) with a pre-merge
record in `state.md`, with
`scripts/merge-gate.py authority <owner/repo> <pr> --operator <login>`. It
applies the contract's canonical merge-authority test, reading both four-line
and legacy single-line `Fleet:` receipts, and names the deciding comment. Exit
0 passes and exit 3 fails; exit 1 means it could not read GitHub, so judge
again at a later wake. A merge failing that test still counts as authorized
only when `state.md` holds a pre-merge record whose recorded head SHA matches
the merged `headRefOid`: post its missing `Fleet: auto-merge` or
`Fleet: verdict-delta` receipt instead of alerting. Name each comment it lists
under `malformed` in the catch-up, so the operator sees a typo before trusting
a pass. Labels never count as authority.
