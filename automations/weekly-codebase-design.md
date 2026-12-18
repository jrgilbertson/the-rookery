# Weekly codebase design

Find modules that could hide more complexity behind a simpler interface.

- **Cadence:** Saturday at 04:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** [`improve-codebase-architecture`](https://github.com/mattpocock/skills/tree/main/skills/engineering/improve-codebase-architecture), its `codebase-design` vocabulary, `managing-issues`, [Impeccable Loop](../MACHINE-SETUP.md#impeccable), read access to the target and its open issues, and [private run history](README.md#shared-run-state).

## Setup

Replace the angle-bracketed values and validate the first run manually with the schedule paused.

## Prompt

```text
Load `improve-codebase-architecture`, `codebase-design`, and `managing-issues`. If a required skill cannot load, report it and stop.
Clone or update <your private automation-state repository> at `~/.local/state/automation-runs` and follow its README for storage. Read decisions and the three latest runs for `weekly-codebase-design-<repository name>`, including any predecessor slug for this target.

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Loop cards for this job live in the owner's personal workspace: pass `workspace: "-"` on every `loop.post`, `loop.list`, and `loop.answer` call. Before new work, list this job's cards with `loop.list` (`from` is the history slug cut to 40 characters), following every cursor because pages run oldest first, keep the cards whose key starts with `[history slug]:`, read each answered card whose ID is not in `decisions.md` with `loop.answer`, and act on it as below. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas. Then post one Impeccable Loop card for each recommendation the owner must accept, decline, or defer, with your recommendation, the same `from`, `question_key` `[history slug]:[finding's stable title]`, the UTC run timestamp, and the owning `owner/name` in the card notes; omit `repo`. Leave a still-open card alone unless the evidence materially changed. Scrub secrets, personal data, session excerpts, account details, local host paths, and unrelated private repository names, and name no private repository on a public repository's card. Then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead. Hand accepted work to the owning repository's Captain, citing the Loop card ID and its workspace `-` (or saying the decision was made in chat), then append one line to `decisions.md`: `- **[finding title]**: **[accepted, declined, deferred, or already-fixed]** ([date], runs/[report file], Loop card [ID of every answered card for it] or chat, [covering issue or PR]). [Any limit or reopen condition the owner set]`. Write follow-up reports to fresh files.

Survey modules for deeper interfaces using `improve-codebase-architecture`. Inspect frequently changed modules and older, infrequently changed modules whose interfaces complicate a change or test.

Check open issue scope and Verification before expanding a candidate. For covered work, link the issue with any new evidence. For each uncovered proposal, name the module, what a caller must know today, what the module could hide, and the change or test this would simplify. Include reasons to keep the current design and any areas left unassessed. The Captain can commission a deeper design session or prepare issues for the candidates the owner accepts.
```
