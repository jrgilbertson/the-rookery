# Briefs

Load this reference before writing or amending a worker brief. Shared custody,
overlap, worktree, and alert rules stay in `SKILL.md`.

## Worktree placement

- **New work.** Start each Executor in a new top-level worktree. On the
  Captain's own machine, use
  `orca orchestration worker-start --environment local --worktree new-top-level --repo id:<repoId>`,
  taking `<repoId>` from `orca repo list --json`. On a paired server
  (`--on <server>`, Captain only), use
  `orca orchestration worker-start --on <server> --worktree new-top-level --repo id:<repoId>`,
  taking `<repoId>` from that server's
  `orca project setups --environment <id> --json` row per Orca's
  `orchestration` guide.
- **Rework on an existing pull request.** Reuse the pull request's kept
  worktree selector (`--worktree <selector>`, omitting `--repo`) instead of
  creating a new worktree. Before any start into a kept worktree, including a
  parked build's finish, check `orca orchestration worker-list` for a live
  worker already in that worktree and adopt it rather than start a second one.

## Worker brief template

Every brief carries:

- the leaf and the file list the overlap check uses (for a planned leaf, the
  files its plan names), plus its Verification, or for a planned leaf the
  approved plan's absolute path, run as `lfg <plan path>`
- the `lfg` rule: run stock `lfg` on that work source, never `ce-work`,
  `ce-code-review`, or other step prompts in place of `lfg` or any of its
  steps, and say in `worker_done` whether `lfg` reached DONE or the step it
  stopped at, naming each `lfg` step or check that did not run and why
- the model picked
- the subagent rule: the skills the brief names, such as `lfg`, `ce-plan`, and
  the skills they call, may run their own subagents; start no other workers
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
prerequisite pull request, and tell the Executor to:

- confirm its loaded `lfg` documents `mode:local-only`, and if it does not,
  stop before running anything and say so in `worker_done`
- run `lfg mode:local-only` (with the plan path for a planned leaf), which
  commits on the leaf's own branch and pushes nothing (a migration may be
  written now; the one-migration rule applies when it queues to merge)
- not rebase onto the unmerged prerequisite, recount its ledger, start a
  local database or browser stack, or claim a shared local database or
  browser lock, port, or other shared gate. When an `lfg` step needs one, do
  not start it, and record it as skipped with the reason
  `parked: shared gate, runs at finish`; every step that needs none runs
- keep the worktree and send `worker_done` naming the branch, the
  prerequisite it waits on, whether `lfg` reached DONE or the step it stopped
  at, each skipped step and why, and the unapplied review findings from
  `lfg`'s DONE report

An Executor whose `lfg` has no `mode:local-only` has hit an environment gap,
not an `lfg` stop, so do not rework it. Record a `Human action` to update the
Compound Engineering plugin on that host, and once the prerequisite merges,
start the leaf with plain `lfg` as a leaf that never parked.

**Finish brief.** When the prerequisite merges, release each leaf parked on
it into its kept worktree (`--worktree <selector>`, as for rework), copying
the unapplied review findings from its parked `worker_done` into the brief,
and telling the Executor to:

1. rebase onto a freshly fetched `origin/<default-branch>`
2. update what the prerequisite changed that the leaf must match: ledger or
   violation counts, regenerated files, or migration order
3. run the repository's full verify suite, then every step the parked run
   recorded as `parked: shared gate`, such as `ce-test-browser` for a leaf
   with pages to test
4. ship the leaf's commits with `ce-commit-push-pr`, passing the brief's
   unapplied review findings as pull-request-description context, and keep
   the pull request green with `ce-babysit-pr`, under the rest of the usual
   brief

Its `worker_done` reports each finish step's result, and says `lfg` reached
DONE only when the parked run did and every finish step ran.

If the prerequisite closes unmerged or changes direction, amend or stop the
parked build under `SKILL.md`'s direction-change rule.

**Pace shared gates.** Parked builds exist so heavy gates run once, on the
final base. When several finishes would share a scarce gate, such as a
browser runner, a local database, or a fixed port, release as many as the
repository's own concurrency or verification-queue rule allows, in leverage
order, but never more than the gate itself can run at once, as when a fixed
port runs one. Where the repository states no limit, the gate's capacity is
the limit. Never set a lower cap of your own without the operator's
approval, under `SKILL.md`'s concurrency rule. Release the next only when a
finish frees the gate: its `worker_done`, sent after it tears down its
stacks, not its pull request opening, since stacks run through
`ce-babysit-pr`.

## UI/UX briefs

Any brief for a UI/UX leaf adds these instructions without changing how `lfg` runs:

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
- **Design judgment.** UI Executors ask the operator for design
  choices themselves, through Impeccable and Loop as their own instructions
  say, including interactive `impeccable critique` and `/impeccable live`.

## Teardown

Keep an Executor's worktree while it holds a parked build, an approved plan
awaiting its build, or an `OPEN` pull request (including held, merge-queue,
or rework). Once GitHub confirms the pull request is `MERGED` or `CLOSED`
(unmerged), or a pull-request-less brief is cancelled or abandoned, stop or
release the worker if needed (`worker-stop` if live, `worker-release` if
still held), remove its worktree with an explicit selector (never `current`
or `active`), and drop its brief from `state.md`:

```sh
orca worktree rm --worktree <executor> --delete-branch
```

Add `--environment <server>` when the Executor ran on a paired server.
