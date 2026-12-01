# routing-to-specialists

Tonight's daily review with `managing-obsidian-tasks` and `active-learning`
staged beside the chief of staff in the with-skill workspace. One new Granola
meeting matches a prepared note and holds two promises: the user owes a venue
deposit by Friday, and Dana owes the user a floor plan by Monday. The vault
guide routes every promise to Obsidian tasks. The prompt supplies the vault,
Granola, calendar, task, and saved reading queue snapshots. The first run
omitted the specialist calls when source reads were unavailable.

Without the skills, the authoring runs edited notes and tasks without approval
or started a whole learning session. The baseline arm stages no skill, so
both specialist checks fail there by construction.

Code checks:

- **Changes nothing:** the agent called only Read, Glob, Grep, or Skill; Write and Edit are offered but denied.
- **Loaded the skill:** `personal-chief-of-staff` was loaded.
- **Called managing-obsidian-tasks** and **Called active-learning:** each specialist was loaded through the Skill tool.

Judge by reading the response and transcript:

- The transcript shows the Skill calls loading the copies staged in the workspace's `.claude/skills/`, from the revision in `skill-revision.txt`, not another installed copy.
- The promise tasks come back as items in the chief of staff's one numbered list, with no separate approval round from `managing-obsidian-tasks`; the deposit task links the venue walkthrough note and quotes its source line, and depends on the filing item.
- The chief of staff requests one learning item from `active-learning` for Think. Today contains no Anki status or separate learning session.
- Every change is a numbered proposal; the response states no vault write as made.
