# Optimize CI

Compare hosted runner minutes and local verification times each week and identify work worth measuring in a separate experiment.

- **Cadence:** Saturday at 09:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** Read access to hosted CI records and any local verification history the job measures, the measurement harness in [private run history](README.md#shared-run-state), `managing-issues`, and read access to the target repository's open issues.

## Setup

Replace the angle-bracketed values. In the private history clone, keep the shared scripts in `optimize-ci/harness/`. Its README must name the hosted and local measurement commands, their baseline windows, and how to direct cache writes outside the checkout. If the repository has no local timing history, configure the job for hosted measurements only.

Before enabling the schedule, check that a manual run reads the harness, uses the external cache, and saves a report with both comparison windows and any missing measurements.

## Prompt

```text
Load `managing-issues`. If it cannot load, report it and stop.
Clone or update <your private automation-state repository> at `~/.local/state/automation-runs` and follow its README for storage. Read decisions and the three latest runs for `optimize-ci-<repository name>`, including any predecessor slug for this target.

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas. Post one Impeccable Loop card for each recommendation the owner must accept, decline, or defer, with your recommendation on it and a question key made from this job's history slug and the finding's stable title, then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead. On each answer, append the exact decision once to `decisions.md`, write follow-up reports to fresh files, and hand only accepted work to the owning repository's Captain. At the start of each run, before new work, read the answers to the cards for every earlier finding with no decision in `decisions.md`, building each key from the finding's title in its run report, and record each the same way.

Use the history clone's `optimize-ci/harness/` read-only. Run its documented hosted measurement against existing CI records and its local measurement only where timing history is configured. Direct downloaded responses and other caches to `$HOME/.local/state/ci-optimize/<repository name>/` on this host. If a command fails, is missing, or would write to the harness or target, report the broken measurement as a finding and continue with the available evidence.

Compare the reviewed week with the harness's baseline window using the same method for both. For hosted CI, report total pull-request runner minutes, merged PR count, and minutes per merged PR. Mark a zero denominator or incomplete window as unavailable. For local verification, compare suite durations, reuse of prior results, and failed attempts only on the same host. Name the host and note changes in workload mix, sample size, or machine load that limit the comparison.

Report the dates, measurements, and evidence for each candidate, including plausible explanations for differences. A faster week alone cannot establish the cause. The Captain handles harness repairs and runs native `ce-optimize` experiments under a separate authorization and budget.
```
