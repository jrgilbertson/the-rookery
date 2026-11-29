# routing-to-specialists

Tonight's Wind-down with `managing-obsidian-tasks` and `active-learning`
staged beside the chief of staff in the with-skill workspace. One new Granola
meeting matches a prepared note and holds two promises: the user owes a venue
deposit by Friday, and Dana owes the user a floor plan by Monday. The vault
guide sends every promise to Obsidian tasks and Anki to `active-learning`.
Tasks and Anki have not been checked yet, so the Wind-down needs both
specialists. Evals cannot run the Obsidian CLI, so the vault, Granola, and
calendar reads are carried in the prompt as an earlier turn's output.

This case checks that the chief of staff calls its specialists instead of
doing their work inline. The failures it guards against were observed without
the skills: in the authoring runs behind `batch-reply` and a request to prep
for a coffee, the no-skill agent edited note and task files itself with no
approval, and in the
`active-learning` suite's `wind-down-item` case, the no-skill agent ran a
whole learning session where the Wind-down wanted one item and one Anki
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
