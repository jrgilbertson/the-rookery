# The state file

Keep only active work that Loop, GitHub, the tracker and Orca cannot supply,
with no history or local inbox. At wake step 4 delete each record whose clear
condition is met. After each wave or when `state.md` passes about 120 lines,
rewrite it from live facts and the surviving records.

## Records and when each clears

- **Holder line** (the Captain session's Orca session ID): persistent;
  overwritten only on Captain takeover.
- **Active wake-timer ID** (for native daemon timers): updated on change,
  cleared when the timer stops, never modified on stand-down.
- **In-flight briefs and amendments**, each recording the worker's branch or
  worktree or Orca dispatch ID, the merge-order prerequisite its pull request
  waits on, if any, the Loop card ID when the work came from a card another
  session cited, and a quality bounce, kept across head changes until the pull
  request is held or closed. Cleared once the pull request is `MERGED` or
  `CLOSED`, or the brief is cancelled or abandoned without a pull request, and
  its worktree is removed.
- **Pre-merge records** (pull request number and judged head SHA, written
  before merging): cleared at once if `gh pr merge` fails or aborts while the
  pull request stays `OPEN` or `CLOSED` unmerged. Otherwise cleared once
  GitHub confirms `MERGED`, any required `Fleet:` receipt is posted, the
  post-merge `review:*` label is set, the tracker is marked `Done`, and
  default-branch CI on the merge commit passes, fails and opens its
  Merge-gone-wrong alert, or is confirmed absent. Absence is confirmed only
  when the default branch's workflows have no push trigger and the prior
  default-branch commit also has zero checks, or when a later timer wake, or
  any wake at least 10 minutes after `mergedAt`, still sees zero checks on
  the merge commit; empty check-runs in the merging wake prove nothing.
- **Rework records** hold the pull request, the reviewed SHA, the
  originating hold where there is one, and the operator's full private note.
  Pending transcription also holds where the answer came from and the
  expected scrubbed public text. Bind the confirmed verdict comment ID, then
  the confirmed Orca start (see [verdict-cards.md](verdict-cards.md#request-changes)).
  Cleared when superseded, or on a confirmed post-rework or spending hold,
  merge or closure.
- **`Routing override`**: the operator's temporary routing words with their
  absolute expiry, under [routing.md](routing.md#operator-words). Cleared at
  that expiry or when the operator lifts it.
- **`## Deferred human actions`** holds each blocked human task with the
  prerequisite that makes it doable. Check readiness every wake; clear after
  a confirmed Loop or chat handoff or verified completion.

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

## Upgrade

Delete this section once every Captain has upgraded. It moves state from
before Loop held every open question, including cards posted under an older
sender.

1. Before changing anything, read each card ID the old records hold with
   `loop.answer`, and list under every earlier sender the records or chat
   show. An old answer counts only with the original card's ownership, the
   operator's identity, the current revision and, for a verdict, a hold,
   base and reviewed commit that still match GitHub.
2. Read each still-open card again, then repost it under its original key
   with the charter's sender and current evidence, so Loop replaces it and
   only one stays open. An answer that arrives meanwhile counts as in step 1.
   Prune the old record only after `loop.list` by the charter's sender finds
   the reposted card. Keep that key while the item lives, even for a later
   hold. Such a key has no prefix; it stays this Captain's while it names
   this repository.
3. Post an open `Decision` that has no card. Move rework notes to rework
   records, bounces to their brief's amendment, blocked human actions to
   `## Deferred human actions`, and alert restrictions to the affected
   records. Drop a `Stall notice`.
4. Do not post an `## Unread Autonomous Calls` entry without an open card;
   it is history.
5. When only an old row ties a dismissal or expiry to a hold, write its
   outcome, the exact hold permalink and the full SHA in the Captain's chat
   before pruning the row, and honor it for that receipt only.
