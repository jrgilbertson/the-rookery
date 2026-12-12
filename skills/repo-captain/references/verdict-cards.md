# Verdict cards

Load this reference before posting, reading, transcribing, replacing, or
withdrawing a verdict card. Each held pull request the Captain owns gets its
own Impeccable Loop card in the charter's Loop workspace, so the operator
decides it as soon as it is ready, without waiting for other pull requests.
The card's answer becomes the contract's three-line `Verdict:` comment, so the
contract's trust and merge-authority rules apply unchanged.

## When a pull request needs a card

Check this every wake, as a state, not as an event. A pull request the Captain
owns needs a card when all of these hold:

- its newest `Fleet:` receipt is a `hold`; that receipt's `Head:` is the
  card's head, even after the Captain rebases the pull request to keep it
  mergeable;
- no operator `Verdict:` comment on it is newer than that receipt;
- the operator's newest `Verdict:`, if any, is not `request changes` for the
  commit named by that receipt's `Head:`, even if the receipt spent the verdict;
- `state.md` holds no rework record for it;
- `state.md` holds no `Verdict cards` record for that receipt, whether open,
  dismissed, or failed.

Restarts, missed wakes, and pull requests held before verdict cards existed
heal on their own, and rework or a dismissal never asks twice.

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
- `recipient` is the operator, and `question_key` is
  `verdict-<owner>-<repo>-<number>`, so a repost replaces the old card;
- the pull request is the card's preview target;
- its notes name the card's head, say in two or three plain sentences what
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

Write a `Verdict cards` record in `state.md` with the returned card ID only
after every attachment has finished uploading and a `loop.answer` read of
that card ID shows the card open, with its picture when it has one. When the
post, an upload, or that read fails, record it as failed, withdraw any card
the post returned with `loop.withdraw` so the question lives in one channel,
ask in the Captain's chat under the one-channel rule instead, and then mark
the record asked. A failed record not yet marked asked gets its chat request at the next
wake, so a crash between the two never leaves the pull request unasked.

## Reading and transcribing an answer

At wake step 3, read each open card with `loop.answer`. Transcribe an answer
only when all of these hold:

- it comes from the card ID the `Verdict cards` record holds for the newest
  `hold` receipt, so a card posted before a later hold, even one at the same
  head, never overrides it;
- `loop.answer`'s `answeredBy` is the operator's Loop identity the charter
  records;
- no operator `Verdict:` comment on the pull request is newer than the card's
  answer time.

With no Loop identity in the charter, transcribe nothing: ask the operator for
it once in the Captain's chat, record it in their words, and meanwhile take
verdicts from GitHub comments and chat only. When a newer operator `Verdict:`
comment exists, that verdict stands; withdraw the card with `loop.withdraw`.

Post the answer as the contract's three-line `Verdict:` comment, with
`merge` or `request changes`, the card's head as the full 40-character
`Head:`, and the operator's note on the `Notes:` line. In a public repository,
scrub the note of private paths, private repository names, and credentials
before posting, and keep the full note for the rework record. Save that
full note in the `Verdict cards` record before posting the comment, then act
on the verdict under `SKILL.md`'s Verdicts section, taking a `request changes`
note from that record. Clear the record once the comment posts for `merge`,
and for `request changes` once the rework record holds the full note. A crash
at any point is harmless: at the next wake, the posted comment is the newer
verdict, and the card record keeps the full note until the rework record
does.

## Other outcomes

- **A Loop reply** (the operator talking about the card, not answering it):
  respond with `loop.reply` and keep the card open.
- **A dismissed or expired card:** mark the record dismissed, list the pull
  request in the catch-up as waiting for a verdict, and post no new card until
  a new `hold` receipt.
- **A verdict in chat or on GitHub while the card is open:** withdraw the card
  with `loop.withdraw` before your next action, then act on that verdict as
  usual.

## Replacing and withdrawing

When a new `hold` receipt [needs a card](#when-a-pull-request-needs-a-card),
even at the same head, post it under the same `question_key`, which
replaces the old one, and record the new card ID for the new receipt. When the
pull request merges or closes, withdraw its open card with `loop.withdraw`
and clear the record. A pull request never has more than one open verdict
card.
