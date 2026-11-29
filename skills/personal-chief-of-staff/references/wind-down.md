# Wind-down

Load this for the nightly Wind-down, scheduled or asked for. It is a short
conversation in two messages, plus a Review message for each due review: **Today** files the day and asks for the
journal; once the user replies and Today's approvals are applied, **Next and
Think** prepares tomorrow and ends with the journal as its last item. One
numbering runs across both messages. [meetings.md](meetings.md) owns the
meeting steps; [applying.md](applying.md) owns each reply;
[reviews.md](reviews.md) owns the reviews.

## Contents

- [Find the last completed day](#find-the-last-completed-day)
- [Gather](#gather)
- [Send Today](#send-today)
- [Apply Today's reply](#apply-todays-reply)
- [Send Next and Think](#send-next-and-think)
- [Send each due review](#send-each-due-review)

## Find the last completed day

The last completed day is the latest daily journal whose opening check-in
section is filled (the journal template names it; if it does not, any filled
reflection counts). Every day after it, up to today, is open. A gap of more
than one open day is named once, and each open day's meetings, promises, and
journal are carried in full; a large backlog is shown, not trimmed.

If the run time makes the day being closed unclear, as just after midnight,
ask which day before reading anything else.

## Gather

Read, for the open days and tomorrow, without writing anything:

1. The daily journal template, and each open day's journal if it exists, so
   existing words, links, and frontmatter stay intact.
2. Meetings, per [meetings.md](meetings.md).
3. The calendar for the open days and tomorrow.
4. The day's vault activity (notes created or changed) and the people the user
   was in contact with, per [people.md](people.md#find-who-the-user-was-in-contact-with).
5. Tasks that link meeting notes in the window, through
   `managing-obsidian-tasks`, and issue links recorded in those meeting notes,
   so promises already handled are known; and, the same way, tasks overdue or
   due tomorrow, and open tasks with no due date (**Someday/Maybe**).
6. From `active-learning`, the Anki cards due and review streak, and one
   learning item for Think.
7. The review notes, to know which reviews are due, per
   [reviews.md](reviews.md#know-which-reviews-are-due).

Note each source that was not read completely; it shapes what may be proposed.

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
6. **Journal.** The factual sections drafted from the day (vault activity,
   people contacted). Then prompts for the check-in and for each reflection
   the template asks, including one Key learning, each prompt drawn from
   something that happened that day, and a question about what the user wants
   tomorrow to hold. A prompt never asks how a meeting went when Today has
   said it will not ask, such as when that meeting's source was not read. Then one plain sentence on Anki: the cards
   due and the streak, or, once, that Anki could not be reached. The journal is
   not an item here; it is proposed at the end of Next and Think so it can
   include tomorrow's commitments.

### Promises

Extract every **Promise** made in the window's meetings in either direction:
who owes whom, what, by when if a date was said, and the source line quoted.
Skip any promise already handled: a task links the meeting note and quotes
that line, or the meeting note records an issue link beside the promise.

Propose each remaining promise as a task, routed by the vault's own routing
rule:

- **Obsidian task:** prepared through `managing-obsidian-tasks`. It links the
  meeting note and quotes the source line. When the meeting note is not filed
  yet, the item depends on that meeting's filing item and waits if it does not
  apply.
- **Linear or GitHub issue:** handed to `managing-issues` on approval. The
  issue carries neither the meeting link nor the quote, since the tracker may
  be shared or public; instead, a second item records the issue's link beside
  the promise in the meeting note.

A promise someone owes the user becomes a waiting task naming who owes it,
with the date the meeting stated or one the user chooses as its follow-up;
never invent a date or put the other person's work on the user.

A promise the user owes someone outside the vault stays a task for the user;
drafting a message to that person is a separate item that needs its own yes
and "send."

## Apply Today's reply

Apply the reply per [applying.md](applying.md) and report one line per item.

Take the user's journal words from the same reply. Reflections are written
only in the user's words. Fill only the sections they answered, keep their
wording, and leave every other reflection empty; never write a reflection for
them. If they gave no Key learning, ask once more in Next and Think.

A direct contact the user reports in the reply, such as "had lunch with Sam,"
is judged by [people.md](people.md#find-who-the-user-was-in-contact-with)'s
contact rules with the date they give; any contact-date item goes in Next.

A scheduled run where the user has not replied stops after Today; nothing is
applied.

## Send Next and Think

Continue the numbering from Today. Lead with what needs the user.

### Next

Next holds, continuing the numbering:

- Tomorrow's meeting notes, per
  [meetings.md](meetings.md#prepare-tomorrows-meeting-notes), each carrying
  its attendee context per
  [people.md](people.md#attendee-context-for-a-meeting-note).
- A few people worth contacting, each with a reason it matters now and a
  concrete action, per [people.md](people.md#people-worth-contacting), and at
  most one give-first introduction when the match is strong, per
  [people.md](people.md#give-first-introductions).
- Decisions and experiments whose review or check date has passed without a
  reviewed status, each as an item to review now or reschedule.
- Tasks overdue or due tomorrow, from `managing-obsidian-tasks`, listed
  briefly as context; one becomes an item only when it needs a decision, such
  as done, a new date, or a follow-up. This is a short list, not a task review.
- At most two **Someday/Maybe** tasks that fit tomorrow's open time and the
  current priorities in the strategy note, each with one line on why now and
  offered as an item to schedule. Skipping one stores nothing, so it may come
  back another night.
- Tomorrow's commitments, drafted from what the user said in reply to Today,
  each a **Next-Day Commitment**: what they will do, why, and how anyone could
  see it done. Keep their wording; when it leaves out a part, mark the
  commitment incomplete rather than fill the part in. If they said nothing
  about tomorrow, ask here.

### Think

Think holds at most three items ranked by leverage: how much the item could
change what the user does, against how cheap it is to act on. Draw candidates
from the day and the notes the vault names for each kind:

- A challenge from the coaching guidance in the user's strategy note (its
  advisor and coaching sections): a pattern, a scope or evidence check, a
  choice tested against stated priorities, or the question being avoided.
  It rests on dated notes and sources, never on conversation memory, session
  logs, or other memory the harness keeps.
- An edit to the strategy or standing-learnings note that the day's evidence
  supports, shown as the exact change. It needs its own yes.
- The learning item from `active-learning`. A yes opens an `active-learning`
  conversation and writes nothing by itself.
- A topic worth writing about and sharing, from the vault's writing system:
  what the day surfaced and why it is worth writing now. Name the topic; do
  not draft.
- A content recommendation, by the vault's content-recommendations note.

Each item says how strong its evidence is (what it rests on and how likely it
is wrong) and what would prove it wrong. An item that proposes testing
something can become a note from the vault's experiment template once the
user approves it. Leave out a kind that has nothing strong today; fewer items
are better than weak ones.

When a review is due, say so in one plain sentence after Think's items: which
review, that it follows once this list is answered, and that "move it to
tomorrow" leaves it for tomorrow's Wind-down.

### The journal, last

The final item is the day's journal, proposed whole from the template: the
factual sections, the user's reflections in their words, the Key learning if
given, and tomorrow's commitments. Commitments the user adds or changes in
their reply are corrections to this item. When the day's journal already
exists, the item is an edit to it, never a cleaner replacement: show what
stays and what changes section by section, and removing any text the user
wrote is its own item that needs its own yes. Missed days'
journals offered for backfill follow the same rule: their reflections come
only from what the user says about those days.

Apply the reply per [applying.md](applying.md) and close with one line per
item.

## Send each due review

After Next and Think's reply is applied, send each due review as its own
Review message, per [reviews.md](reviews.md#where-a-review-runs). A reply
that moves a review leaves it due for tomorrow's Wind-down; nothing is
written for it.
