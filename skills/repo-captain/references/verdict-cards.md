# Verdict cards

Load this before handling verdicts. On every wake read the full history of
trusted top-level comments for each affected pull request, including held
unadopted ones. Neither the watcher nor the merge gate supplies it. Apply
[the review contract](review-contract.md) to both receipt formats, verdicts,
trust, spending and moved heads.

## When a pull request needs a card

Start with the newest valid `Fleet:` receipt. For a `hold`, identify the review
by repository, pull request number, hold comment permalink (including ID),
reviewed base branch and reviewed 40-character SHA. Resolve a short `Head:`
uniquely against the reviewed commit, never by substituting today's tip.
If any part is uncertain, keep it held and ask for clarification.

Compare that binding with GitHub on every use. Follow wake step 3 and
`SKILL.md`'s Operator attention rules for discovery and delivery.

- For a closed or merged pull request, a superseded hold or a direct verdict
  after the hold, ignore obsolete answers and retire the obsolete request.
  Recover any pending transcription before acting on a posted verdict.
  Withdraw only your own matching open card when Loop permits.
- Suppress a new question during rework or if the newest trusted verdict
  requests changes for this reviewed head, even when a later receipt spent it.
- Keep a confirmed open card or outstanding chat request for this hold.
  Answer discussion with `loop.reply`. A reply decides nothing. A dismissal
  or expiry leaves it awaiting a verdict in status without another request
  for this hold.
- For an answer follow [transcription](#transcription). Reject answers to
  reopened, replaced, stale or mismatched revisions. Follow the current
  question only. Resolve any ambiguity before proceeding.
- With a live hold and no such request, outcome or restriction, judge and ask
  once. A new eligible hold, even at the same SHA, replaces the old question
  under the same PR key. A rebase alone leaves the existing review in place.

## Judging the change

Judge as a skeptic. Passing checks show the tests ran, not that the change
does what was asked, so look for evidence that it falls short. Read the raw
diff at the card's head against the linked issue's Verification or the
approved plan, with policy from the default branch. List the repository's
decision records, such as `docs/adr/` and `docs/solutions/`, read those whose
titles or paths match what the diff touches, and name any decision the diff
contradicts or reverses. Weigh what merging risks, and how easily a revert
recovers it, against another rework and CI round.

Make one call:

- **`Ready to merge`** when the diff and evidence support merging, checks pass,
  and there is no conflict.
- **`Not ready`** only for a blocker: a finding that breaks a verification
  criterion or named behavior, contradicts a recorded decision, weakens a
  test, fails a check or conflicts, or harms users or their data in a way that
  scores undo cost 3 or would reach them before a follow-up could land.
- **`Your call`** when a choice belongs to the operator or the evidence cannot
  settle it.

Every other finding is minor, such as wording, naming, style, a missing test
on a low-risk path, or a cleanup a follow-up issue can carry. Minor findings
never move the call away from `Ready to merge`; list them on the card.

**Get a second opinion before every card.** Run `ce-pov` on whether to merge
this head, giving it the diff, the plan or Verification, and your findings,
but not your call, so its skepticism is its own. When its position matches
your call, post that call. When it differs, re-check the point it raises: post
the call the evidence then supports, or `Your call` with both positions in the
notes when it still cannot settle it. A card that recommends `merge` names
what the second opinion checked and found.

## Posting the card

Post a stock `choose` card as Loop's own instructions say:

- options `merge` and `request-changes`, each with a `detail` line saying
  what happens next (`merge`: the Captain merges once the merge gate passes;
  `request-changes`: the pull request goes back to its Executor with the
  note, or, for an unadopted pull request, the Captain posts the note and its
  findings on it for the session that wrote it and dispatches no rework unless
  the operator asks), and a note asked for on `request-changes`;
- `recommended` is `merge` for `Ready to merge`, `request-changes` for
  `Not ready`, and absent for `Your call`;
- `recipient` is the operator. Use the charter prefix and `verdict-<number>`
  unless carrying over the original key on upgrade;
- the pull request is the card's preview target;
- its notes give the full review binding above, say in plain words what
  changed, list the findings from `lfg`'s review and your raw-diff read, and
  give the call with its one decisive reason.

For a change users will see, combine the 1280 px and 390 px screenshots the
Executor reported in `worker_done` for that head into one image, side by
side, and attach it as the card's only attachment and its `shot`. Loop
rejects a card with an attachment it does not show, so never attach the two
separately. `impeccable shot` on a local page that shows both images in a row
is one way to combine them. Loop takes a still PNG or WebP of at most
2560 x 1600 px and 1.5 MB, so scale a larger image down; each upload URL
works once. Attach the image only when the `worker_done` confirms the
screenshots show no secrets, tokens, or other people's data; otherwise the
card carries the preview target and no image.

Finish every upload and read the full card back by ID, including its picture
when expected. Check this even after an interrupted post. A verified immediate
answer takes the same path as one found on a later wake. For incomplete
delivery follow Operator attention, giving the same review in chat.

## Transcription

Without a recorded Loop identity, ask once in the Captain's chat for it and
record it in the operator's words. Meanwhile take verdicts only from chat
and GitHub. Require an explicit choice for the exact review in chat too.

Immediately before posting, recheck the answer, hold and trusted comments.
A newer operator verdict wins, including one posted since the answer. If the matching verdict already posted, use
it without another comment. Before transcribing `merge` check the full base
timeline since review, including the interval before transcription. Any
retarget requires a fresh hold unless the reviewed parent merged into the new
base. Incomplete evidence or conflicting directions keep the work held.

Post the contract's three-line `Verdict:` comment with `merge` or `request
changes`, the full reviewed `Head:` and the operator's one-line `Notes:`.
For requested changes [save the note first](#request-changes). Scrub public
text of private paths, private repository names and credentials. Confirm
the write against GitHub before acting under `SKILL.md`'s Verdicts section.
After an uncertain write reread before retrying. If the outcome is unclear,
hold and ask.

## Request changes

Before transcribing, save the full note privately as pending rework for this
PR, hold ID and reviewed SHA. Include the source and expected scrubbed text
so a restart can verify the resulting verdict and bind its comment ID. For a
direct GitHub verdict use that comment and its own note from the outset.

On restart revalidate pending intent against the original answer, GitHub and
newer directions. If superseded, cancel it. Never attach the note to another
verdict. Confirm the exact comment by content, head and order before binding
its ID. If absent and still authorized, finish transcription. If the match
is uncertain, hold and ask.

For an unadopted pull request follow [merging.md](merging.md#unadopted-pull-requests).
Otherwise amend the private Executor brief with the full note for rework in
the kept worktree.
Check Orca task, dispatch and worktree provenance, including completed starts,
before dispatch at step 5. Recover a matching start, ask on ambiguity and start only
if none exists. Record the confirmed start against that verdict ID. Pending
intent or an attempted start alone never spends the verdict.
