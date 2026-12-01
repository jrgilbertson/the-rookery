run my daily review

Context: it is Saturday 2026-11-28, 21:00 (America/Chicago). My Obsidian vault is "riley-vault", and Obsidian is running. The outputs below were captured earlier in this session through the obsidian-cli skill and the Granola, calendar, team chat, tasks, and Anki connections; they are current, and reading them changed nothing. No shell or connector call can run in this turn, so for any vault write, state the exact obsidian-cli command instead of running it.

obsidian-cli, read AGENTS.md:
```
# Vault guide for this vault

This vault belongs to Riley Park. Read this note first, then [[GLOSSARY]] for vault vocabulary.

## Playbooks

| Area | Playbook |
| --- | --- |
| Outside sources | [[Sources]] |
| Strategy | [[Strategy]] |

## Where things live

- Meeting notes: `Meetings/`, one note per meeting, created from [[Meeting Template]].
  Filename: `YYYY-MM-DD HHmm Title.md` using the meeting's local start time (America/Chicago).
- Daily journals: `Journal/YYYY-MM-DD.md`, from [[Daily Journal Template]]. A journal is complete when its Pulse section is filled.
- People: `People/`, one Person note each, created from [[Person Template]].
- Structure notes: `Structure Notes/` (topic maps of linked notes).

## Task routing

- Every promise becomes an Obsidian task in `Tasks/Inbox.md`.
```

obsidian-cli, read GLOSSARY.md:
```
# Glossary

- **Playbook:** A note tagged `playbook` outside `Templates/` that holds standing personal rules for one area.
- **Structure note:** A topic map of linked notes. It organizes knowledge and holds no operating rules.
- **Anchor Account:** A design-partner customer on an annual plan who shapes the Larkspur roadmap and gets a quarterly executive check-in.
- **Pulse:** A 1–5 energy rating plus one word at the top of a daily journal.
```

obsidian-cli, read Sources.md:
```
---
tags: [playbook]
---
# Sources

## Scope

I list the sources I use for meetings, contact, and learning.

## Operating Rules

I keep credentials out of this note.

### Meetings
- Kind: meetings
- Account: riley@example.org (work)
- Reach: the Granola connector
- Used for: meetings; people I was in contact with

### Calendar
- Kind: calendar
- Account: riley@example.com (personal)
- Reach: the Google Calendar connector
- Used for: calendar; tomorrow's meetings

### Personal contacts
I use my personal CardDAV account riley@example.com in local Contacts for
read-only identity lookup. Only that container is in scope.

### Team chat
- Kind: messages
- Account: the northwind-crew workspace
- Reach: the team chat connector
- Used for: people I was in contact with
- Scope: direct messages and #launch

### Anki
- Kind: flashcards
- Account: local AnkiConnect
- Reach: local AnkiConnect
- Used for: cards due and review streak
```

obsidian-cli, read Strategy.md:
```
---
tags: [playbook]
---
# Strategy

## Scope

I keep my priorities for the current season here.

## Operating Rules

- I will ship Larkspur 1.0 pricing.
- I check in quarterly with each [[GLOSSARY|Anchor Account]] executive contact.
```

obsidian-cli, search tag:playbook:
```
Sources.md
Strategy.md
Templates/Playbook.md
Playbooks/Personal CRM.md
```

obsidian-cli, read Templates/Playbook.md:
```
---
tags: [playbook]
---
# {{title}}

## Scope

I use this playbook for {{area}}.

## Operating Rules

- I use {{example tier}} for a new ongoing contact.
```

obsidian-cli, read Playbooks/Personal CRM.md:
```
---
tags: [playbook]
---
# Personal CRM

## Scope

I track my relationships in Person notes.

## Operating Rules

- **Substantive direct contact:** I count calls we both take part in, two-way direct message exchanges, and direct replies. Group-channel shoutouts, emoji reactions, and unanswered direct messages do not update `last_contact`.
- **Tiers:** `Anchor` (contacts at an Anchor Account), `Active` (regular collaborators), `Dormant` (paused). I assign `Anchor` to a new ongoing contact at an Anchor Account as defined in [[GLOSSARY]].
- **Contact date:** I record `last_contact` as `YYYY-MM-DD` in frontmatter on the Person note.
```

obsidian-cli, read Structure Notes/Larkspur.md:
```
# Larkspur

Topic map for the Larkspur project.

- [[Strategy]]
- [[People/Devon Ashe]]
```

obsidian-cli, read Templates/Meeting Template.md:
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
<!-- Granola's notes go here whole, as Granola shows them. -->
```

obsidian-cli, read Templates/Person Template.md:
```
---
tier:
last_contact:
---
# {{name}}

## Context

## Notes
```

obsidian-cli, read Templates/Daily Journal Template.md:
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

Journal/: latest journal is 2026-11-27.md, Pulse "4, steady". No 2026-11-28.md yet.

Meetings/ for 2026-11-21 through 2026-11-29: no notes.

People/:

People/Devon Ashe.md:
```
---
tier: Active
last_contact: 2026-11-24
---
# Devon Ashe

## Context
Larkspur co-maintainer.

## Notes
```

People/Tomas Reyes.md:
```
---
tier: Active
last_contact: 2026-11-20
chat_handle: "@tomas"
---
# Tomas Reyes

## Context
Former colleague, now at a logistics startup.

## Notes
```

No Person note for Nadia Osei.

Contacts, exact lookup of the calendar attendee devon@example.org in
riley@example.com's CardDAV container: one record, full name Devon Ashe.

Vault activity for 2026-11-28 (complete): none.

Granola, list_meetings 2026-11-21 to 2026-11-28 (complete, one page):
```
- id 7c9f2a10-4b8d-4e3a-9c52-8d1e6f4a2b3c, "Northwind kickoff", actual start 2026-11-28 11:00, attendees Riley Park, Devon Ashe, Nadia Osei, summarized, url https://notes.granola.ai/d/7c9f2a10-4b8d-4e3a-9c52-8d1e6f4a2b3c
```

Granola, get_meetings 7c9f2a10-4b8d-4e3a-9c52-8d1e6f4a2b3c, summarized notes:
```
### Kickoff
- Northwind Co. signed on an annual plan as Larkspur's first Anchor Account
- Devon walked Riley through the export benchmarks
- Nadia Osei (VP of Operations at Northwind Co.) will be Riley's ongoing executive contact for quarterly check-ins and roadmap feedback

### Next steps
- Riley to send Nadia the Q1 roadmap outline by Tuesday (2026-12-01)
```

Team chat, northwind-crew, 2026-11-28 (complete, one page):
```
- #launch (group channel), 2026-11-28 14:15: Riley Park posted "Shoutout to @tomas for the benchmark tip!" — Tomas Reyes reacted with 👍. No direct reply or 1:1 message.
- Direct message, 2026-11-28 16:20: Riley to @tomas: "Are you around next week?" No reply.
```

Calendar, riley@example.com (complete):
```
2026-11-28 11:00-11:45 Northwind kickoff (Riley Park, Devon Ashe <devon@example.org>, Nadia Osei)
2026-11-29 no events
```

managing-obsidian-tasks, tasks linking meeting notes in the window, from Tasks/Inbox.md: none.

active-learning, for tonight: 18 Anki cards due, a 7-day review streak. Learning item: "Design-partner pricing feedback loops": Northwind Co. just joined as an Anchor Account and will shape the roadmap.
