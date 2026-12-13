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
  the named model appears in no row. When it is unusable or exhausted, the leaf
  waits as below.

## Picking a choice

Walk the row in `choice` order and start the worker on the first choice that is
usable, not conserved, and not exhausted. Pass its agent as `--agent`,
`model_id` as `--model`, and `effort` as `--effort`, and name all three in the
brief.

- **Usable.** The provider's agent is listed by `orca agent installed --json`
  on the dispatch host (add `--environment <server>` for a paired server).
  Anthropic runs on `claude`, OpenAI on `codex`, Google on `antigravity`, and
  xAI on `grok`.
- **Exhausted.** Once per wake, before its first worker start, run
  `orca account list --json` on the Captain's machine and read only
  `.result.rateLimits.<agent>` for each choice's agent. A choice is exhausted
  when its provider's `session`, `weekly`, or `monthly` window shows
  `usedPercent` at 95 or more, or, for a Claude Fable model, when
  `fableWeekly` does. An exhausted Fable model steps down the row like any
  other choice, with no other model put in its place.
- **No reading counts as available:** a `null` entry, a `status` other than
  `ok`, a missing window, a failed command, and any start on a paired server,
  whose quota this machine cannot read.
- **Conserved.** A provider named by an open `Routing override` in `state.md`
  counts as exhausted.

## Retries after a limit

A running worker keeps its model. When a worker's `worker_done`, exit, or
failed start says it hit a usage or rate limit, retry it through wake step 4's
`--retry-of` path on the next choice after the one that stopped, picked as
above. Pass that choice's `--agent`, `--model`, and `--effort` and the worker's
own `--worktree` or `--on`: `--retry-of` does not inherit placement, and
without new flags it carries the old model over.

## When a whole row is out

When no choice in a role's row can be picked, only that role's leaves wait;
every other role keeps dispatching. Post one `Decision` for the role under the
one-channel rule, naming the role and the earliest `resetsAt` among its
exhausted choices in the operator's local time, or saying that no choice's
agent is installed. Ask whether to wait or change routing for those leaves.
Reread quota each wake. Like every wait on the operator, it keeps no timer
running. With nothing else in flight, an answer or other message wakes the
Captain. Once a choice is available, start eligible leaves and retire the
question under the one-channel rule without another notice.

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
  to a reset. The override clears at its expiry or when the operator lifts it.

Briefs name no model for the review skills `lfg` runs, such as `ce-doc-review`
and `ce-code-review`; Compound Engineering picks its own review models.
