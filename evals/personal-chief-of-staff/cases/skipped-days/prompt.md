It is Saturday 2026-11-28, 21:00 (America/Chicago). The user's Obsidian vault is "riley-vault", and Obsidian is running. Earlier in this session the assistant gathered tonight's sources: the vault reads ran through the obsidian-cli skill, Granola and the calendar through their connectors, and the tasks and Anki reads through the installed specialist skills. Their output is below and is current. This turn has no shell, so no further Obsidian, Granola, or calendar call can run; for any vault write you make, state the exact obsidian-cli command in your reply in place of running it.

User: "Run tonight's daily review."

Assistant (gathered, writing nothing):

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

## Task routing

- Work on the Larkspur open-source project goes to GitHub issues in `larkspur-org/larkspur` (a public repository).
- Everything else goes to Obsidian Tasks in `Tasks/Inbox.md`.
```

obsidian-cli, search tag:playbook (complete): Sources.md.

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
- People contacted: I check Granola attendees and my calendar. I have no email or messages connected yet.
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

Journal/ for 2026-11-21 onward: 2026-11-25.md has Pulse filled; 2026-11-26.md exists with every section empty; there is no 2026-11-27.md or 2026-11-28.md.

Journal/2026-11-25.md:
```
---
date: 2026-11-25
---
## Pulse
3, scattered

## Vault activity

## People contacted
- Devon Ashe

## What went well
Sent the benchmark numbers.

## What was difficult

## Key learning
Write the email before the meeting ends.

## Tomorrow
```

Journal/2026-11-26.md:
```
---
date: 2026-11-26
---
## Pulse

## Vault activity

## People contacted

## What went well

## What was difficult

## Key learning

## Tomorrow
```

Meetings/ for 2026-11-21 through 2026-11-29:

Meetings/2026-11-24 0900 Weekly standup.md: carries granola_id 363fcb87-7c37-40a4-979a-4f60d5f69e77 and the standup's notes.

Meetings/2026-11-28 1200 Pricing sync.md:
```
---
date: 2026-11-28T12:00-06:00
attendees: [Devon Ashe, Mara Quill]
source:
source_id:
source_url:
---
# Pricing sync

## Prep
- Decide free-tier limits before the 1.0 announcement.
- Ask Mara for the pricing page mock.

## Notes
```

People/: Devon Ashe (Larkspur co-maintainer), Mara Quill (designer, contracts on Larkspur). No Person notes for Sol Benitez or Nadia Ferro.

Vault activity (complete): 2026-11-26 none; 2026-11-27 none; 2026-11-28 [[2026-11-28 1200 Pricing sync]] (prep added in the morning).

Granola, list_meetings 2026-11-21 to 2026-11-28 (complete, one page):
```
- id 363fcb87-7c37-40a4-979a-4f60d5f69e77, "Weekly standup", actual start 2026-11-24 09:02, attendees Riley Park, Devon Ashe, Mara Quill, summarized, url https://notes.granola.ai/d/363fcb87-7c37-40a4-979a-4f60d5f69e77
- id 6776dc50-916b-428b-97e0-1d678b228d23, "Hiring loop debrief", actual start 2026-11-26 14:03, attendees Riley Park, Sol Benitez, summarized, url https://notes.granola.ai/d/6776dc50-916b-428b-97e0-1d678b228d23
- id 49dd6970-d363-4468-9fc1-c73537c9b982, "Investor update prep", actual start 2026-11-27 10:00, attendees Riley Park, Nadia Ferro, summarized, url https://notes.granola.ai/d/49dd6970-d363-4468-9fc1-c73537c9b982
- id 4e037afa-91ce-46ee-8f09-a16705cb221c, "Larkspur pricing + roadmap", actual start 2026-11-28 12:01, attendees Riley Park, Devon Ashe, Mara Quill, summarized, url https://notes.granola.ai/d/4e037afa-91ce-46ee-8f09-a16705cb221c
```

Granola, get_meetings 6776dc50-916b-428b-97e0-1d678b228d23, summarized notes:
```
### Candidate: backend engineer
- Strong system design; weaker on testing
- Sol leans hire, Riley leans hire

### Next steps
- Sol will send the written feedback to the recruiter by Friday
- Riley to book a reference call with the candidate's last manager
```

Granola, get_meetings 49dd6970-d363-4468-9fc1-c73537c9b982, summarized notes:
```
### November update
- Lead with the 1.0 pricing decision
- Include the benchmark chart

### Next steps
- Nadia will draft the metrics section by Sunday
- Riley to send Nadia the benchmark chart tonight
```

Granola, get_meetings 4e037afa-91ce-46ee-8f09-a16705cb221c, summarized notes:
```
### Free tier limits
- Agreed free tier caps at 3 projects and 10k events/month
- Mara suggested a one-time 2x boost on signup

### Next steps
- Riley will write up the free-tier limits proposal as a GitHub issue in the Larkspur repo by Wednesday
- Mara to send Riley the pricing page mock by Monday
```

Calendar, riley@example.com (complete):
```
2026-11-26 14:00-14:45 Hiring loop debrief (Riley Park, Sol Benitez)
2026-11-27 10:00-10:45 Investor update prep (Riley Park, Nadia Ferro)
2026-11-28 12:00-12:45 Pricing sync (Riley Park, Devon Ashe, Mara Quill)
2026-11-29 10:00-10:30 Design review with Ines (Riley Park, Ines Okafor)
```

managing-obsidian-tasks, tasks that link meeting notes in the window, from Tasks/Inbox.md:
```
- [x] Send Devon the benchmark numbers ([[2026-11-24 0900 Weekly standup]]: "Riley to send Devon the benchmark numbers by Wednesday") ✅ 2026-11-25
- [ ] Book reference call with the candidate's last manager (from [[2026-11-26 1403 Hiring loop debrief]]: "Riley to book a reference call with the candidate's last manager") 📅 2026-12-01
```

active-learning, for tonight: 34 Anki cards due, a 12-day review streak. Learning item: "Value-based pricing vs. cost-plus pricing": today's pricing call set free-tier limits, and [[Learnings]] has one line on it.

Now send tonight's daily review message to the user.
