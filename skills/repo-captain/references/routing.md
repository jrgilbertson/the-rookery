# Routing

Load this reference before every worker start, retry, and rework start, and
whenever the operator says anything about models or quota. It decides which
agent, model, and effort each worker runs on.

## Rows

Each role has a row in [../assets/recommendations.csv](../assets/recommendations.csv),
which holds ROUTING.md's rows and needs no network or other repository: one
choice per provider, ranked by the `choice` column, each naming a `provider`,
a `model_id`, and an `effort`.

## Which row a leaf takes

- Planning Executors take `Captain` (reusing the unrationed, low-hallucination
  row while keeping planning workers separate from the Captain session).
- UI/UX leaves and their rework take `Design/taste`.
- Leaves whose deliverable is prose for people, such as documentation, posts,
  or messages, and their rework take `Writing`.
- All other coding build and rework Executors take `Executor (routine)` only
  when **all** of the following hold, or when the rework is a mechanical rebase
  or a CI-only `ce-babysit-pr` amendment on a routine pull request:
  1. Routine under [review-contract.md](review-contract.md) (`V × U < 3` and
     does not touch a sensitive kind), with both `V` and `U` known.
  2. No file in the leaf's `Files:` list is marked `(heavy)`.
  3. Single pull request (not a multi-PR stack).
  4. Neither an active quality bounce on the brief nor an active
     `request changes` rework record.
- Every other coding build or rework Executor — including held leaves
  (`V × U >= 3` or touching a sensitive kind), `(heavy)` file rewrites,
  multi-PR stacks, unestimated or unknown-score leaves, quality-bounce rework,
  and operator `request changes` rework — takes `Executor (hard)`.
- `Captain` also guides whoever starts the Captain session itself.
- A model the operator names for one leaf goes in that leaf's brief and is the
  leaf's whole row, at the effort they gave, or else that model's effort in the
  row the leaf would otherwise take, or its highest effort listed across the
  rows when the model is not in that row, or omit `--effort` (agent default) if
  the named model appears in no row. When it is unusable, conserved, or hits a
  usage or rate limit, only that leaf waits under
  [When a whole row is out](#when-a-whole-row-is-out); other leaves in the same
  role keep dispatching.

## Picking a choice

Walk the row in `choice` order and start the worker on the first choice that is
usable and not conserved. Do not run `orca account list --json` or gate starts
on reported usage percentages, so Orca account auto-rotation and provider
extra-usage credits run to completion before stepping down. Pass the picked
choice's agent as `--agent`, `model_id` as `--model`, and `effort` as
`--effort`, and name all three in the brief.

- **Usable.** The provider's agent is listed by `orca agent installed --json`
  on the dispatch host (add `--environment <server>` for a paired server).
  Anthropic runs on `claude`, OpenAI on `codex`, Google on `antigravity`, and
  xAI on `grok`.
- **Conserved.** Skip any choice whose provider is named by an open conserve
  `Routing override` in `state.md`.

## Retries after a limit

A running worker keeps its model. Step down a row only when a worker's
`worker_done`, exit, or failed start actually reports a usage or rate limit:
walk past the choice that stopped to the next usable, non-conserved choice in
that leaf's effective row.

- **Next choice exists.** If the retry chain is not `circuit_broken`, retry the
  worker through wake step 4's `--retry-of` path on that next choice, passing
  the new `--agent`, `--model`, and `--effort` together with the worker's own
  `--worktree` or `--on` (`--retry-of` does not inherit placement, and without
  new flags it carries the old model over). If the chain is already
  `circuit_broken`, report it per `SKILL.md` step 4 without autonomously
  retrying or starting a fresh replacement worker, and do not hold the role on
  that chain's account.
- **No usable, non-conserved choice remains.** Fall through to
  [When a whole row is out](#when-a-whole-row-is-out), even if that final
  choice's limit failure tripped `circuit_broken` (keeping autonomous retries
  stopped). A `circuit_broken` chain from a non-limit failure or a mid-row
  failure is reported per step 4 without holding the role.
- **Zero cooldown state.** Write no per-provider cooldown or exhaustion record
  to `state.md`. While no whole-row-out `Decision` card is open for the role,
  unrelated new leaves still start at the first usable, non-conserved choice in
  their row. Intentional skips belong to an explicit operator
  `conserve <provider> until reset` override under
  [Operator words](#operator-words).
- **Resuming after a cleared limit-retry hold.** Once an operator's card answer
  or targeted chat routing words clear a limit-retry whole-row-out hold, resume
  every held exited leaf awaiting a limit retry in that role (or that
  single-model leaf) from the top of its effective row under
  [Picking a choice](#picking-a-choice): use `--retry-of` (with the picked
  choice's flags and the worker's placement) for unbroken chains, and Orca's
  user-directed same-Task recovery (`task-update --status ready` plus
  `worker-start` without `--retry-of`, per `orca skills get orchestration`) for
  any chain that hit `circuit_broken` on the last choice's limit. If
  `scripts/host-load.py` holds a cleared recovery start, record the
  `host-load gate` wait on that leaf's existing in-flight brief in `state.md`
  (keeping the wake timer running under `SKILL.md`) and run the authorized
  recovery once host load clears rather than re-reporting the cleared
  `circuit_broken` chain.

## When a whole row is out

A whole row is out in two cases:

- **Pick-time hold:** no choice in the row is usable and non-conserved when
  picking a choice.
- **Limit-retry hold:** a leaf's limit retry runs past the last usable,
  non-conserved choice in its effective row (including when that final choice's
  limit failure tripped `circuit_broken`).

Only that role's leaves wait — or only that single leaf for an operator-named
single-model row. Every other role and leaf keeps dispatching. Post one
`Decision` card under the one-channel rule naming the role (or single-model
leaf) and stating in the card text whether it opened from a **pick-time hold**
or a **limit-retry hold**, so any wake after restart or compaction applies the
right clear rule without extra `state.md` fields. While a role's card is open,
keep any concurrent leaf that runs past the last choice on a limit under one
open card: if the open card is already a **limit-retry hold**, leave it in
place instead of opening a second card; if it is a **pick-time hold**, replace
it with a **limit-retry hold** card under the one-channel rule so later wakes
do not auto-retire the hold.

- **Best-effort reset time.** When no choice's agent is installed, say so and
  skip `orca account list --json`. Otherwise, when choices hit limits or are
  conserved, run `orca account list --json` once on demand and best-effort on
  the Captain's machine, reading only `.result.rateLimits.<agent>` for the
  affected agents. Report the earliest `resetsAt` in the operator's local time
  (preferring windows reporting a hit limit when present). Treat a failed
  command, a `null` entry, a `status` other than `ok`, a missing window or
  `resetsAt`, or a paired-server dispatch as unreadable, and note on the card
  that the reset time could not be read rather than blocking.
- **Card wait wording.** On a limit-retry card, state explicitly that leaving
  the card open keeps the role or leaf paused indefinitely (never auto-resuming
  at `resetsAt`) until the operator answers the card or messages chat to retry
  or set a `Routing override`. On a pick-time card, state that leaving the card
  open waits until a choice becomes usable and non-conserved on a later wake
  (with no wake timer running) or until the operator answers to change routing.
- **While the card stays open.** Hold eligible starts for that role (or
  single-model leaf). Do not poll account limits each wake, and keep no wake
  timer running for this wait; with nothing else in flight, a Loop answer wakes
  the Captain where the harness offers native Loop wake, and otherwise the next
  chat message or restart does (note on the card to message chat when native
  Loop wake is unavailable).
- **Clearing the hold.**
  - A **pick-time hold** auto-resumes once a choice becomes usable and
    non-conserved again (for example, an agent is installed or a temporary
    conserve override expires): start eligible leaves and retire the open
    `Decision` card under the one-channel rule without another notice.
  - A **limit-retry hold** clears only when the operator answers the card or
    sends chat words that direct a retry or change routing for that affected
    role or leaf. Apply any override, retire the open card under the
    one-channel rule without another notice if cleared from chat, resume every
    held exited leaf from the top of its effective row under
    [Retries after a limit](#retries-after-a-limit), and start eligible held
    starts.

## Operator words

`charter.md` holds no model or quota rule; routing words become a
`Routing override` in `state.md`. A conserve override marks the provider
conserved; a use override puts that model first in the target row(s), at the
effort the operator gave, or else that model's effort in the target row, or its
highest effort listed across the rows when the model is not in that row, or
omit `--effort` (agent default) if the named model appears in no row.

An unqualified override naming "Executors" applies to `Executor (hard)` and
`Executor (routine)` only, leaving planning Executors on `Captain` unless the
operator names planning or `Captain`. Naming "hard" or "routine" targets only
that row.

- **Lasting** words, such as "run Executors on Opus first" or "run hard
  Executors on Neon first", have no expiry. The override clears when the
  operator lifts it. Name it in the next catch-up.
- **Temporary** words, such as "conserve Claude until Monday" or "use Astra
  for design until 18:00", carry an absolute expiry: the date, time, and zone
  the words resolve to, or the provider's `resetsAt` when the operator ties it
  to a reset. To resolve a reset-tied override, run `orca account list --json`
  on demand and best-effort on the Captain's machine and read only
  `.result.rateLimits.<agent>` (treating a failed command, `null` entry,
  `status` other than `ok`, missing window or `resetsAt`, or paired-server
  dispatch as unreadable). When `resetsAt` cannot be read, record the override
  without an expiry (active until lifted) and tell the operator that the reset
  time could not be read. The override clears at its expiry or when the
  operator lifts it.

Briefs name no model for the review skills `lfg` runs, such as `ce-doc-review`
and `ce-code-review`; Compound Engineering picks its own review models.
