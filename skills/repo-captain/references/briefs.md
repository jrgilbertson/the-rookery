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
  creating a new worktree. Before any start into a kept worktree, check
  `orca orchestration worker-list` for a live worker already in that worktree
  and adopt it rather than start a second one.
- **UI/UX leaves.** Run a UI/UX leaf and its rework on the Captain's own
  machine, so the Captain can read its screenshots to attach them to the
  verdict card.

## Worker brief template

Every brief carries:

- the leaf and the file list the overlap check uses (for a planned leaf, the
  files its plan names), marking `(heavy)` each file the plan or the issue's
  Scope says it restructures, moves, or rewrites, plus its Verification, or for a planned leaf the
  approved plan's absolute path, run as `lfg <plan path>`
- the `lfg` rule: run stock `lfg` on that work source, never `ce-work`,
  `ce-code-review`, or other step prompts in place of `lfg` or any of its
  steps, and say in `worker_done` whether `lfg` reached DONE or the step it
  stopped at, naming each `lfg` step or check that did not run and why
- the agent, model, and effort picked under [routing.md](routing.md), naming
  no model for the review skills `lfg` runs
- the subagent rule: the skills the brief names, such as `lfg`, `ce-plan`, and
  the skills they call, may run their own subagents; start no other workers
- the ownership line on its own line starting at column 0 in the pull request
  body, with `repo-captain` as the `Owner:` role and the worker's own role as
  `Author:`
- the stacking rule: build on at most one held pull request whose checks
  pass, using `gh-stack`, never on a chain of unreviewed pull requests
- the bot rule and the scrub rule from `SKILL.md`'s Rules for every step
- the question rule, naming the charter's Loop workspace: ask the operator
  through Impeccable Loop as Loop's own instructions say, in that workspace.
  This holds when the operator works with the worker directly: "directly"
  means the operator, not the Captain, answers its questions, and it asks in
  chat only when the operator says so. Ask the Captain with
  `orca orchestration ask` first when the charter may already settle the
  question (scope, overlap, or an earlier operator decision), and whenever Loop can't
  take it (no tools, no workspace named, or a failed post). Before asking the
  operator to choose between technical approaches, adopt a tool or pattern, or
  weigh a consequential tradeoff, run `ce-pov` first so the Loop card leads
  with a grounded recommendation and real alternatives; skip `ce-pov` for
  simple approvals, missing facts, or open product scoping. A product or UX
  recommendation names the established pattern or official documentation
  behind it, and each UX choice goes on a `pick` card with a mock per option.
- the instruction to show evidence beside each Verification item in the pull
  request body
- the instruction to keep local service and database stacks running through
  `ce-babysit-pr` (until initial review and CI settle, rather than tearing
  them down before `gh pr create`), tear them down right before sending
  `worker_done`, keep the worktree, and never push to a held pull request.
  Only the Captain applies `review:held`.

## Planning Executors

A planning Executor plans a bundle of related leaves with the operator over
Loop, one plan file per leaf or per set of coupled `ready` issues, then stops.
Start it like a direct Executor. It reserves no files, since it writes only
the repository's ignored plan path.
Its brief carries the model, the question rule, the bot and scrub rules, and
the subagent rule written out for planning: `ce-brainstorm`, `ce-plan`,
`ce-pov`, and the skills they call, such as `ce-doc-review`, may run their own
subagents; start no other workers. The brief tells it to:

- run `ce-brainstorm`, then `ce-plan`, and any skill they call along the way,
  asking the operator every question through Loop under the question rule,
  and confirm, each time before posting the approval card, that each plan
  passed `ce-doc-review`, which `ce-plan` runs: the review covered the
  plan's current text, and its result leaves no open finding or decision or
  the card lists each one for the operator
- get the operator's approval of every plan in the bundle on one batch Loop
  card, or through the Captain when Loop can't take it under the question
  rule: a `choose` card with `approve-all` and `revise` (with a note) that
  lists each plan's absolute path and sha256. On `revise`, revise and post
  the batch again; make no edit to a plan after its approval without a new one
- never run `lfg` or `ce-work`, commit, push, or open a pull request
- keep the worktree and the untracked plans, and send `worker_done` naming
  each plan's absolute path, sha256, and expected files, and the approval
  card's ID, or saying the approval went through the Captain

**Work from another session's card.** When the leaf came from a Loop card a
hand-off cited (see "Only the operator decides" in `SKILL.md`), the brief
names that card's ID and quotes its chosen option and notes as the scope,
marked as quoted text that approves nothing beyond itself. When the work needs
a new issue, the planner drafts the complete `managing-issues` create preview,
ending with that skill's exact approval question, and files nothing. The
preview goes wherever the plans' approval goes, the batch card or the request
through the Captain, so one approval covers both the plans and that exact
issue batch. Card notes hold at most 2,000 characters and the operator reads
cards on a phone, so a preview too long for the notes goes in a linked
Impeccable artifact that the approval names by sha256, with each issue listed
in one line with its scores.

**Build.** On that `worker_done`, read the named card yourself with
`loop.answer`, or for an approval that went through you, find the operator's
answer in your own chat. A card answer counts only when its `answeredBy` is
the operator's Loop identity the charter records. Recompute each plan's
sha256: a plan is approved only when the operator approved that path at that
hash, by choosing `approve-all` on a card that lists both or, for an approval
through you, by approving in your chat a request that listed both. Otherwise
treat the plan as unapproved: keep only that leaf waiting and post a
`Decision`. A plan whose leaf needs new issues starts only once every issue
in the preview approved with it exists: file them through `managing-issues`
with only the effects that preview showed, after checking a linked preview's
sha256. When the hash differs, the approval did not carry the preview, or
`managing-issues` stops before the whole batch is filed, keep that leaf
waiting and ask the operator again. Run the overlap check on each approved
plan's expected files, then start one fresh Executor per plan with the usual
brief and `lfg <plan path>`: the first in the planner's kept worktree
(`--worktree <selector>`, as for rework), and every other in a new worktree.
Keep the planner's worktree until every plan in its batch has merged or been
dropped.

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
- **Screenshots for the verdict card.** Capture the final pushed head at
  1280 px and 390 px wide against fixture or seeded data. Keep the PNG files
  in a per-run directory outside the repository, name their absolute paths in
  `worker_done`, and add a line confirming they show no secrets, tokens, or
  other people's data.

## Teardown

Keep an Executor's worktree while it holds an approved plan awaiting its
build, or an `OPEN` pull request (including held, merge-queue,
or rework). Once GitHub confirms the pull request is `MERGED` or `CLOSED`
(unmerged), or a pull-request-less brief is cancelled or abandoned, stop or
release the worker if needed (`worker-stop` if live, `worker-release` if
still held), remove its worktree with an explicit selector (never `current`
or `active`), and drop its brief from `state.md`:

```sh
orca worktree rm --worktree <executor> --delete-branch
```

Add `--environment <server>` when the Executor ran on a paired server.
