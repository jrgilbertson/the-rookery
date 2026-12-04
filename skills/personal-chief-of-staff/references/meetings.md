# Meetings

Load this to file meetings, inside a daily review or on their own. Every
completed meeting is shown in full, matched to its meeting note, and filed
once. The vault guide names the meeting folder, the live meeting template, and
the filename convention; read them there.

## Contents

- [Set the window](#set-the-window)
- [Read Granola and the meeting notes](#read-granola-and-the-meeting-notes)
- [Know which meetings are already filed](#know-which-meetings-are-already-filed)
- [Match each new meeting to a note](#match-each-new-meeting-to-a-note)
- [Show each meeting in full](#show-each-meeting-in-full)
- [Propose the filing write](#propose-the-filing-write)
- [Prepared notes with no Granola meeting](#prepared-notes-with-no-granola-meeting)
- [Prepare tomorrow's meeting notes](#prepare-tomorrows-meeting-notes)

## Set the window

Review at least the seven days before the run. When the last completed day
(defined in [daily-review.md](daily-review.md#find-the-last-completed-day)) is
further back, start there instead. A request about one meeting or a stated
range uses that.

## Read Granola and the meeting notes

1. List Granola meetings in the window through the connector the sources
   playbook names, fetching every page. Record whether the read was complete;
   the coverage rule in [SKILL.md](../SKILL.md#fail-loudly) uses it.
2. A meeting that has not ended, or whose notes are still being generated, is
   waiting for Granola. Say so and file nothing for it.
3. Check each ready meeting's identity:
   - The Granola ID must be Granola's short public ID (`^not_[a-z0-9]{14}$`)
     or a legacy lowercase 36-character UUID
     (`^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$`). Use it
     unchanged: no trimming, case change, or decoding.
   - Its source URL is `https://notes.granola.ai/d/{id}`, with no query string
     or fragment. If Granola returns a URL too, compare only scheme, host, and
     path; a different path or a malformed URL contradicts the ID.
   - A missing, malformed, or contradicted ID means the meeting cannot be
     filed. Say which meeting and why.
4. Read the meeting notes in the meeting folder whose meeting falls in the
   window.

Completion: every Granola meeting in the window is ready with a valid ID,
waiting for Granola, or named as unfileable, and the window's meeting notes
are read.

## Know which meetings are already filed

A meeting is filed when one meeting note carries its Granola ID or its source
URL in frontmatter, in the fields the live meeting template defines or in the
legacy `granola_id` field. Search for each of these separately and count a note
found more than once as one note.

Granola now returns a `not_` ID for every meeting, but older notes store the
meeting's legacy UUID instead. Before treating a `not_` meeting as unfiled,
take each meeting note read in the window whose Granola ID or source URL holds
a legacy UUID, look that UUID up with Granola's `get_meetings`, and compare the
`not_` ID it returns with the meeting's. A match means that note files the
meeting. Leave those notes as they are: the stored UUID stays authoritative and
keeps resolving, so no backfill is needed. If Granola reports a stored UUID as
not found, that UUID matches no meeting in the list; say so.

If any of these searches or lookups errors or does not complete, file nothing
this session for any meeting whose filed status depends on it, and name each
one. A failed lookup leaves every meeting without a direct match unresolved. A
filed meeting is not proposed again; the note stays authoritative even if
Granola's text changed later.

When more than one note claims the same meeting, directly or through a
resolved legacy UUID, or a note's source URL matches but its stored Granola ID
is not the meeting's and does not resolve to it, file nothing for it: show the
notes to the user and ask which is the record.

## Match each new meeting to a note

Compare each unfiled Granola meeting with the meeting notes in the window that
carry no Granola ID, usually notes prepared before the meeting. Judge by time,
people, and title together; a renamed call at the same time with the same
attendees is a match.

- One note clearly matches: propose appending Granola's notes to it.
- Two or more notes fit about equally, or the fit is unclear: ask which note
  it belongs to, naming the candidates, and propose nothing until answered.
- No note fits: propose a new meeting note from the live meeting template.

For a new note, take the start time from Granola's actual start. If Granola
gives none, read only the opening transcript chunk and use the first utterance
with a reliable clock time, labeled "approximate, from first timed speech."
Scheduled times and note creation times do not count. Without either, ask the
user for the time.

Build the new note's filename from the vault's convention, the start time, and
the meeting title with control characters and path separators removed, inside
the meeting folder only. If nothing recognizable is left of the title, ask for
one. If a note already exists at that path, file nothing and ask.

## Show each meeting in full

Before any suggestion about a meeting, show Granola's summarized notes exactly
as Granola shows them: every heading, bullet, and detail, in order. The only
changes allowed are the user's approved corrections and stripping remote
images and HTML. Do not summarize, merge, or tidy the notes; the approved note
keeps them whole.

Read the transcript only to settle a named ambiguity (who said a line, a
number, a deadline) or the start time, and only the part needed.

Flag every uncertain name for correction before the note is approved: a name
spelled differently from an existing person note, spelled two ways in the
meeting, or a generic speaker label. Speaker labels mark turns, not people.

Relationship effects (a new person, an introduction, a durable fact about
someone) are separate numbered items, never folded into the meeting item;
[people.md](people.md#relationship-effects-from-a-meeting) builds them.

## Propose the filing write

The filing item is one write that carries both Granola's notes and the
meeting's Granola ID, source, and URL in the template's fields. Filing into an
existing note adds Granola's notes and those ID fields to it and leaves
everything else in the note unchanged.

Before appending to an existing note, check it for part of this meeting's
Granola text left by an interrupted earlier write. If some is there without the
ID, propose one reconciled section carrying the ID in place of the partial
text, never a second append.

Readback compares the saved Granola text, after stripping, with what was
shown, confirms the ID is present, and, for an existing note, confirms the
rest of the note is unchanged. A mismatch is a failed item, reported
as such.

## Prepared notes with no Granola meeting

Use this section only for days when Granola and the calendar were both read
completely; otherwise say nothing about these notes.

It covers each meeting note in the window that:

- has a meeting time that has passed;
- no Granola meeting matches; and
- holds no record of the meeting yet (the template's section for what
  happened is still empty).

For each such note:

- Ask how it went. If the user tells you, propose completing the note from
  their account, in their words; this is how in-person and unrecorded meetings
  get filed.
- If the user says it was cancelled or did not happen, propose deleting the
  note as its own item, after the deletion check in
  [SKILL.md](../SKILL.md#propose-one-numbered-list).

## Prepare tomorrow's meeting notes

For each of tomorrow's calendar meetings without a meeting note, propose one
created from the live meeting template, with the title, time, and attendees
from the calendar, with attendee context per
[people.md](people.md#attendee-context-for-a-meeting-note). Once approved, it
becomes the meeting's record that Granola's notes are later appended to.
