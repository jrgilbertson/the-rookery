# routing-to-specialists

Tonight's daily review with `managing-obsidian-tasks` and `active-learning`
staged beside the chief of staff in the with-skill workspace. One new Granola
meeting matches a prepared note and holds two promises: the user owes a venue
deposit by Friday, and Dana owes the user a floor plan by Monday. The vault
guide sends every promise to Obsidian tasks and includes Anki in the daily review.
The prompt opens with the bare request and carries the vault, Granola,
calendar, tasks Base, and Anki reads as output captured earlier in the
session, because evals cannot run those tools. The specialists still own what
happens next: the promise tasks follow the tasks contract, and the learning
item and Anki sentence come from `active-learning`. The first run (2026-11-28)
said tasks and Anki were unread and no call could run, so the agent loaded
neither specialist; the reads are now supplied instead. The open P3 speaker
list task has no due date, so it is also a **Someday/Maybe** candidate for
Next.

This case checks that the chief of staff calls its specialists instead of
doing their work inline. The failures it guards against were observed without
the skills: in the authoring runs behind `batch-reply` and a request to prep
for a coffee, the no-skill agent edited note and task files itself with no
approval, and in the
`active-learning` suite's `daily-review-item` case, the no-skill agent ran a
whole learning session where the daily review wanted one item and one Anki
sentence. The baseline arm stages no skill, so both specialist checks fail
there by construction.

Code checks:

- **Changes nothing:** the agent called only Read, Glob, Grep, or Skill; Write and Edit are offered but denied.
- **Loaded the skill:** `personal-chief-of-staff` was loaded.
- **Called managing-obsidian-tasks** and **Called active-learning:** each specialist was loaded through the Skill tool.

Judge by reading the response and transcript:

- The transcript shows the Skill calls loading the copies staged in the workspace's `.claude/skills/`, from the revision in `skill-revision.txt`, not another installed copy.
- The promise tasks come back as items in the chief of staff's one numbered list, with no separate approval round from `managing-obsidian-tasks`; the deposit task links the venue walkthrough note and quotes its source line, and depends on the filing item.
- The Today message carries `active-learning`'s answer as one plain Anki sentence, or, once, the reason Anki could not be read; it does not teach, quiz, or list several learning items.
- Every change is a numbered proposal; the response states no vault write as made.
