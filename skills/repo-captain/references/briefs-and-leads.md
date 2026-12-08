# Briefs and Leads

Load this reference before writing or amending a worker brief or starting,
retiring, or replacing a Domain or Design Lead. Shared custody, overlap,
worktree, and alert rules stay in `SKILL.md`.

## Worktree parenting

Keep the Orca sidebar hierarchy aligned with who dispatched each worker:

- **Direct Executors on the Captain's own machine.** Start new work with
  `orca orchestration worker-start --environment local --worktree new-child`
  (omitting `--repo` for same-project Git work) so the worktree nests directly
  under the Captain's worktree.
- **Direct Executors on a paired server (`--on <server>`, Captain only).** Start
  new work with
  `orca orchestration worker-start --on <server> --worktree new-child --repo id:<repoId>`,
  taking `<repoId>` from that server's
  `orca project setups --environment <id> --json` row per Orca's `orchestration`
  guide. Current Orca nests the remote worktree under the Captain's workspace
  natively. If an older paired server warns in the start receipt that it fell
  back to a top-level worktree (or refuses remote `new-child`, requiring
  `--worktree new-top-level --repo id:<repoId>`), attach the Captain as its
  cross-host parent right after start: read the Captain's `address.worktree`
  (such as `identity:<identity>`) from
  `orca worktree current --environment local --json`, then run:

  ```sh
  orca worktree set --environment <server> --worktree <new-worktree-selector> \
    --parent-worktree <captain-worktree> --parent-environment local
  ```

  If that older server also rejects cross-host `worktree set`, keep the worker
  running and note the missing parent link in the catch-up.
- **Rework on an existing pull request.** Reuse the pull request's kept
  worktree selector (`--worktree <selector>`, omitting `--repo`) instead of
  creating a new child or top-level worktree. Before any start into a kept
  worktree, including a parked build's finish, check
  `orca orchestration worker-list` for a live worker already in that worktree
  and adopt it rather than start a second one.
- **Domain and Design Leads.** Keep Leads top-level (`--worktree new-top-level`),
  never parented under the Captain; their own Executors nest under the Lead's
  worktree (`--worktree new-child`).

## Worker brief template

Every brief carries:

- the leaf and the file list the overlap check uses (for a planned leaf, the
  files its plan names), plus its Verification, or for a planned leaf the
  approved plan's absolute path, run as `lfg <plan path>`
- the model picked
- the subagent rule: the skills the brief names, such as `lfg`, `ce-plan`, and
  the skills they call, may run their own subagents; start other workers only
  as a Lead, under [Domain and Design Leads](#domain-and-design-leads)
- the ownership line on its own line starting at column 0 in the pull request
  body, with `repo-captain` as the `Owner:` role and the worker's own role as
  `Author:`
- the stacking rule: build on at most one held pull request whose checks
  pass, using `gh-stack`, never on a chain of unreviewed pull requests; a leaf
  whose prerequisite orders merging only parks instead
  ([Parked builds](#parked-builds))
- the bot rule and the scrub rule from `SKILL.md`'s Rules for every step
- the question rule, naming the charter's Loop workspace: ask the operator
  through Impeccable Loop as Loop's own instructions say, in that workspace.
  Ask the Captain with `orca orchestration ask` first when the charter may
  already settle the question (scope, overlap, or an earlier operator
  decision), and whenever Loop can't take it (no tools, no workspace named, or
  a failed post)
- the instruction to show evidence beside each Verification item in the pull
  request body
- the instruction to keep local service and database stacks running through
  `ce-babysit-pr` (until initial review and CI settle, rather than tearing
  them down before `gh pr create`), tear them down right before sending
  `worker_done`, keep the worktree, and never push to a held pull request.
  Only the Captain applies `review:held`.

## Planning Executors

A planning Executor plans one issue, or one set of coupled `ready` issues,
with the operator over Loop, then stops. Start it like a direct Executor. It
reserves no files, since it writes only the repository's ignored plan path.
Its brief carries the model, the question rule, the subagent rule, and the bot
and scrub rules, and tells it to:

- run `ce-brainstorm`, then `ce-plan`, asking the operator every question
  through Loop under the question rule
- get the operator's approval of the final plan, naming the plan's absolute
  path, on a Loop card, or through the Captain when Loop can't take it under
  the question rule, and make no edit to the plan after that approval without
  a new one
- never run `lfg` or `ce-work`, commit, push, or open a pull request
- keep the worktree and the untracked plan, and send `worker_done` naming the
  plan's absolute path, its expected files, and the approval card's ID, or
  saying the approval went through the Captain

**Build.** On that `worker_done`, read the named card yourself with
`loop.answer`, or for an approval that went through you, find the operator's
answer in your own chat. The plan is approved only when the operator approved
it, the approval names the reported plan path, and the plan file was not
modified after that answer. Otherwise treat the plan as unapproved: keep only that leaf
waiting and post a `Decision`. Once it is approved, run the overlap check on
the plan's expected files, then start a fresh Executor in the planner's kept
worktree (`--worktree <selector>`, as for rework) with the usual brief and
`lfg <plan path>`, or park it under [Parked builds](#parked-builds).

## Parked builds

A parked build lets a leaf whose prerequisite orders merging only, under
`SKILL.md`'s start-order rule, do all its work except what depends on the
final base. Ledgers, guardrail or lint scripts, generated files, and test or
capture helpers that the prerequisite changes are facts the leaf picks up at
rebase, not reasons to wait. A plan that ships more than one pull request
never parks: send it to `lfg` once its prerequisite merges, so it keeps its
stack.

**Build brief.** Dispatch at once with the usual brief, naming the
prerequisite pull request, and in place of `lfg` tell the Executor to:

- implement through `ce-work mode:return-to-caller` (passing the plan path
  for a planned leaf), with focused tests for the leaf's own files (a migration may be written now; the one-migration
  rule applies when it queues to merge)
- review the local diff with `ce-code-review` and apply its fixes
- commit on the leaf's own branch, and not push, open a pull request, rebase
  onto the unmerged prerequisite, recount its ledger, run the full verify
  suite or browser gate, start a local database or browser stack, or claim a
  shared local database or browser lock
- keep the worktree and send `worker_done` naming the branch, the
  prerequisite it waits on, and its focused-test results

**Finish brief.** When the prerequisite merges, release each leaf parked on
it into its kept worktree (`--worktree <selector>`, as for rework), telling
the Executor to:

1. rebase onto a freshly fetched `origin/<default-branch>`
2. update what the prerequisite changed that the leaf must match: ledger or
   violation counts, regenerated files, or migration order
3. run the repository's full verify suite, then `ce-test-browser` for a leaf
   with pages to test
4. ship the leaf's commits with `ce-commit-push-pr` and keep the pull request
   green with `ce-babysit-pr`, under the rest of the usual brief

If the prerequisite closes unmerged or changes direction, amend or stop the
parked build under `SKILL.md`'s direction-change rule.

**Pace shared gates.** Parked builds exist so heavy gates run once, on the
final base. When several finishes would share a scarce gate, such as a
browser runner, a local database, or a fixed port, release only as many as
the gate can run at once (one unless the repository says otherwise), in
leverage order. Release the next only when a finish frees the gate: its
`worker_done`, sent after it tears down its stacks, not its pull request
opening, since stacks run through `ce-babysit-pr`.

## UI/UX briefs

Any brief for a UI/UX leaf, sent by the Captain or by a Domain or Design
Lead, adds these instructions without changing how `lfg` runs:

- **Default UI/UX skill.** Name `impeccable` (`impeccable context`,
  `craft-floor.md`, and `DESIGN.md`) as the default UI/UX design skill
  alongside any applicable platform or framework skills (such as
  `modern-web-guidance`, `mobile-native`, `break-ui`, or React guidance), so
  `impeccable` adds to rather than suppresses them.
- **Unattended `impeccable audit` after `lfg` (interactive UI/UX web pages
  only).** Scope this gate strictly to interactive UI/UX web pages. Do not
  require `impeccable audit` for static diagram or image plates; verify those
  via before-and-after renders instead. For interactive UI/UX web pages, once
  stock `lfg` or a parked build's finish completes (including
  `ce-test-browser` and its initial `ce-babysit-pr`) and before sending
  `worker_done`, run an unattended
  `impeccable audit` on the pull request branch:
  - Proceed without pausing for user questions.
  - Auto-fix verified P0 and P1 objective technical findings (accessibility,
    contrast, responsive or zoom overflow, touch targets, design tokens, and
    `DESIGN.md` integrity).
  - Record the audit result and audited head commit in the pull request body,
    including any remaining P2 and P3 findings or subjective design tradeoffs
    instead of redesigning unasked.
  - Keep transient `.impeccable/` audit and critique snapshots out of git
    (never commit them), while leaving any intentionally tracked
    `.impeccable/design.json` intact. When fixes land, run local checks, push
    one follow-up commit, record the audit result for that head in the pull
    request body, and confirm CI settles through `ce-babysit-pr` before
    sending `worker_done`.
- **Design judgment.** UI Executors and Leads ask the operator for design
  choices themselves, through Impeccable and Loop as their own instructions
  say, including interactive `impeccable critique` and `/impeccable live`.

## Domain and Design Leads

Start a Domain or Design Lead on the Captain's own machine as a top-level peer
(not parented under the Captain) with
`worker-start --environment local --worktree new-top-level --keep-open`. The
Lead makes its own child Run with `run-create --environment local` and starts
its Executors locally with `--environment local --worktree new-child` so they
nest under the Lead's worktree.

- **Fixed leaves.** Give the Lead a set of leaves and their file lists. For
  any new leaf, including a design-system seam, the Lead asks the Captain with
  `orca orchestration ask`, and the Captain answers from the overlap check.
- **Models.** The Lead picks its Executors' models by the same rule as the
  Captain.
- **Fan out.** The Lead's brief carries `SKILL.md`'s start-order rule and its
  wake-step-7 question. The Lead asks that question at each wave start and
  on each Executor's `worker_done`. It starts every assigned leaf that shares
  no files with active or parked work, parks each leaf whose prerequisite
  orders merging only, and never holds a disjoint leaf behind one in-flight
  pull request. When a prerequisite merges, the Captain tells each Lead with a
  leaf parked on it (`orca orchestration send --to dispatch:<lead-dispatch>`),
  and the Lead releases the finishes under [Parked builds](#parked-builds).
  The Captain releases them itself once the Lead has retired.
- **No merging.** The Lead's hand-up is the pull request on GitHub. The
  Captain judges it from the raw diff like any other.
- **Design Lead.** A Design Lead keeps sibling UI pull requests consistent
  with the design system. When siblings need a token or component the system
  lacks, it opens one seam pull request that adds it. That pull request is a
  sensitive kind, so it is held, and siblings may stack on it.
- **Retiring.** A Lead retires when it sends `worker_done`, or proactively when
  the Captain sees it is idle with zero active Executors or parked builds, no
  open child or seam pull requests, no remaining assigned leaves, and no
  upcoming concurrent group meeting the Lead threshold (`>= 2` UI or `>= 3`
  domain leaves). Follow
  [Tiered teardown](#tiered-teardown) for keep/retire rules, early-takeover
  child reparenting, worktree removal, `leads/<name>.md` cleanup, and the
  `state.md` entry. Later rework on one of its pull requests is grouped afresh.
- **Dropped Leads.** Replace a Lead that `exited` from its state file. Leave
  one that reads `unverifiable` or `lost` without a replacement, keep its
  files reserved, and list its group in the catch-up.

## Tiered teardown

Match worktree removal to the worker hierarchy so Executors clear before their
parent Lead, and no open, held, or parked work loses its checkout:

- **Executor tier (direct or Lead-owned).** Keep an Executor's worktree intact
  while it holds a parked build or an approved plan awaiting its build, or its
  pull request is `OPEN` (including held, merge-queue, or rework).
  Once GitHub confirms the pull request is `MERGED` or `CLOSED` (unmerged)—or a
  pull-request-less brief is cancelled or abandoned—stop or release the worker
  if needed (`worker-stop` if live, `worker-release` if still held) and remove
  its worktree with an explicit selector (never `current` or `active`):

  ```sh
  orca worktree rm --worktree <executor> --delete-branch
  ```

  Add `--environment <server>` when the Executor ran on a paired server.
- **Domain / Design Lead tier (normal tiered teardown).** Keep a Lead's
  top-level coordination worktree while it has active Executors, remaining
  assigned leaves, any open, held, or parked child Executor worktree still
  nested underneath it, or an open seam pull request of its own. Retire the
  Lead whenever it sends `worker_done` **or** the Captain sees it has zero
  active Executors and zero parked builds, all of its Executors' pull requests
  have merged or closed (with their child worktrees removed), no open seam
  pull request of its own, no
  remaining assigned leaves, and no upcoming concurrent group meeting the Lead
  threshold (`>= 2` UI leaves or `>= 3` domain leaves).
- **Early takeover / quota-stop guard.** If the Captain retires or takes over a
  Lead early (for example, on quota exhaustion, manual takeover, or a Lead that
  sent `worker_done` while children still hold open pull requests) while any
  open, held, or parked child Executor worktree still nests underneath it,
  reparent every remaining child worktree under the Captain before removing
  the Lead's worktree:

  ```sh
  orca worktree set --worktree <child-worktree> \
    --parent-worktree <captain-worktree>
  ```

  Read `<captain-worktree>` from
  `orca worktree current --environment local --json`. If a child lives on a
  paired server, add `--environment <server>` and
  `--parent-environment local`.
- **Lead teardown sequence.** Run these four steps in order:
  1. Stop the Lead if live
     (`orca orchestration worker-stop --dispatch <dispatch_id>`), then release
     it (`orca orchestration worker-release --dispatch <dispatch_id>`).
  2. Confirm zero remaining child worktrees nest underneath the Lead
     (`orca worktree list --json`), reparenting any open, held, or parked
     children under the Captain first if retiring before all children clear.
  3. Verify the Lead owns no open pull request of its own and its checkout is
     clean (`git -C <lead-worktree-path> status --porcelain` empty, using the
     Lead's path from `orca worktree list --json`); if dirty or an open pull
     request remains, keep the worktree and `leads/<name>.md` intact, surface
     it in catch-up, and stop here. Otherwise remove its top-level coordination
     worktree with `orca worktree rm --worktree <lead> --delete-branch`.
  4. Only after step 3 removes the worktree, delete `leads/<name>.md` and
     record the retirement in `state.md`'s `## Unread Autonomous Calls`.
