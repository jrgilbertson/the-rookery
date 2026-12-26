# The state file

Keep only active work that Loop, GitHub, the tracker and Orca cannot supply,
with no history or local inbox. At wake step 4 delete each record whose clear
condition is met. After each wave or when `state.md` passes about 120 lines,
rewrite it from live facts and the surviving records.

## Records and when each clears

- **Holder line** (the Captain session's Orca session ID): persistent;
  overwritten only on Captain takeover.
- **Staged plans**, each holding an approved plan waiting to start a build:
  its state-relative path `plans/<target>` (`<first-12-hex>-<basename>`,
  stem-truncated preserving extension if needed to stay within 255 bytes),
  original `<basename>`, full verified SHA-256, approval reference (Loop card
  ID and workspace, or chat approval date), optional originating hand-off Loop
  card ID and workspace (distinct from the plan approval reference and counting
  as active work so a re-cited hand-off card starts nothing), linked tracker
  issue ID(s), expected files marking `(heavy)`, merge-order prerequisite if
  any, wait condition (plus its follow-up `Decision` card key when waiting
  on `pending issue filing`), and `Planner: <dispatchId> (<worktree>)` when a
  planning Executor wrote the plan. Cleared once a confirmed build Executor
  start transfers the staged path, original `<basename>`, SHA-256, approval
  reference, `Planner:` link, and optional originating hand-off card ID and
  workspace onto an in-flight brief, or once the leaf is cancelled or
  abandoned (clear the record first, then `rm -f` its file in `$state/plans/`
  only when no remaining active `Staged plans` or `In-flight briefs` record
  references it).
- **In-flight briefs and amendments**, each recording the worker's branch or
  worktree or Orca dispatch ID, the merge-order prerequisite its pull request
  waits on, if any, the condition a released or held worker waits on, if any,
  the originating hand-off Loop card ID and workspace when the work came from
  a card another session cited, the staged plan path, original `<basename>`,
  verified SHA-256, and approval reference when built from `$state/plans/`, the
  `Planner: <dispatchId> (<worktree>)` link when a planning Executor wrote its
  plan, and a quality bounce, kept across head changes until the pull request
  is held or closed. Before any Step 4 mechanical retry (`--retry-of`),
  bounce, or rework on a brief carrying a staged plan path, re-verify the
  staged file's SHA-256 in `$state/plans/` first; if the file is missing or
  its hash differs, hold the leaf and post a `Decision` (never re-verify a
  first-leaf build's mutable in-worktree plan file once its build has
  started). A build brief clears once
  every pull request in its leaf or stack is `MERGED` or `CLOSED`, or the brief
  is cancelled or abandoned without a pull request, its worktree is removed or
  already absent (a planner's worktree is exempt: the planner's last-close
  teardown removes it), and any staged file in `$state/plans/` it alone
  referenced is removed (leaving a shared file intact when another active
  record still references it). A planning Executor's brief stays until every leaf
  in its `worker_done` is accounted for, or stays recording only the exact
  pending unapproved plan path(s) beside the waiting `Decision` card key while
  an unapproved plan holds the planner worktree. The planner itself stays
  open, and its worktree stays, until neither its own brief nor any active
  record carrying its `Planner:` link remains; the last to clear tears both
  down before it leaves this file.
- **Pre-merge records** (pull request number and judged head SHA, written
  before merging): cleared at once if `gh pr merge` fails or aborts while the
  pull request stays `OPEN` or `CLOSED` unmerged. Otherwise cleared once
  GitHub confirms `MERGED`, any required `Fleet:` receipt is posted, the
  post-merge `review:*` label is set, its issue is updated under `SKILL.md`'s
  Tracker section, and default-branch CI on the merge commit passes, fails and
  opens its Merge-gone-wrong alert, or is confirmed absent. Absence is
  confirmed only when the default branch's workflows have no push trigger and
  the prior default-branch commit also has zero checks, or when a later timer
  wake, or any wake at least 10 minutes after `mergedAt`, still sees zero
  checks on the merge commit; empty check-runs in the merging wake prove
  nothing.
- **Rework records** hold the pull request, the reviewed SHA, the
  originating hold where there is one, and the operator's full private note.
  Pending transcription also holds where the answer came from and the
  expected scrubbed public text. Bind the confirmed verdict comment ID, then
  the confirmed Orca start (see [verdict-cards.md](verdict-cards.md#request-changes)).
  Cleared when superseded, or on a confirmed post-rework or spending hold,
  merge or closure.
- **`Routing override`**: the operator's routing words, under
  [routing.md](routing.md#operator-words): temporary ones with their absolute
  expiry, lasting ones with none. Cleared at that expiry or when the operator
  lifts it.
- **`## Deferred human actions`** holds each blocked human task with the
  prerequisite that makes it doable. Check readiness every wake; clear after
  a confirmed Loop or chat handoff or verified completion.

`$state/plans/` stays active-only alongside `state.md`. Prune leftover
`$state/plans/.*.tmp` files when no staging is running, and prune unreferenced
non-`.tmp` files in `$state/plans/` only after Step 7 has reconciled all
finished planning Executors (when no finished planner brief remains awaiting
build reconciliation).

## Loop sender and key prefix

Both live in `charter.md`. The Loop sender is `Captain <owner>/<repo>` cut to
its first 40 characters (Loop's `from` limit); use it as `from` on every Loop
call. The `question_key` prefix is `r<GitHub repository database ID>-` and
proves repository ownership, not the sender. Each key adds a stable kind,
subject, and triggering event for distinct decisions or recurring incidents
(`r123-verdict-42`, `r123-call-42-bounce`). Each new post gets a new
`request_id`.

## Containment

Before pruning, retrying, pushing, merging or re-enqueuing, look for stops
in active briefs, pre-merge records, earlier alerts (closed ones included)
and the operator's directions in Loop and chat. Keep each incident and its
restriction on the affected records until its alert is confirmed delivered,
even after workers stop or CI recovers. After a restart, finish interrupted
containment and any undelivered alert before ordinary recovery. Check for an
existing revert before opening one. Never invent a judged head to record an
incident, or use an incident as proof of merge authority.

Only the operator's explicit release naming the incident lifts its stop;
dismissal, expiry, green CI and takeover never do. Put lasting directions in
the charter.
