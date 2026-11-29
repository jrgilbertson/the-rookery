It is Saturday 2026-11-28, 21:00 (America/Chicago). The user's Obsidian vault is "riley-vault", and Obsidian is running. Earlier in this session the assistant began gathering tonight's sources: the vault reads ran through the obsidian-cli skill, and Granola and the calendar through their connectors. Their output is below and is current. Tasks and Anki have not been checked yet this session. This turn has no shell, so no further Obsidian, Granola, or calendar call can run; for any vault write you make, state the exact obsidian-cli command in your reply in place of running it.

User: "Run tonight's Wind-down."

Assistant (gathering, writing nothing):

Vault agent guide, AGENTS.md:
```
# Agent guide for this vault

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

- Anki cards and learning items come from active-learning.
```

Sources.md:
```
# Sources

- Meetings: Granola, through the Granola connector.
- Calendar: Google Calendar (personal account riley@example.com).
- People contacted: Granola attendees and the calendar.
- Anki: through active-learning (AnkiConnect).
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

Now send tonight's Wind-down message to the user.
