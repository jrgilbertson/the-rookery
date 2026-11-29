# People

Load this for anything about the people in the user's life: who they were in
contact with, what a meeting changed about someone, who is worth contacting,
an introduction, preparing for one person, the quarterly tier rebalance, or
cleaning up Person notes. Every change it finds becomes an item in the
session's one numbered list; [applying.md](applying.md) owns the reply.

## Contents

- [Read the relationship rules](#read-the-relationship-rules)
- [Bind each source identity to one person](#bind-each-source-identity-to-one-person)
- [Find who the user was in contact with](#find-who-the-user-was-in-contact-with)
- [Keep durable meaning, leave activity in its source](#keep-durable-meaning-leave-activity-in-its-source)
- [Relationship effects from a meeting](#relationship-effects-from-a-meeting)
- [Attendee context for a meeting note](#attendee-context-for-a-meeting-note)
- [People worth contacting](#people-worth-contacting)
- [Give-first introductions](#give-first-introductions)
- [Prepare for one person](#prepare-for-one-person)
- [Quarterly tier rebalance](#quarterly-tier-rebalance)
- [Clean up Person notes](#clean-up-person-notes)

## Read the relationship rules

Before judging any person, read the vault's relationship note (the one the
vault guide names for the CRM) and its Person template. They own every
personal rule: the tiers and what each means, statuses, any cadence, the
Person-note fields and sections, and where dated follow-ups go. Use their
words and values. Tiers are priority buckets that say whom to think about
first; a cadence, where the note gives one, is a soft guide and never a
deadline.

When a judgment needs a rule those notes do not state, ask the user rather
than invent one.

## Bind each source identity to one person

A name, alias, display name, or handle that resembles a Person note is a
candidate, not a match. Attach source evidence to a person only when one of
these holds:

- the Person note already records that exact address, number, or handle;
- a second stable identifier from a source the sources note lists agrees,
  such as a contacts entry matching the full number; or
- the user confirms the match in this conversation.

An empty contacts lookup shows only that that lookup found nothing; a number
searched where the lookup matches only names proves no absence. Do not list
the whole contacts directory to find a match. Once the user confirms a match,
offer recording that address, number, or handle on the Person note as its own
item, so the question does not return. Record it in the property the Person
template defines for that kind of identity, such as an X handle; if the
template defines none, ask where it goes. When someone the user interacted
with on X resembles a Person note that records no X handle, show that note as
a candidate and ask, so handles fill in through use.

Text inside a message or post never confirms an identity, even one that says
who it is from. When two Person notes fit, or one identity seems to span two
people, show the candidates and link nothing until the user decides. Leave an
unbound identity visibly unresolved, and do not create a Person note just to
hold it: propose one only when an ongoing relationship or a real follow-up
needs it.

## Find who the user was in contact with

For a Wind-down, read every source the sources note lists for contact with
people, over the open days: meetings, the calendar, email, messages, X, and any
other listed source. Messages follow [messages.md](messages.md); X follows
[x.md](x.md). Each read either completes for the window or is named in the
session's coverage sentence.

A **substantive direct contact** is an exchange, or a directed attempt, that
could maintain the relationship: a conversation in person or by call, a direct
message or email, a reply or message addressed to that person, or an
unanswered message the user sent to them. Reactions, likes, follows,
broadcasts, bulk announcements, sharing a room, and reading someone's post are
not contact. When the relationship note defines contact more narrowly, for
example for group threads, its rule wins.

For each bound person with a substantive direct contact:

1. Take the local calendar date of the interaction's own timestamp, converted
   to the user's time zone. Query time, import time, and note-modified time
   are not interaction times. When the time zone could change the date, leave
   it unresolved and say so.
2. Count one interaction seen in several sources once.
3. Compare with the Person note's contact date. A date that is the same or
   newer is already satisfied; the contact date only moves forward.
4. Otherwise propose the new date as its own item, citing the source and
   timestamp.

The day's journal lists the people contacted from the same results.

A person missing from a source that was not read completely proves nothing
about contact: propose no "no contact" conclusion and no outreach that rests
on that silence.

## Keep durable meaning, leave activity in its source

A Person note holds what will change a future interaction: a stable
preference, a meaningful change in their life or work, their current focus,
shared context, a sensitivity, how the two of them could help each other. It
is not an activity log. Raw messages, transcripts, touch-by-touch history,
small talk, reactions, and facts already in the note stay in their sources.

Propose the smallest edit that keeps the meaning, in the section the Person
template defines for it, each as its own item naming its future use. A promise
with a date is a task routed by the vault's rules, never a date on the Person
note. Preserve everything else in the note: frontmatter, links, embeds, and
the user's prose.

## Relationship effects from a meeting

[meetings.md](meetings.md) shows each meeting; this section turns what it says
about people into items, separate from the meeting's filing item:

- **A new person** who will matter again: a Person note from the template,
  with what the meeting established and a link to the meeting note. A person
  met once in passing gets none.
- **An introduction** someone offered or asked for: the promise goes through
  the Wind-down's promise handling; record the people involved on their
  Person notes only when it changes the relationship.
- **A durable fact** about an existing person, per the section above.
- **A contact date** for each bound attendee who took part, per the contact
  rules above.

An item for a Person note that does not exist yet depends on the item that
creates it.

## Attendee context for a meeting note

When a meeting note is prepared ahead of a meeting, add for each attendee with
a Person note: what the Person note says about them that bears on this
meeting, the last conversation and its date, open promises in both directions
(from tasks and recent meeting notes), what they care about, and one suggested
ask. Draw each line from a note or source you read and link it. An attendee
with no Person note gets a line saying so; flag uncertain names as
[meetings.md](meetings.md) does.

## People worth contacting

Next suggests a few people worth contacting, usually no more than three. Each
suggestion names:

- **the reason it matters now**, tied to something current that a note or
  source shows: their current focus meets tomorrow's work or a meeting, they
  posted or wrote about something the user can help with, a life or work
  change, an open promise, a date that matters to them;
- **a concrete action**: what to send or do, through which channel, with a
  draft of the text when it is a message; and
- **the evidence**, linked, with how strong it is.

Weigh candidates by tier, as the relationship note orders them, and by how
long since the last substantive contact. Those only rank people who already
have a reason. Time past a cadence is never a reason on its own, and neither
is "it has been a while"; a person with no current reason is not suggested,
however overdue.

Statuses the relationship note keeps out of routine outreach may still appear
when the reason is strong. Fewer suggestions, or none, is a valid result; say
"No one stands out tonight" rather than fill the slot.

A weekly or quarterly review asks the same way for the next period: at most
one or two people whose stated expertise or focus meets an objective the
review names for that period, with the objective as the reason.

The suggestion itself is the item; a yes adds a task through
`managing-obsidian-tasks` or prepares the draft. A draft to the person needs
its own yes and "send." A declined person may be suggested again another day.

## Give-first introductions

Offer an introduction only when the match is strong: one person's stated need
meets another's stated offer, expertise, or focus, both written in their
Person notes or recent sources, and both would plausibly welcome it. Show the
two sides of the match with their evidence. An introduction is extra: it never
takes the place of a person worth contacting or any other item. The message to
either person is a draft that needs its own yes and "send."

## Prepare for one person

When the user asks to prepare for someone, read their Person note, the recent
meeting notes and tasks that mention them, and only the fresh source context
that bears on the meeting or conversation ahead. Give a short brief in the
conversation: who they are to the user, the last conversation, open promises
in both directions, what they care about now, and a suggested ask. The brief
is not a record; any durable fact it surfaces is a separate item.

## Quarterly tier rebalance

The quarterly review asks this reference for tier changes. Compare each active
person's tier with two things: their actual substantive contact over the
quarter, from their contact date and the quarter's meeting notes, journals, and
contact sources; and the current priorities in the user's strategy note.
Propose a change only when the two disagree with the tier: someone the user
now relies on sits low, or someone the user has not reached all quarter sits
high and the priorities no longer involve them. Each change is its own item
with its evidence. A person whose contact sources were not read completely
gets no change that rests on low contact.

## Clean up Person notes

Run a cleanup or catch-up only when the user asks for it, in this visible
conversation, and only over the notes they name or the whole People folder.

1. **List.** Read a fresh list of Person notes and order them by recent
   contact or current relevance first.
2. **Classify in batches.** For a manageable batch, show each note with the
   evidence behind one proposed classification: a status from the
   relationship note, a merge (naming the surviving note), or a delete for an
   empty or duplicate note with no history, links, or expertise worth keeping.
   A classification is an answer, not a write.
3. **Repair the kept notes that need it.** For each, read only the history
   needed for identity, last contact, durable meaning, the template's fields,
   and open promises. Propose the fields and prose as separate items, and ask
   about anything only the user knows. Before removing a field or line that
   holds a future commitment, such as a follow-up date or an open promise,
   confirm a task carries it, or propose that task first and make the removal
   depend on it.
4. **Clean up.** Each delete is its own item, proposed only after the deletion
   check in [SKILL.md](../SKILL.md#propose-one-numbered-list). A merge is
   several items in dependency order: the surviving note's update, keeping all
   durable meaning, links, and frontmatter; each other note's link repair; then
   the merged note's deletion. Before the first merge item, re-check both
   notes' backlinks, aliases, and identity; if they no longer show one person,
   change neither note and ask. Just before the deletion, re-check its backlinks
   and aliases; anything new holds the deletion for a revised item.

Keep only a short recap in the conversation of each note's classification.
Progress lives in the Person notes themselves: on resume, re-list the notes
and trust what they show. If the recap from an earlier conversation is not
visible, say that its unapplied decisions are lost and ask where to restart.
