# The state file

`state.md` holds only what GitHub, the tracker, and Orca cannot show. It stays
active-only: every record below has an explicit clear condition, and a record
whose condition is met is deleted, not marked done. `SKILL.md`'s State section
holds the rewrite and no-history rules, and its wake step 4 holds the prune.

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
  without a pull request, and its worktree is removed.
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
- **Verdict cards** (pull request number, the `hold` receipt it answers by
  comment ID and head, Loop card ID, and whether the card is open, dismissed,
  or failed to post, and for a failed post whether the chat request went out;
  see [verdict-cards.md](verdict-cards.md)), and the operator's full note
  while an answer is transcribed: a dismissal, expiry, or failed post keeps
  the record for that receipt. Cleared once the `Verdict:` comment posts (for
  `request changes`, once the rework record holds the full note), a new
  `hold` receipt posts, or the pull request merges or closes.
- **Rework records** (keyed by pull request number plus the `request changes`
  verdict comment ID or reviewed head, and holding the operator's full,
  unscrubbed note when the verdict came from a verdict card): cleared once the post-rework
  `Fleet: hold` receipt posts on GitHub or the pull request merges or closes.
- **Bounce records** (keyed by pull request number plus the head that missed
  `SKILL.md`'s quality bar): cleared once the pull request merges, closes, or
  is held.
- **`## Unread Autonomous Calls`**: the queue described below; each entry
  clears only as [Clearing an entry](#clearing-an-entry) says.
- **Typed `Open decisions`** (`Decision`, `Human action`, or `Alert` with
  containment scope): cleared only once the operator answers or confirms
  completion, except that a role's routing `Decision` also clears once a
  choice in its row can be picked (see [routing.md](routing.md)).
- **`Routing override`** (the operator's temporary routing words: the
  provider conserved or the model put first, the role when one is named,
  and an absolute expiry with its time zone or the provider's `resetsAt`;
  see [routing.md](routing.md)): cleared at that expiry or when the
  operator lifts it.
- **Stall notice**: auto-clears when live facts show work can move.

## Unread Autonomous Calls

Keep the queue under its own `## Unread Autonomous Calls` heading. Record an
entry for each of these:

- a non-obvious reversible judgment call: accepting or deferring a review
  finding, resolving scope ambiguity, choosing between real alternatives,
  applying a charter pre-authorization, or bouncing a pull request under
  `SKILL.md`'s quality bar
- a material user-facing behavior change made without the operator's prior
  approval
- a temporary workaround made without the operator's prior approval

Leave out routine green merges and mechanical retries. Write each entry in
three concise parts, **Problem**, **Decision**, and **Tradeoffs**, with its
pull request or issue reference, plus a `Loop:` line holding its card ID once
the card posts. A rewrite of `state.md` carries the `Loop:` line over with its
entry. Showing an entry never clears it.

### Posting the card

Right after writing an entry, when the charter records a Loop workspace and
Loop's tools are present, post one card for it there as Loop's own
instructions say: a `choose` card with `keep` (recommended) and `revise`
options, each with a `detail` line saying what happens next (`keep`: the
entry clears and work stays on the recorded choice; `revise`: the Captain
carries out or records the follow-up from the note), not blocking, with its own `question_key`. Its notes carry the
entry's **Problem**, **Decision**, and **Tradeoffs**, say that work continues
under the recorded choice, and ask for a note with `revise`. Write the
returned card ID on the entry's `Loop:` line; when the post fails, write no
`Loop:` line. An entry without one, whether from a failed post or a crash
before the ID was stored, waits for the next chat check-in and is never
reposted.

### Clearing an entry

Read Loop answers at `SKILL.md`'s wake step 3 with `loop.answer`, and settle
each entry by the one outcome that applies:

- **`keep`, or a chat acknowledgment:** delete the entry.
- **`revise`, or chat pushback:** first carry out or record the follow-up the
  note asks for (a brief amendment, a charter rule, a follow-up issue, or an
  open `Decision` when the note leaves it unclear), then delete the entry.
- **A request to unpack the entry or hand it to `active-learning`:** keep it
  until that discussion finishes.
- **A Loop reply** (the operator talking about the card, not answering it):
  respond with `loop.reply` and keep the entry.
- **A dismissed or expired card:** drop the `Loop:` line and keep the entry
  for the next chat check-in; never repost it.
- **A chat answer while the card is open:** withdraw the card with
  `loop.withdraw` before your next action, then apply that answer by the
  outcomes above.
