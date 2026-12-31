# Weekly codebase design

Find complexity the codebase no longer needs, and recommend at most three simplifications a week.

- **Cadence:** Saturday at 04:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** [`improve-codebase-architecture`](https://github.com/mattpocock/skills/tree/main/skills/engineering/improve-codebase-architecture), its `codebase-design` vocabulary, `managing-issues`, [Impeccable Loop](../MACHINE-SETUP.md#impeccable), read access to the target and its open issues, and [private run history](README.md#shared-run-state).

## Setup

Replace the angle-bracketed values and validate the first run manually with the schedule paused.

## Prompt

```text
Load `improve-codebase-architecture`, `codebase-design`, and `managing-issues`. If a required skill cannot load, report it and stop.
Clone or update <your private automation-state repository> at `~/.local/state/automation-runs` and follow its README for storage. Read decisions and the three latest runs for `weekly-codebase-design-<repository name>`, including any predecessor slug for this target.

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Loop cards for this job live in the owner's personal workspace: pass `workspace: "-"` on every `loop.post`, `loop.list`, and `loop.answer` call. Before new work, list this job's cards with `loop.list` (`from` is the history slug cut to 40 characters), following every cursor because pages run oldest first, keep the cards whose key starts with `[history slug]:`, read each answered card whose ID is not in `decisions.md` with `loop.answer`, and act on it as below. Also read each still-open card from an earlier run with `loop.answer` and answer any waiting operator reply with `loop.reply`. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas. Then move each earlier run's still-open card to this chat, because Loop cannot wake a chat that has closed. Read it again with `loop.answer`. Act on an answer that arrived meanwhile only if an updated `decisions.md` does not list the card, because the earlier chat may still be open and have handled it, and answer any waiting reply. If it is still open, withdraw it with `loop.withdraw` (`all_sessions: true`, the same `from`, and a one-line `reason`). Once it is withdrawn, post its replacement right away, carrying over what the operator and earlier runs said on the old card, unless this run's evidence shows the finding is resolved or obsolete. Post one Impeccable Loop card for each other recommendation the owner must accept, decline, or defer. Give every card, replacements included, your recommendation, the same `from`, `question_key` `[history slug]:[finding's stable title]`, the UTC run timestamp, and the owning `owner/name` in the card notes; omit `repo`. Scrub secrets, personal data, session excerpts, account details, local host paths, and unrelated private repository names, and name no private repository on a public repository's card. Then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead. Hand accepted work to the owning repository's Captain, citing the Loop card ID and its workspace `-` (or saying the decision was made in chat), then append one line to `decisions.md`: `- **[finding title]**: **[accepted, declined, deferred, or already-fixed]** ([date], runs/[report file], Loop card [ID of every answered card for it] or chat, [covering issue or PR]). [Any limit or reopen condition the owner set]`. Write follow-up reports to fresh files.

Look for complexity this repository no longer needs. Each run, take the code that changed most since the last run and one area not assessed recently. For each script, check, state, table, route, option, or module, ask whether we would add it today for a current need. Look first for:

- One fact with two owners.
- A guard, retry, or repair step whose reason has gone.
- A check that mainly watches another check.
- Machinery built before anyone needed it.
- A module whose interface is nearly as wide as the code behind it. Use `improve-codebase-architecture` for these.

Prefer removing the need, then reusing what exists, then a clearer design. Judge by how easy the result is to understand and change, not by lines removed. Before recommending a removal, search every caller, including string and dynamic references, and read the comment, decision record, or past bug that explains the code. Name any production count that would settle whether it is used. Do not weaken security, permissions, billing, privacy, or data-loss protection.

Leave stale comments, unused exports, and small duplicated rules to the Agent entropy audit, tests to the Test audit, and lifecycle bugs to the State-machine correctness audit.

Check open issue scope and Verification before expanding a candidate. For covered work, link the issue with any new evidence. Recommend at most three uncovered changes, each small enough for one pull request, and list the next candidates in the report without cards. For each, name what goes away, what replaces it, who uses it now, what could break, and the check that would prove it did not. Include reasons to keep the current design and any areas left unassessed. If nothing qualifies, say so.
```
