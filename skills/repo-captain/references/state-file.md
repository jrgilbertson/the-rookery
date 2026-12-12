# The state file

Keep only active work that Loop, GitHub, the tracker and Orca cannot supply.
On wake step 3, check for [older state](#upgrade) and [containment](#containment)
before changing anything. At step 4 delete records whose conditions are met,
starting with settled merges, finished rework and completed or abandoned briefs.
After each wave or when `state.md` passes about 120 lines, rewrite it from
live facts and surviving records. Keep no history or local inbox.

## Records and when each clears

- **Holder line** (the Captain session's Orca session ID): persistent;
  overwritten only on Captain takeover.
- **Active wake-timer ID** (for native daemon timers): updated on change,
  cleared when the timer stops, never modified on stand-down.
- **In-flight briefs and amendments** (recording the dispatched worker's
  branch/worktree or Orca dispatch ID for provenance, the merge-order
  prerequisite its pull request waits on, if any, and, for work started from
  a Loop card another session cited, that card's ID): cleared once the pull
  request is `MERGED` or `CLOSED`, or the brief is cancelled or abandoned
  without a pull request, and its worktree is removed. Keep a quality bounce
  in the amendment across head changes until hold or closure.
- **Pre-merge records** (pull request number and judged head SHA recorded
  before merging): cleared immediately if `gh pr merge` fails or aborts while
  the pull request stays `OPEN` or `CLOSED` unmerged; otherwise cleared once
  GitHub confirms `MERGED`, any required `Fleet:` receipt is posted, the
  post-merge `review:*` label is set, the tracker is marked `Done`, and
  default-branch CI on the merge commit either passes, fails and opens its
  Merge-gone-wrong `Alert`, or is confirmed absent. Never declare push CI
  absent in the same wake that merged the pull request from empty check-runs
  alone; confirm absence only when default-branch workflow inspection shows no
  push triggers and the prior default-branch commit also has zero checks, or
  when a subsequent timer wake (or any wake at least 10 minutes after
  `mergedAt`) still observes zero checks on the merge commit.
- **Rework records** hold the PR, reviewed SHA, originating hold where
  applicable and full private note. Pending transcription carries its source
  and expected public text. Bind the confirmed verdict comment ID, then the
  confirmed Orca start when dispatched (see [verdict-cards.md](verdict-cards.md#request-changes)).
  Clear superseded pending intent, or clear on a confirmed post-rework or
  spending hold, merge or closure.
- **`Routing override`** (the operator's temporary routing words: the
  provider conserved or the model put first, the role when one is named,
  and an absolute expiry with its time zone or the provider's `resetsAt`;
  see [routing.md](routing.md)): cleared at that expiry or when the
  operator lifts it.
- **`## Deferred human actions`** holds each blocked human task with the
  prerequisite that makes it doable. Check readiness every wake and clear
  after confirmed Loop or chat handoff or verified completion.

## Containment

Before pruning, retrying, pushing, merging or re-enqueuing, check restrictions
in active briefs and pre-merge records, prior alerts (including closed ones)
and operator directions in Loop and chat. Keep incident details and the
restriction on affected records through confirmed alert handoff, even if
workers have stopped or CI recovered. Resume interrupted containment and
finish any missing alert before ordinary recovery. Check for an existing
revert before opening one. Never invent a judged head to record an incident
or use an incident as proof of merge authority.

Keep each stop until the operator explicitly releases that named incident.
Dismissal, expiry, green CI and takeover never release it. Put lasting
directions in the charter. If incomplete Loop or chat history could hide
a stop, pause potentially affected operations and ask for confirmation.
Independent work continues.

## Upgrade

Before replacing any card or pruning any old row, extend step 3 discovery
with known card IDs and prior sender spellings, even after an interrupted
transfer. Reconcile both sets against current work and chat. Read answers
again before replacement and after any race. Accept old answers only with
verified original ownership, operator identity, revision and binding. For a
verdict check the original hold, base and reviewed commit against GitHub.
If proof or transfer fails, retain the source, pause dependent work and
ask for clarification.

- Move private rework notes and bounce facts to their records above. Transfer
  pending actions and restrictions, confirming alert handoff. Never replay
  historical calls.
- For each still-open question, update under its original key with the fixed
  sender and current evidence. Confirm replacement and rediscovery by sender
  before pruning. Keep the key while live, even for a superseding hold.
  Never create a second open question. Reconcile answers received during
  transfer before continuing.
- If only an old row ties a verified dismissal or expiry to a hold, leave
  its outcome, exact hold permalink and full SHA in the Captain's chat before
  pruning. Honor that evidence for that receipt only.
