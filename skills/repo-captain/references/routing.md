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

- Planning and build Executors take `Executor`.
- UI/UX leaves take `Design/taste`.
- Leaves whose deliverable is prose for people, such as documentation, posts,
  or messages, take `Writing`.
- `Captain` guides whoever starts the Captain session; dispatch nothing from it.
- A model the operator names for one leaf goes in that leaf's brief and is the
  leaf's whole row, at the effort they gave or else the one the rows give that
  model. When it is unusable or exhausted, the leaf waits as below.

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
conserved; a use override puts that model first in the role's row, at the
effort the operator gave or else the row's.

- **Lasting** words, such as "run Executors on Opus first", have no expiry.
  The override clears when the operator lifts it. Name it in the next
  catch-up.
- **Temporary** words, such as "conserve Claude until Monday" or "use Astra
  for design until 18:00", carry an absolute expiry: the date, time, and zone
  the words resolve to, or the provider's `resetsAt` when the operator ties it
  to a reset. The override clears at its expiry or when the operator lifts it.

Briefs name no model for the review skills `lfg` runs, such as `ce-doc-review`
and `ce-code-review`; Compound Engineering picks its own review models.
