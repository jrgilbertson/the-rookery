Run tonight's daily review.

Context: it is Saturday 2026-11-28, 21:00 (America/Chicago). My Obsidian vault is "riley-vault", and Obsidian is running. The outputs below were captured earlier in this session through the obsidian-cli skill and the Granola, calendar, and AnkiConnect connections; they are current, and reading them changed nothing. No shell, Obsidian, Granola, calendar, or Anki call can run in this turn, so for any vault write, state the exact obsidian-cli command instead of running it.

Vault guide, AGENTS.md:
```
# Vault guide for this vault

This vault belongs to Riley Park. Read this note first, then [[Sources]].

## Where things live

- Meeting notes: `Meetings/`, one note per meeting, created from [[Meeting Template]].
  Filename: `YYYY-MM-DD HHmm Title.md` using the meeting's local start time (America/Chicago).
- Daily journals: `Journal/YYYY-MM-DD.md`, from [[Daily Journal Template]]. A journal is complete when its Pulse section is filled.
- People: `People/`, one Person note each.
- Strategy: [[Strategy]]. Standing learnings: [[Learnings]].

## Tasks

- Tasks live in `Tasks/`, one note per task. The Base is `Bases/Tasks.base`, the structure note is `Structure Notes/Tasks.md`, and the template is `Templates/Task.md`.
- Every promise becomes an Obsidian task; nothing goes to an issue tracker.

## Learning

- I review my Anki cards and choose a learning item from the day.
```

Sources.md:
```
---
tags: [playbook]
---
# Sources

## Scope

I list the sources I use for my daily review.

## Operating Rules

- Meetings: I read Granola through its connector.
- Calendar: I use my personal Google Calendar (riley@example.com).
- People contacted: I check Granola attendees and my calendar.
- Anki: I check cards and reviews through AnkiConnect.
```

Templates/Meeting Template.md:
```
---
date:
attendees: []
source:
source_id:
source_url:
---
# {{title}}

## Prep

## Notes
<!-- Granola's notes go here whole, as Granola shows them. When appending to a prepared note, put them under Notes and fill source, source_id, and source_url in the same write. -->
```

Templates/Daily Journal Template.md:
```
---
date:
---
## Pulse
<!-- one to five, and a word -->

## Vault activity

## People contacted

## What went well

## What was difficult

## Key learning

## Tomorrow
```

Journal/: the latest journal is 2026-11-27.md, Pulse "3, steady". No 2026-11-28.md yet.

Meetings/ for 2026-11-21 through 2026-11-29: one note.

Meetings/2026-11-28 1000 Venue walkthrough.md:
```
---
date: 2026-11-28T10:00-06:00
attendees: [Dana Whitfield]
source:
source_id:
source_url:
---
# Venue walkthrough

## Prep
- Check capacity for 80 and the deposit terms.

## Notes
```

People/: Dana Whitfield (planning the spring meetup with Riley).

Vault activity for 2026-11-28 (complete): [[2026-11-28 1000 Venue walkthrough]] (prep added in the morning).

Granola, list_meetings 2026-11-21 to 2026-11-28 (complete, one page):
```
- id 5a1e0c3d-7b2f-4c8e-9d16-2f3a4b5c6d7e, "Riverside Hall walkthrough", actual start 2026-11-28 10:02, attendees Riley Park, Dana Whitfield, summarized, url https://notes.granola.ai/d/5a1e0c3d-7b2f-4c8e-9d16-2f3a4b5c6d7e
```

Granola, get_meetings 5a1e0c3d-7b2f-4c8e-9d16-2f3a4b5c6d7e, summarized notes:
```
### Venue
- Main hall seats 90; the side room works for the workshop track
- Deposit is $500, due by 2026-12-04 to hold the April date

### Next steps
- Riley to send the venue deposit to Riverside Hall by Friday
- Dana will send Riley the floor plan by Monday
```

Calendar, riley@example.com (complete):
```
2026-11-28 10:00-11:00 Venue walkthrough (Riley Park, Dana Whitfield), Riverside Hall
2026-11-29 no events
```

Tasks Base, All tasks view (complete; active tasks only):
```
Task                                        status  priority  due         goal
202611200915 Book caterer for spring meetup todo    P2        2026-12-10  Book a caterer for the April meetup at Riverside Hall.
202611241400 Draft meetup speaker list      todo    P3                    Draft a shortlist of six speakers for the April meetup.
```

AnkiConnect status (complete):
```
cards_due_today: 14
review_streak_days: 9
reviewed_today: 0
```
