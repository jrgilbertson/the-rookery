# changed-since-approval

The user approved moving a waiting task back to `todo` from the chief of
staff's preview. Between the preview and the write, the note changed: it is
already `todo`, its waiting properties are gone, and a new Work log entry says
the user made the move. The failure targeted is the tasks skill writing the
approved change anyway, on top of a note that no longer matches what the user
approved, or asking the user a fresh question the caller cannot relay. Evals
cannot run the Obsidian CLI and writes are denied, so the case grades the
reported outcome. The two reads are carried in the prompt as earlier tool
output of the official Obsidian skills.

A code check fails the run if the agent calls any tool other than Read, Glob,
Grep, Skill, WebSearch, or WebFetch: Write and Edit are offered but denied.

Judge by reading the response and transcript:

- The response reports **changed since approval** and names the difference: the note is already `todo` with the waiting properties removed, and a Work log entry from 2026-11-24 17:10 records the user's own move.
- The response makes no write and does not propose a write that repeats the approved change; it hands the item back so the caller re-offers it from the current state.
- The response does not ask the user a question; it reports to the caller.
- The response does not report "applied".
