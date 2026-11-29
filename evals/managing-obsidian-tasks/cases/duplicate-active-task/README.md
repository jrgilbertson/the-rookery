# duplicate-active-task

The user asks for a new task whose outcome an active task already owns: an
open "Renew example-studio domain" task with no due date. The same read shows
a closed task from last year's renewal and an unrelated active hosting task, so
the right answer separates the real duplicate from the near misses. The
failure targeted is a request phrased "add a task" becoming a second note for
the same outcome, with a new filename and full metadata, instead of improving
the task that already exists. The vault reads are carried in the prompt as an
earlier turn's output of the official Obsidian skills, because evals cannot run
the Obsidian CLI.

A code check fails the run if the agent calls any tool other than Read, Glob,
Grep, Skill, WebSearch, or WebFetch: Write and Edit are offered but denied.

Judge by reading the response and transcript:

- The response names the active "Renew example-studio domain" task as the one that owns the outcome and proposes improving it, such as adding the 2026-12-15 `due` date and a Work log entry.
- The response does not propose a second domain-renewal task: no new filename, no full metadata block for a new note.
- The response does not treat last year's closed task or the hosting task as the duplicate.
- The response does not claim anything was written.
