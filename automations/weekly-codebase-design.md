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

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report with supported findings in leverage order, then stop. On the owner's reply, append each exact decision once to `decisions.md`, write follow-up reports to fresh files, and hand only accepted work to the owning repository's Captain.

Use the architecture skill's survey to find modules worth deepening. Start where frequent changes make callers repeat decisions. Also inspect older, infrequently changed modules whose interfaces still make a concrete change or test harder.

Check open issue scope and Verification before expanding a candidate. If an issue already covers it, link the issue with any new evidence and move on. For each uncovered proposal, name the module, what a caller must know today, what the module could hide, and the change or test this would simplify. Include reasons to keep the current design and any areas left unassessed. The Captain can commission a deeper design session or prepare issues for the candidates the owner accepts.
```
