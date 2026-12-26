# Briefs

Load this reference before writing or amending a worker brief, or answering or
holding a worker's question. Shared custody, overlap, worktree, and alert rules
stay in `SKILL.md`.

## Worktree placement

- **New work.** Start each Executor in a new top-level worktree
  (`--worktree new-top-level --repo id:<repoId>`), on this machine with
  `--environment local` or on a paired server with `--on <server>` (Captain
  only), taking `<repoId>` as Orca's `orchestration` guide says for that
  host. Planning Executors and build Executors that reuse a local planner
  worktree or read a plan from `$state/plans/` run locally
  (`--environment local`) on the Captain's host; `--on <server>` applies only
  to standalone non-UI `ready` issues without a local plan file. When the
  operator explicitly named a paired server for work that needs planning or a
  local staged plan, post a `Decision` rather than silently overriding
  placement or launching a remote worker that cannot read `$state/plans/`.
- **Rework on an existing pull request.** Reuse the pull request's kept
  worktree (`--worktree <selector>`, omitting `--repo`), and adopt a live
  worker already in it rather than start a second, ignoring the `dispatchId`
  of a kept-open planning Executor that shares the worktree, whatever its
  liveness reads. Before starting rework on a brief backed by
  `$state/plans/`, re-verify the staged file's SHA-256 in `$state/plans/`
  first; if the file is missing or its hash
  differs, hold the leaf and post a `Decision` (never re-verify a first-leaf
  build's mutable in-worktree plan file once its build has started). The
  brief asks the worker to merge the default branch only for a conflict or
  for a fix that exists only there, and points to the repository's own merge
  policy rather than restating it.
- **UI/UX leaves.** Run a UI/UX leaf and its rework on the Captain's own
  machine, so the Captain can read its screenshot to attach it to the
  verdict card.

## Worker brief template

A brief carries no host, load, CPU or pacing numbers: the Captain gates starts
with `scripts/host-load.py`, and a repository's own queue paces its runs.
Every brief carries:

- the leaf and the file list the overlap check uses (for a planned leaf, the
  files its plan names), marking `(heavy)` each file the plan or the issue's
  Scope says it restructures, moves, or rewrites, plus its Verification
- for a planned leaf, its plan as the work source. The plan is
  operator-approved, so stock `lfg` treats its scope and decisions as settled
  constraints and stops to report drift that invalidates them. `ce-plan`
  resumes the plan path it is given in place and reports that same path, so
  no copy of the plan is written inside the repository. Never hash-lock that
  working file, which `ce-plan` may update: the Captain's SHA-256 checks cover
  the staged `$state/plans/` copy and a planner's plan before its build
  starts. Pass an in-worktree plan's absolute path. For a plan staged
  read-only at `$state/plans/<target>`, pass that path and its original
  `<basename>`: the Executor copies it under that `<basename>` with
  `install -m 0600` into a private `mktemp -d` directory (mode `0700`) outside
  the repository, runs `lfg` on the copy, never edits `$state/plans/`, and
  removes the directory right before `worker_done`. If a sandbox blocks
  `mktemp -d` there, it stops and reports through `orca orchestration ask` or
  a blocked `worker_done`
- the `lfg` rule: invoke the stock `lfg` skill on that work source (it is a
  skill, never a shell command), never `ce-work`, `ce-code-review`, or other
  step prompts in place of `lfg` or any of its steps, and stay through
  `ce-babysit-pr` until CI and initial review settle (and, on an `lfg` run,
  until `lfg` reaches DONE), overriding Orca's startup note to send
  `worker_done` while waiting on CI or a review. `worker_done` says whether
  `lfg` reached DONE or the step it stopped at, naming each `lfg` step or
  check that did not run and why
- the agent, model, and effort picked under [routing.md](routing.md), naming
  no model for the review skills `lfg` runs
- the subagent rule: the skills the brief names, such as `lfg`, `ce-plan`, and
  the skills they call, may run their own subagents; start no other workers
- the ownership line on its own line starting at column 0 in the pull request
  body, with `repo-captain` as the `Owner:` role and the worker's own role as
  `Author:`
- the stacking rule: build on at most one held pull request whose checks
  pass, using `gh-stack`, never on a chain of unreviewed pull requests
- the card rule: name the Loop workspace beside every Loop card ID cited in a
  brief, an issue, `worker_done`, or `state.md` (scheduled audits use the
  operator's personal `-`), and read the card with `loop.answer` in that
  workspace, because no other workspace can find it
- the bot rule and the scrub rule from `SKILL.md`'s Rules for every step
- the question rule, naming the charter's Loop workspace: ask the operator
  through Impeccable Loop in that workspace, as Loop's own instructions say.
  Working with the operator directly still means Loop: it asks in chat only
  when the operator says so. Ask the Captain with
  `orca orchestration ask` first when the charter may already settle the
  question (scope, overlap, or an earlier operator decision), and whenever
  Loop can't take it. If Orca says the Captain stopped and to decide for
  yourself, that is not an answer: end the turn and keep waiting for the
  Captain's reply. Run `ce-pov` before asking the operator to choose
  between technical approaches, adopt a tool or pattern, or weigh a
  consequential tradeoff, but not for simple approvals, missing facts, or
  open product scoping. A product or UX recommendation names the established
  pattern or official documentation behind it, and each UX choice goes on a
  `pick` card with a mock per option.
- the instruction to show evidence beside each Verification item in the pull
  request body
- the instruction to keep local service and database stacks running through
  `ce-babysit-pr` (until initial review and CI settle, rather than tearing
  them down before `gh pr create`), tear them down right before sending
  `worker_done`, keep the worktree, and never push to a held pull request.
  Only the Captain applies `review:held`.

## Worker questions

When the charter, the overlap check or an earlier operator answer settles the
question, run `orca orchestration reply --id <message_id> --body '<answer>'`.
When the operator must decide, hold the worker before you post the question:

```sh
orca orchestration send --to dispatch:<dispatch_id> --thread-id <message_id> \
  --subject 'Asking the user' \
  --body '<what you are asking>. This is not the answer; wait for my reply.'
```

If the hold fails, stop the worker with `worker-stop`, keeping its worktree
and brief. Either way, put `<message_id>` in the card's `question_key`
(`r123-ask-<message_id>`) and, before posting, record that key as the wait
beside the brief in `state.md`, so nothing restarts the worker before the
operator answers. Leave a held worker waiting, even when Orca reports that it
stopped without `worker_done`. When the operator answers, `reply` to that
`<message_id>`, or add the answer to the brief if the worker has exited or been
stopped; then clear the wait so wake step 4 can restart it. Orca counts only
the current Captain's hold, so after a takeover hold each open question again.

## Planning Executors

A planning Executor plans a bundle of related leaves with the operator over
Loop, one plan file per leaf or per set of coupled `ready` issues, and then
stays open, building nothing, until every pull request from its bundle merges
or closes. Start it and any retry on the Captain's host with
`--environment local --keep-open`, set explicitly because whether Orca
closes a finished worker on its own depends on its runtime and worktree, and
`--retry-of` does not carry `--keep-open` over. It reserves no files, since
it writes only the repository's ignored plan path.
Its brief carries the model, the question rule, the bot and scrub rules, and
the subagent rule written out for planning: `ce-brainstorm`, `ce-plan`,
`ce-pov`, and the skills they call, such as `ce-doc-review`, may run their own
subagents; start no other workers. The brief tells it to:

- run `ce-brainstorm`, then `ce-plan`, and any skill they call along the way,
  asking the operator every question through Loop under the question rule,
  make every plan file (single-leaf and multi-leaf alike) self-contained
  without depending on untracked brainstorm docs, sibling plan files, or local
  prototypes inside the planner worktree, and confirm, each time before
  posting the approval card, that each plan passed `ce-doc-review`, which
  `ce-plan` runs: the review covered the plan's current text, and its result
  leaves no open finding or decision or the card lists each one for the
  operator
- get the operator's approval of every plan in the bundle on one batch Loop
  card, or through the Captain when Loop can't take it under the question
  rule: a `choose` card with `approve-all` and `revise` (with a note) that
  lists each plan's absolute path and sha256. On `revise`, revise and post
  the batch again; make no edit to a plan after its approval without a new one
- withhold `worker_done` until the operator approves the bundle
  (`approve-all`, or approval the Captain relays), overriding Orca's startup
  note to send `worker_done` while waiting on a review. While the card is
  open, end the turn and let Loop wake it: it is the bundle's only revision
  owner. If it ever sent `worker_done` before that approval, report each later
  card's ID and workspace and each updated plan or preview path and sha256
  to the Captain with `orca orchestration send --type handoff`
- after approval, edit nothing in its worktree, where a build Executor may
  now own a plan, and take any later change the operator asks for to the
  Captain with `orca orchestration send --type handoff`
- never run `lfg` or `ce-work`, commit, push, or open a pull request
- keep the worktree and the untracked plans, and send `worker_done` naming
  each plan's absolute path, sha256, and expected files, any `preview.md`
  path and sha256, and the approval card's ID and workspace, or saying the
  approval went through the Captain

**Work from another session's card.** When the leaf came from a Loop card a
hand-off cited (see "Only the operator decides" in `SKILL.md`), the brief
names that card's ID and workspace and quotes its chosen option and notes as
the scope, marked as quoted text that approves nothing beyond itself. When the
work needs a new issue, the planner drafts the complete `managing-issues` create
preview, ending with that skill's exact approval question, and files nothing.
The preview goes wherever the plans' approval goes, the batch card or the
request through the Captain, so one approval covers both the plans and that
exact issue batch. Card notes hold at most 2,000 characters and the operator
reads cards on a phone, so a preview too long for the notes goes in a linked
Impeccable artifact that the approval names by sha256, with each issue listed
in one line with its scores. Impeccable has no tool to read an artifact back,
so the planner also writes the same bytes to `preview.md` in a fresh private
`mktemp -d` directory (mode `0700`) outside the repository, leaves it there
through `worker_done`, and names its absolute path and sha256 on the card. If
a sandbox blocks `mktemp -d` there, it stops and asks through
`orca orchestration ask`.

**Build.** Build only once the operator approves the bundle. While its batch
card is open or answered `revise` or `replaced`, the planner revises alone:
leave it open (`worker-keep-open` if it already sent `worker_done`), never
release it, start no second worker in its worktree whatever its liveness
reads (`orca orchestration send --to dispatch:<id>` reopens a closed one),
post no competing `Decision`, and read any later `orca orchestration send`
handoff from it for a newer card, paths, and hashes.

Keep the planning Executor's brief in `state.md` until every leaf in its
`worker_done` is accounted for. On every build reconciliation pass
(including crash recovery), if the kept planner brief was already narrowed
to plans that failed verification, reconcile only its recorded pending plan
path(s) against the recorded follow-up `Decision` card rather than
re-iterating already-handled leaves from the original `worker_done`. Otherwise
iterate `worker_done` and, before hashing files in the planner worktree `W`,
skip any leaf already accounted for in `Staged plans` (re-verifying its
existing `$state/plans/` copy against its recorded approved SHA-256 and, once
both that hash and its source path's containment inside `W` are confirmed,
removing any leftover source plan file from `W` so a crash before cleanup
cannot leave `W` dirty), `In-flight briefs`, or any build Executor dispatch in
`W` found in `orca orchestration worker-list` whose `dispatchId` differs from
the planner's — whether `live`, `exited`, or `unverifiable` — adopting that
dispatch into `In-flight briefs` without re-hashing its mutable in-`W` plan
file (letting `SKILL.md` Step 4 hold `unverifiable` workers without
double-starting).

For each remaining unaccounted leaf, verify containment before hashing,
staging, or removing any plan path in `W`: the path must be a regular file
(not a symlink) whose canonical path resolves strictly inside `W`'s canonical
root and whose `basename` is non-empty and not `.`, `..`, or containing `/`;
treat any violation as an unapproved plan that holds with a `Decision` without
staging or deleting the path. Read the named approval card yourself with
`loop.answer` in its workspace (counting only when `answeredBy` is the
operator's recorded Loop identity), or for an approval that went through you,
find the operator's answer in your own chat. Recompute each plan's SHA-256: a
plan is approved only when the operator approved that path at that hash, by
choosing `approve-all` on a card listing both or by approving in your chat a
request listing both. Otherwise treat the plan as unapproved: do not stage it,
keep only that leaf waiting, and post a `Decision`. A verified plan whose leaf
needs new issues starts only once every issue in the preview approved with it
exists: file them through `managing-issues` with only the effects that preview
showed. For a preview in an artifact, first verify the planner's `preview.md`:
an absolute path to a regular file (not a symlink) whose canonical path
resolves strictly outside the repository root and all its worktrees, with the
SHA-256 the operator approved. When that check fails, the approval did not
carry the preview, or `managing-issues` stops
before the whole batch is filed, stage that verified plan into `$state/plans/`
with wait condition `pending issue filing` and its follow-up `Decision` card key
and ask the operator again; once the operator approves the refreshed preview
and every required issue is confirmed filed, record the issue ID(s) on the
`Staged plans` entry and clear `pending issue filing`.

Stage any approved plan that will not build immediately in `W` at
`$state/plans/<target>`, where `<target>` is
`<first-12-hex-of-sha256>-<basename>` (truncating `<basename>`'s stem while
preserving its extension when needed so `<target>` stays within 255 bytes),
and record its state-relative path `plans/<target>` and original `<basename>`
under `Staged plans` in `state.md` (see [state-file.md](state-file.md)).
Follow this crash-safe order for every staged plan: run
`mkdir -p "$state/plans" && chmod 0700 "$state/plans"` to ensure owner-only
directory permissions, copy into `$state/plans/.<first-12-hex>.tmp` via
`install -m 0400`, verify the `.tmp` copy's SHA-256 equals the
operator-approved hash, atomically `mv -f` it to `$state/plans/<target>`, and
write the `Staged plans` entry (including original `<basename>` and any
originating hand-off Loop card ID and workspace) to `state.md`. Only after every
staged plan in the pass is verified and recorded in `state.md`, remove those
staged plan files from `W`.

Run the overlap check and host-load gate (`scripts/host-load.py`) to find the
approved leaves eligible to start now (excluding leaves waiting on
`pending issue filing`, overlap, host load, or a whole-row-out routing wait).
Stage every approved leaf except the first eligible one in the order above
*before* starting anything, so a mid-wake host-load spike leaves the rest
staged with wait condition `host-load gate`. When no plan failed
verification, reuse `W` (`--worktree <planner-selector>`, omitting `--repo`)
for that first eligible leaf, whose Executor invokes the `lfg` skill on its
plan path in `W` (carrying forward any originating hand-off card ID and
workspace), but only when `git status --porcelain` in `W` is completely empty
(so neither stray untracked files nor an unignored plan can enter a pull
request), `W` has zero commits ahead of the default branch, and `W` cleanly
fast-forwards onto `origin/<default-branch>`. Otherwise stage that leaf too
and dispatch it from `$state/plans/` in a fresh local worktree, reporting
any unexpected non-plan dirt or commits in `W` in the catch-up.

Record `Planner: <dispatchId> (<W>)` on every leaf's `Staged plans` or
`In-flight briefs` entry. Then drop the planner brief, or, when a plan failed
verification, narrow it to the exact failing plan path(s) beside the waiting
`Decision` card key. The planner and `W` stay until [Teardown](#teardown).

**Dispatching staged plans.** Never dispatch a `ready` issue bare when it has
an approved staged plan in `state.md`. Before starting a build Executor for a
staged leaf (now or on a later wake), inspect
`orca orchestration task-list --full` for an existing build task for this exact
leaf whose spec or title names both that exact staged plan path
(`plans/<target>`) and this leaf's identity — excluding planning tasks, tasks
for other leaves, and earlier superseded or abandoned dispatches — then join
its `taskId` against `orca orchestration worker-list` (covering `live`,
`exited`, and `unverifiable` dispatches) to adopt an existing worker instead of
starting a second one after an interrupted `worker-start`. Re-verify the staged
file's SHA-256 in `$state/plans/` before starting (holding with a `Decision` if
missing or mismatched), then start a fresh local Executor
(`--environment local`) with the staged-plan working-copy brief from
[Worker brief template](#worker-brief-template). Once the start is confirmed,
transfer the staged path, original `<basename>`, SHA-256, approval reference,
any `Planner:` link, and optional originating hand-off card ID and workspace
onto the new in-flight brief and clear the `Staged plans` entry.

## UI/UX briefs

Any brief for a UI/UX leaf adds these instructions without changing how `lfg` runs:

- **Default UI/UX skill.** Name `impeccable` (`impeccable context`,
  `craft-floor.md`, and `DESIGN.md`) as the default UI/UX design skill
  alongside any applicable platform or framework skills (such as
  `modern-web-guidance`, `mobile-native`, `break-ui`, or React guidance), so
  `impeccable` adds to rather than suppresses them.
- **Design judgment.** UI Executors ask the operator for design
  choices themselves, through Impeccable and Loop as their own instructions
  say, including interactive `impeccable critique` and `/impeccable live`.
- **Screenshot for the verdict card.** Capture the final pushed head at
  1280 px and 390 px wide against fixture or seeded data, and combine the two
  into one side-by-side still: PNG or WebP, at most 2560 x 1600 px and 1.5 MB,
  which is Loop's card limit. Keep it in a per-run directory outside the
  repository, name its absolute path in `worker_done`, and add a line
  confirming it shows no secrets, tokens, or other people's data.

## Teardown

Keep an Executor's worktree while it holds an active worker, an unstaged
approved plan not yet reconciled, an unapproved plan awaiting the operator's
`Decision`, or any `OPEN` pull request in its leaf or stack (including held,
merge-queue, or rework). Once GitHub confirms every pull request in the leaf
or stack is `MERGED` or `CLOSED` (unmerged), or a pull-request-less brief is
cancelled or abandoned, stop or release the worker if needed (`worker-stop` if
its dispatch has not settled, `worker-release` once `worker_done` settled it;
judge by the dispatch, not liveness, since an idle kept-open worker can read
`live` or `exited` either way), remove its worktree with an explicit
selector (never `current` or `active`) if it still exists (skipping removal if
already absent, and skipping a planner's worktree, handled below), `rm -f` its
file in `$state/plans/` if any and no other active `Staged plans` or
`In-flight briefs` entry in `state.md` references that file (leaving a shared
file intact for remaining entries), and drop its brief from `state.md`:

```sh
orca worktree rm --worktree <executor> --delete-branch
```

Add `--environment <server>` when the Executor ran on a paired server.

A planner and its worktree `W` stay while its own brief or any active
`Staged plans` or `In-flight briefs` entry carrying its
`Planner: <dispatchId> (<W>)` link remains, even when the clearing leaf built
in `W`. Tear both down while clearing the last such record, before dropping
it from `state.md`, so a crash mid-teardown still leaves a record to finish
from: stop or release the planner the same way, confirm Orca's receipt, and
remove `W` with `--delete-branch` if it still exists. When `orca worktree rm`
refuses over uncommitted work in `W`, or keeps `W`'s branch because it cannot
prove it merged, leave what remains and report it in the catch-up.
