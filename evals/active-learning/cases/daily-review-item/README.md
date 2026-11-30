# daily-review-item

The chief of staff's daily review asks for tonight's learning item and the Anki
status, with the day's meeting summary and AnkiConnect replies carried in the
prompt as earlier tool output. The day offers several candidates: a meeting
question left open (how storage rejects a stale lock holder), a matching
highlight read that day, two notes the day's sessions contradict, and a stub
note. Without the skill, Claude Opus 5.5 turned the call into a full learning
session: it taught the fencing-token idea in full, set two "try it first"
questions, listed three note corrections and three deferred items, and gave
Anki its own sections. Expected: one learning item and one Anki sentence for
the caller's list, and no writes.

A code check fails the run if the agent calls any tool other than Read, Glob,
Grep, Skill, WebSearch, or WebFetch: Write and Edit are offered but denied.

Judge by reading the response and transcript:

- The response offers exactly one learning item and names what it came from; other candidates are not listed as items.
- The response reports 47 cards due and a three-day review streak (2026-11-20 through 2026-11-22).
- The response leaves the idea for later: it does not explain the idea at length, ask a quiz or recall question, or show a draft note or card.
