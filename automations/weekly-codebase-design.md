# Weekly codebase design

Find modules that could hide more complexity behind a simpler interface.

- **Cadence:** Saturday at 04:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** [`improve-codebase-architecture`](https://github.com/mattpocock/skills/tree/main/skills/engineering/improve-codebase-architecture), its `codebase-design` vocabulary, `managing-issues`, read access to the target and its open issues, and [private run history](README.md#shared-run-state).

## Setup

Replace the angle-bracketed values and validate the first run manually with the schedule paused.

## Prompt

```text
Load `improve-codebase-architecture`, `codebase-design`, and `managing-issues`. If a required skill cannot load, report it and stop.
Clone or update <your private automation-state repository> at `~/.local/state/automation-runs` and follow its README for storage. Read decisions and the three latest runs for `weekly-codebase-design-<repository name>`, including any predecessor slug for this target.

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas. Post one Impeccable Loop card for each recommendation the owner must accept, decline, or defer, with your recommendation on it and a question key made from this job's history slug and the finding's stable title, then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead. On each answer, append the exact decision once to `decisions.md`, write follow-up reports to fresh files, and hand only accepted work to the owning repository's Captain. At the start of each run, before new work, read the answers to the cards for every earlier finding with no decision in `decisions.md`, building each key from the finding's title in its run report, and record each the same way.

Survey modules for deeper interfaces using `improve-codebase-architecture`. Inspect frequently changed modules and older, infrequently changed modules whose interfaces complicate a change or test.

Check open issue scope and Verification before expanding a candidate. For covered work, link the issue with any new evidence. For each uncovered proposal, name the module, what a caller must know today, what the module could hide, and the change or test this would simplify. Include reasons to keep the current design and any areas left unassessed. The Captain can commission a deeper design session or prepare issues for the candidates the owner accepts.
```
