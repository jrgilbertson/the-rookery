# Daily review

Load this for the nightly daily review, scheduled or asked for. The daily
review is two messages, plus one Review message per due review. **Today** files
the day and asks for the journal. After Today's approvals apply, **Next and
Think** prepares tomorrow and ends with the journal.

## Contents

- [Find the last completed day](#find-the-last-completed-day)
- [Gather](#gather)
- [Send Today](#send-today)
- [Apply Today's reply](#apply-todays-reply)
- [Send Next and Think](#send-next-and-think)
- [Send each due review](#send-each-due-review)

## Find the last completed day

Use the completion rule in the vault guide or journal template. If neither
gives one, use the latest daily journal where the user filled the opening
section (such as Pulse) or any reflection section. Every day after it, up to
today, is open. Carry each open day's meetings, promises, and journal in full.

If the run time makes the day being closed unclear, as just after midnight,
ask which day before reading anything else.

## Gather

Read the daily-review playbook and the guidance it names for planning tomorrow
and choosing Think items. If there is no daily-review playbook, use the Next
and Think steps below with any applicable coaching, strategy, writing, and
content playbooks. If a named playbook is unreadable, report which guidance
is missing.

Use the priorities the daily-review playbook supplies or points to. If it
gives none, look for current priorities in the vault's strategy playbook.
In either case, read the standing rules relevant to the day's evidence
(including strategy or standing learnings) before proposing a revision in
Think.

Read, for the open days and tomorrow, without writing anything:

1. The daily journal template, and each open day's journal if it exists, so
   existing words, links, and frontmatter stay intact.
2. Meetings, per [meetings.md](meetings.md).
3. The calendar for the open days and tomorrow.
4. The day's vault activity (notes created or changed), activity from the
   work sources listed in the sources playbook (such as issue trackers and code
   hosts), and the people the user was in contact with, per [people.md](people.md#find-who-the-user-was-in-contact-with).
5. Tasks that link meeting notes in the window, through
   `managing-obsidian-tasks`, and issue links recorded in those meeting notes,
   so promises already handled are known.
6. Tasks overdue or due tomorrow, through `managing-obsidian-tasks`.
7. From `active-learning`, one learning item for Think.
8. The review notes, to know which reviews are due, per
   [reviews.md](reviews.md#know-which-reviews-are-due).

Completion: every read returned or is recorded as incomplete.

## Send Today

Write it in this order, as plain sentences and numbered items:

1. **Coverage.** If any source was not read completely, one sentence naming it
   and what is withheld. Nothing else first.
2. **Gap.** If more than one day is open, one sentence naming the gap, and an
   offer to backfill each missed journal as its own item.
3. **Meetings.** Every newly completed meeting in full, each followed by its
   filing item or its which-note question, per [meetings.md](meetings.md).
   Then any prepared note with no Granola meeting, handled there.
4. **Promises.** See below.
5. **People.** Contact-date and durable-fact items for the open days, and the
   relationship effects of each meeting, per [people.md](people.md).
6. **Journal.** Use the journal template's section names. Draft facts only for
   sections that need them. Leave template-filled sections, including Base
   embeds and dynamic queries, as supplied in the preview and the saved note.
   Ask for the reflections the template calls for and what the user wants
   tomorrow to hold, per [The journal, last](#the-journal-last).

Completion: every open day's meetings, promises, people items, and journal
prompts are shown, or withheld under the coverage sentence.

### Promises

Extract every **Promise** made in the window's meetings in either direction:
who owes whom, what, by when if a date was said, and the source line quoted.
Skip any promise already handled: a task links the meeting note and quotes
that line, or the meeting note records an issue link beside the promise.

For a promise someone owes the user, follow the tasks playbook. Propose a
waiting task only when its rule calls for one, such as a tracked dependency
with an actual follow-up date. Keep other promises as meeting context. If
the vault gives no rule for owed promises, ask how to handle them. Never
invent a follow-up date.

Route the user's own promises and any qualifying waiting tasks by the vault's
task routing rule:

- **Obsidian task:** prepared through `managing-obsidian-tasks`. It links the
  meeting note and quotes the source line. When the meeting note is not filed
  yet, the item depends on that meeting's filing item and waits if it does not
  apply.
- **Linear or GitHub issue:** handed to `managing-issues` on approval. The
  issue carries neither the meeting link nor the quote, since the tracker may
  be shared or public; instead, a second item records the issue's link beside
  the promise in the meeting note.

A promise the user owes someone outside the vault stays a task for the user;
drafting a message to that person is a separate item that needs its own yes
and "send."

Completion: every promise in the window is proposed, skipped as already
handled, or named.

## Apply Today's reply

Apply the reply per [applying.md](applying.md) and report one line per item.

Take the user's journal words from their replies to Today; [The journal,
last](#the-journal-last) says how they are used.

For an interaction the user reports in the reply, use the date they give and
apply the relationship playbook's contact rule per
[people.md](people.md#find-who-the-user-was-in-contact-with). Put any
contact-date item in Next.

A scheduled run where the user has not replied stops after Today; nothing is
applied.

## Send Next and Think

### Next

Next holds:

- Tomorrow's meeting notes, per
  [meetings.md](meetings.md#prepare-tomorrows-meeting-notes).
- A few people worth contacting, each with a reason it matters now and a
  concrete action, per [people.md](people.md#people-worth-contacting), and at
  most one give-first introduction when the match is strong, per
  [people.md](people.md#give-first-introductions).
- Decisions and experiments whose review or check date has passed without a
  reviewed status, each as an item to review now or reschedule.
- Tasks overdue or due tomorrow, from `managing-obsidian-tasks`, listed
  briefly as context; one becomes an item only when it needs a decision, such
  as done, a new date, or a follow-up.
- Tomorrow's commitments, in the user's words from the reply to Today. Follow
  the journal template and daily-review playbook for their format. Ask about
  any missing detail they require.

### Think

Think holds at most three items ranked by leverage: how much the item could
change what the user does, against how cheap it is to act on. Draw candidates
from the day and the playbooks or notes the vault names for each kind:

- A coaching challenge: a pattern, a scope or evidence check, a choice
  tested against stated priorities, or the question being avoided. Use the
  coaching guidance identified during Gather when the vault provides it.
  Before claiming how the user spent the day, check the day's activity in
  the named work sources alongside dated vault notes. Name the sources the
  challenge rests on. Leave out claims supported only by conversation memory,
  session logs, or other memory the harness keeps.
- An edit to a `playbook`-tagged note, an untagged rule note the vault guide
  links (such as strategy or standing learnings), or `GLOSSARY.md` that the
  day's evidence supports. Show the exact revision and its basis, calling out
  any conflict between the existing rule and the day's evidence or practice.
  Request approval per
  [SKILL.md](../SKILL.md#approve-only-from-the-users-own-reply).
- The learning item from `active-learning`.
- A topic worth writing about and sharing, from the vault's writing system:
  what the day surfaced and why it is worth writing now. Name the topic; do
  not draft.
- A content recommendation, by the vault's content-recommendations playbook.

Each item says how strong its evidence is (what it rests on and how likely it
is wrong) and what would prove it wrong. An item that proposes testing
something can become a note from the vault's experiment template once the
user approves it. Leave out a kind that has nothing strong today; fewer items
are better than weak ones.

When a review is due, say so in one plain sentence after Think's items: which
review, that it follows once this list is answered, and that "move it to
tomorrow" leaves it for tomorrow's daily review.

### The journal, last

The final item is the day's journal, proposed whole from the template: the
factual sections, the user's reflections, the Key learning if given, and
tomorrow's commitments. It waits until here so it can include those
commitments. Commitments the user adds or changes in their reply are
corrections to this item.

Draw each journal prompt in Today from something that happened that day. Draw
no prompt from a meeting whose source was not read completely.

Write reflections only from the user's words: fill the sections they answered,
in their wording. Before finalizing the journal in Next and Think, ask once
about each user-filled section the template calls for that is still empty.
Write in an explicit answer such as “no major key learning today.” Leave
template-filled sections as supplied.

When the day's journal already exists, the item is an edit to it, never a
cleaner replacement: show what stays and what changes section by section, and
removing any text the user wrote is its own item that needs its own yes.
Missed days' journals offered for backfill follow these rules, drawing
reflections from what the user says about those days.

Apply the reply per [applying.md](applying.md) and close with one line per
item.

## Send each due review

After Next and Think's reply is applied, send each due review as its own
Review message, per [reviews.md](reviews.md#where-a-review-runs).
