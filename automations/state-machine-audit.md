# State-machine correctness audit

Find lifecycle rules that break under retries, failures, or concurrent actions.

- **Cadence:** Sunday at 04:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** Read access to the target and its tests, `managing-issues` and read access to open issues, [Impeccable Loop](../MACHINE-SETUP.md#impeccable), and [private run history](README.md#shared-run-state). Complex or concurrent lifecycles also need TLA+ and TLC.

## Setup

Replace the angle-bracketed values and validate the first run manually with the schedule paused.

## Prompt

```text
Load `managing-issues`. If it cannot load, report it and stop.
Clone or update <your private automation-state repository> at `~/.local/state/automation-runs` and follow its README for storage. Read decisions and the three latest runs for `state-machine-audit-<repository name>`, including any predecessor slug for this target.

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Loop cards for this job live in the owner's personal workspace: pass `workspace: "-"` on every `loop.post`, `loop.list`, and `loop.answer` call. Before new work, list this job's cards with `loop.list` (`from` is the history slug cut to 40 characters), following every cursor because pages run oldest first, keep the cards whose key starts with `[history slug]:`, read each answered card whose ID is not in `decisions.md` with `loop.answer`, and act on it as below. Also read each still-open card from an earlier run with `loop.answer` and answer any waiting operator reply with `loop.reply`. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas. Then move each earlier run's still-open card to this chat, because Loop cannot wake a chat that has closed. Read it again with `loop.answer`. Act on an answer that arrived meanwhile only if an updated `decisions.md` does not list the card, because the earlier chat may still be open and have handled it, and answer any waiting reply. If it is still open, withdraw it with `loop.withdraw` (`all_sessions: true`, the same `from`, and a one-line `reason`). Once it is withdrawn, post its replacement right away, carrying over what the operator and earlier runs said on the old card, unless this run's evidence shows the finding is resolved or obsolete. Post one Impeccable Loop card for each other recommendation the owner must accept, decline, or defer. Give every card, replacements included, your recommendation, the same `from`, `question_key` `[history slug]:[finding's stable title]`, the UTC run timestamp, and the owning `owner/name` in the card notes; omit `repo`. Scrub secrets, personal data, session excerpts, account details, local host paths, and unrelated private repository names, and name no private repository on a public repository's card. Then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead. Hand accepted work to the owning repository's Captain, citing the Loop card ID and its workspace `-` (or saying the decision was made in chat), then append one line to `decisions.md`: `- **[finding title]**: **[accepted, declined, deferred, or already-fixed]** ([date], runs/[report file], Loop card [ID of every answered card for it] or chat, [covering issue or PR]). [Any limit or reopen condition the owner set]`. Write follow-up reports to fresh files.

Start with transitions changed since the last code assessment, retry paths, unresolved counterexamples and earlier coverage gaps. On a first run, identify the lifecycles most exposed to retries, failures, or concurrent actions. Every run, refresh a repository-wide inventory of explicit states and implicit rules, including missing rows or timestamps, receipts, leases, timers, queues and cleanup jobs. Reuse prior evidence. Record each lifecycle's states, invariants, transitions, last checked revision and what was only located, traced, modeled, reproduced or left open.

Trace changed and high-risk transitions end to end. Include the least recently checked high-impact unchanged lifecycle. For each, identify what the user is owed, who completes it and how recovery starts if no attempt was recorded. Check applicable failures before a write, lost replies after commit, duplicates, reordering, concurrency, expiry and restart. Compare successful and failed outcomes.

When rules disagree, follow the same rule across all writers, readers, retry jobs and cleanup paths. Check whether a simpler rule or deletion would preserve required behavior. Before stopping, account for every high-risk discrepancy with evidence, a reason to rule it out or a specific blocker. Carry unassessed transitions forward.

Reuse prior models that match the lifecycle. For complex or concurrent paths, check safety and liveness with TLA+ and TLC in scratch space outside the checkout. State the bounds and assumptions, including fairness assumptions for liveness. If a tool or model is unavailable, name what you could not check.

Trace a counterexample to a reachable production path before calling it a bug. Show the entry point, event sequence, expected rule, and observed violation. Credit existing test results when the revision, path, and assertions still match. If that leaves a gap, run only the relevant test or reproduction in a disposable copy. Keep new models and evidence in private history under fresh names.

Group findings by cause and distinguish witnessed failures from hypotheses. Recommend the simplest fix and regression check that cover the violation. Include evidence for keeping the lifecycle as it is and name the transitions left unassessed.
```
