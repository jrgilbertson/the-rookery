# Reviews

Load this when a weekly, quarterly, or annual review is due inside a
Wind-down, or when the user asks for one. A review arrives prefilled from the
period's evidence, so the user only decides. The vault owns every review
template, folder, filename, and property, and the Experiment and Decision
templates; read them there. [applying.md](applying.md) owns each reply.

## Contents

- [Know which reviews are due](#know-which-reviews-are-due)
- [Where a review runs](#where-a-review-runs)
- [Gather the period](#gather-the-period)
- [Prefill the review](#prefill-the-review)
- [Weekly](#weekly)
- [Quarterly](#quarterly)
- [Annual](#annual)
- [Propose and apply](#propose-and-apply)

## Know which reviews are due

Nothing about reviews is stored; whether one is due is rebuilt from the review
notes each session.

- A **period** is a week, a quarter, or a year, bounded the way the vault's
  review templates or guide name them. Where the vault does not say when a
  week starts, ask.
- A period closes with its last day, so the Wind-down that closes a Sunday
  closes that Sunday's week.
- A period's **due Sunday**: for a week, the Sunday that ends it; for a
  quarter or a year, the first Sunday after it ends.
- A review is **due** when its period is the latest closed period of its
  kind, the day being closed is on or after its due Sunday, and the vault
  holds no review note for that period. Once the next period of the kind
  closes, the newer review replaces it; skipped periods are not backfilled.

The first Wind-down on or after the due Sunday includes the review, and every
later Wind-down includes it until its note exists or the next period replaces
it. "Move it to tomorrow" or a reply that leaves the review unanswered writes
nothing; tomorrow's Wind-down finds the same review due and includes it once.
To skip a period for good, the user approves a review note for it that says
only that it was skipped.

The first Sunday after a quarter or a year ends can have a weekly, a
quarterly, and an annual review due together. Each is its own review, note,
and Review message, in that order; send each after the reply to the one
before it is applied. The user may move any of them.

Completion: every kind of review has been checked against its notes, and each
due period is named or included.

## Where a review runs

Inside a Wind-down, each due review is a **Review** message, sent after Next
and Think's reply is applied and continuing the session's one numbering. When
Next and Think's reply moves a review, or a scheduled run gets no reply, that
review sends nothing tonight.

Asked for directly outside a Wind-down, run the review on its own: find the
vault, gather, prefill, and propose as below. If its note already exists,
offer changes to that note instead of a second note.

## Gather the period

Read, for the period and without writing anything:

1. The review template for its kind, the review note for the period if one
   was started, and the latest earlier review of that kind for continuity.
2. The strategy note the vault guide names, for the current priorities.
3. The period's daily journals and filed meeting notes.
4. Tasks created and completed in the period, through
   `managing-obsidian-tasks`.
5. The calendar for the period.
6. For a week, every source the sources note lists, scanned for the week's
   activity, including GitHub activity in the user's repositories. For a
   quarter or a year, the period's own weekly or quarterly reviews stand in
   for that scan; read a source only to settle a question they leave open.
7. Decision and Experiment notes, and the vault's writing notes where the
   guide says they live.

Note each source that was not read completely and the sections it limits. The
coverage rule in [SKILL.md](../SKILL.md#fail-loudly) applies: an unreadable
source's silence prefills nothing, so "nothing shared" or "no time on X" needs
a complete read.

Completion: every listed read returned or is recorded as incomplete.

## Prefill the review

The prefill is the review note's draft, filled from the template in its order.
Open the message with a few plain sentences on what the period showed: what
moved, what slipped, and where time and priorities parted. Then, per section:

- Fill every section the evidence supports, with a link or source for each
  claim, keeping fact apart from inference.
- A section that asks for priorities or commitments for the next period gets
  a proposal drawn from the evidence, which the user accepts, changes, or
  replaces.
- A reflection or lesson gets a short question drawn from the period's
  evidence. It is written only in the user's words, as in the journal.
- A section the evidence does not support stays empty, said in one line;
  something no source shows is unknown, not done. A quiet or partial period
  gets a short review.

Counts stay counts: never turn them into a score, streak, or grade.

## Weekly

On top of the template's sections, the weekly holds these parts.

### Writing pick

Recommend one piece to share this week from the vault's writing notes, with
one sentence on why now, and list a few alternatives. The pick is a choice,
not a quota; "nothing this week" is a valid answer. Then count what was
actually shared during the week, from evidence a source or note shows, and
say whether last week's pick was shared.

### Decisions and experiments

List the decisions and experiments reviewed during the week, and those whose
review or check date falls in the coming week. Each one coming due is an item
to review now or reschedule. Ones already past due are in tonight's Next and
are not repeated here.

### Time versus priorities

This comparison is a trial, tracked as an Experiment note. Find it among the
Experiment notes. If none exists, propose creating it from the Experiment
template as its own item. Draft the hypothesis, signal, conditions, and check
date from the trial's purpose (whether a weekly look at time versus priorities
moves time toward the priorities), for the user to accept or change. The
prediction and its confidence are the user's own; ask for them. If the trial
has ended, kept or dropped, leave this part out.

While it runs, compare where the week's time went (calendar time, meeting
topics, git activity by repository) with the strategy note's current
priorities. Show the comparison in a few lines with its evidence, and propose
adding the week's observation to the Experiment note.

### People for next week

Suggest people relevant to an objective named for the coming week, per
[people.md](people.md#people-worth-contacting).

### System

A short section on how the system itself ran this week, from signals the vault
shows and nothing else:

- journals completed;
- Key learnings recorded;
- meetings filed;
- promises turned into tasks;
- decisions and experiments reviewed;
- pieces of writing shared;
- edits to the strategy and standing learnings notes.

Then at most three small improvement proposals for the vault guide, a
template, or the skills, each tied to a signal or to something that happened
this week. Accepting one creates a task through `managing-obsidian-tasks`; the
change itself is made later, under its own approval.

## Quarterly

On top of the template's sections, the quarterly holds:

- **Prediction calibration.** From Decision and Experiment notes whose
  prediction was resolved during the quarter, group by the stated confidence
  (the levels the quarterly template uses, or the levels the notes state) and
  show, for each level, how many predictions there were and how many came
  true, counting partly true separately. Say how many predictions are still
  unresolved, and say when a level has too few predictions to read anything
  into.
- **CRM tier rebalance.** Follow
  [people.md](people.md#quarterly-tier-rebalance) to propose tier changes from
  the quarter's actual contact and the strategy note's current priorities.
  Each change to a Person note is its own item.
- **People for next quarter.** Suggest people relevant to an objective named
  for the coming quarter, per [people.md](people.md#people-worth-contacting).

## Annual

On top of the annual template's sections, propose:

- a rewrite of the strategy note, shown whole, as its own item; it needs its
  own yes, per [SKILL.md](../SKILL.md#approve-only-from-the-users-own-reply);
- a theme for the next year, in a short phrase with the evidence behind it,
  for the user to accept, change, or replace.

## Propose and apply

The Review message, in order:

1. **Coverage.** If any source was not read completely, one sentence naming it
   and the sections it limits.
2. **Due reviews.** Which review this message holds, and which due reviews
   follow it.
3. **What needs the user**: the questions, and the proposals to accept or
   change.
4. **Items.** One item per change: each coming-due decision or experiment, the
   time-versus-priorities Experiment note's creation or the week's
   observation, each accepted improvement's task, each Person note tier
   change, each person suggestion, the strategy rewrite. The last item is the
   review note itself, proposed whole from the template with the prefill, the
   proposals, and a marked place for each answer. Show the prefill there once
   rather than again in the message body.

Apply the reply per [applying.md](applying.md) and close with one line per
item. The review note is written only once the user has answered its
questions or told you to leave them empty; until then it waits, and the
review stays due.
