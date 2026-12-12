# State-machine correctness audit

Find lifecycle rules that break under retries, failures, or concurrent actions.

- **Cadence:** Sunday at 04:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** Read access to the target and its tests, `managing-issues` and read access to open issues, and [private run history](README.md#shared-run-state). Complex or concurrent lifecycles also need TLA+ and TLC.

## Setup

Replace the angle-bracketed values and validate the first run manually with the schedule paused.

## Prompt

```text
Load `managing-issues`. If it cannot load, report it and stop.
Clone or update <your private automation-state repository> at `~/.local/state/automation-runs` and follow its README for storage. Read decisions and the three latest runs for `state-machine-audit-<repository name>`, including any predecessor slug for this target.

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas. Post one Impeccable Loop card for each recommendation the owner must accept, decline, or defer, with your recommendation on it and a question key made from this job's history slug and the finding's stable title, then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead. On each answer, append the exact decision once to `decisions.md`, write follow-up reports to fresh files, and hand only accepted work to the owning repository's Captain. At the start of each run, before new work, read the answers to the cards for every earlier finding with no decision in `decisions.md`, building each key from the finding's title in its run report, and record each the same way.

Start with transitions changed since the last code assessment, retry paths, unresolved counterexamples and earlier coverage gaps. On a first run, identify the lifecycles most exposed to retries, failures, or concurrent actions. Every run, refresh a repository-wide inventory of explicit states and implicit rules, including missing rows or timestamps, receipts, leases, timers, queues and cleanup jobs. Reuse prior evidence. Record each lifecycle's states, invariants, transitions, last checked revision and what was only located, traced, modeled, reproduced or left open.

Trace changed and high-risk transitions end to end. Include the least recently checked high-impact unchanged lifecycle. For each, identify what the user is owed, who completes it and how recovery starts if no attempt was recorded. Check applicable failures before a write, lost replies after commit, duplicates, reordering, concurrency, expiry and restart. Compare successful and failed outcomes.

When rules disagree, follow the same rule across all writers, readers, retry jobs and cleanup paths. Check whether a simpler rule or deletion would preserve required behavior. Before stopping, account for every high-risk discrepancy with evidence, a reason to rule it out or a specific blocker. Carry unassessed transitions forward.

Reuse prior models that match the lifecycle. For complex or concurrent paths, check safety and liveness with TLA+ and TLC in scratch space outside the checkout. State the bounds and assumptions, including fairness assumptions for liveness. If a tool or model is unavailable, name what you could not check.

Trace a counterexample to a reachable production path before calling it a bug. Show the entry point, event sequence, expected rule, and observed violation. Credit existing test results when the revision, path, and assertions still match. If that leaves a gap, run only the relevant test or reproduction in a disposable copy. Keep new models and evidence in private history under fresh names.

Group findings by cause and distinguish witnessed failures from hypotheses. Recommend the simplest fix and regression check that cover the violation. Include evidence for keeping the lifecycle as it is and name the transitions left unassessed.
```
