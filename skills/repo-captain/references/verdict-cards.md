# Verdict cards

Load this before handling verdicts. On every wake read the full history of
trusted top-level comments on each affected pull request, held unadopted ones
included; neither the watcher nor the merge gate supplies it. The
[review contract](review-contract.md) governs receipts, verdicts, trust,
spending and moved heads. `SKILL.md`'s Rules for every step and Operator
attention govern proof, delivery and the chat fallback.

## When a pull request needs a card

A card belongs to one review: the newest valid `Fleet:` receipt that is a
`hold`, identified by repository, pull request number, hold comment permalink
with its ID, reviewed base branch and reviewed 40-character SHA. Resolve a
short `Head:` uniquely against the reviewed commit, never by substituting
today's tip. Compare this binding with GitHub every time you use it.

- **No card** for a closed or merged pull request, a superseded hold, or a
  hold the operator already answered with a later verdict; ignore late answers
  to such cards.
- **No card** during rework, or while the newest trusted verdict requests
  changes for this reviewed head, even after a later receipt spent it.
- **One card per hold.** Keep an open card or an outstanding chat request for
  this hold. After a dismissal or expiry, list the pull request as awaiting a
  verdict and do not ask again for this hold.
- **Otherwise** judge and ask once. A new eligible hold, even at the same
  SHA, replaces the old question under the same key. A rebase alone keeps the
  existing review.

Accept only an answer to the current question for the current revision;
answers to replaced, stale or mismatched cards count for nothing.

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

Post a `choose` card to the operator with options `merge` (the Captain merges
once the merge gate passes) and `request-changes` (asks for a note and sends
the pull request back to its Executor; for an unadopted pull request the
Captain posts the note and its findings for the session that wrote it and
dispatches no rework unless the operator asks). Recommend `merge` for
`Ready to merge`, `request-changes` for `Not ready`, and nothing for
`Your call`. The key is the charter prefix plus `verdict-<number>`, and the
pull request is the preview target. The notes give the full review binding,
what changed, the findings from `lfg`'s review and your raw-diff read, and the
call with its one decisive reason.

For a change users will see, combine the 1280 px and 390 px screenshots the
Executor reported in `worker_done` for that head into one side-by-side image,
and attach it as the card's only attachment and its `shot`; Loop rejects a
card with an attachment it does not show. `impeccable shot` on a local page
that shows both images in a row is one way to combine them. Loop takes a still
PNG or WebP of at most 2560 x 1600 px and 1.5 MB, so scale a larger image
down; each upload URL works once. Attach the image only when the
`worker_done` confirms the screenshots show no secrets, tokens, or other
people's data; otherwise the card carries the preview target and no image.

## Transcription

Without a recorded Loop identity, ask once in the Captain's chat for it and
record it in the operator's words; meanwhile take verdicts only from chat and
GitHub. A chat verdict needs an explicit choice for this exact review.

Immediately before posting, reread the answer, the hold and the trusted
comments. A newer operator verdict wins, and a matching verdict already on
GitHub is used as it stands. Before transcribing `merge`, check the base
branch's full timeline since the review: any retarget needs a fresh hold
unless the reviewed parent merged into the new base.

Post the contract's three-line `Verdict:` comment with `merge` or `request
changes`, the full reviewed `Head:` and the operator's one-line `Notes:`,
scrubbed under `SKILL.md`'s public-repository rule. For requested changes,
[save the note first](#request-changes). Confirm the comment on GitHub before
acting under `SKILL.md`'s Verdicts section.

## Request changes

Before transcribing, save the operator's full note as a pending rework record
under [state-file.md](state-file.md), so a restart can find the verdict it
produced and bind that comment's ID. A direct GitHub verdict uses its own
comment and note from the start.

On every wake, before acting on any posted verdict, revalidate pending
rework against the original answer, GitHub and newer directions, and cancel
it if superseded. Bind a comment only when its content, head and order match;
never attach the note to another verdict.
If no matching comment exists and the answer still stands, finish the
transcription.

For an unadopted pull request follow [merging.md](merging.md#unadopted-pull-requests).
Otherwise amend the Executor's private brief with the full note for rework in
the kept worktree. Before starting it at step 5, check Orca's tasks,
dispatches and worktrees, completed starts included, for a start already made
for this verdict, and start one only if none exists. Record the confirmed
start against the verdict's comment ID. Pending rework or an unconfirmed
start never spends the verdict.
