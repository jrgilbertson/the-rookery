# Optimize CI

Compare hosted CI waits, runner minutes, and local verification times each week, find what sets them, and identify work worth measuring in a separate experiment.

- **Cadence:** Saturday at 09:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** Read access to hosted CI records and any local verification history the job measures, the measurement harness in [private run history](README.md#shared-run-state), `managing-issues`, [Impeccable Loop](../MACHINE-SETUP.md#impeccable), and read access to the target repository's open issues.

## Setup

Replace the angle-bracketed values. In the private history clone, keep the shared scripts in `optimize-ci/harness/`. Its README must name the hosted and local measurement commands, their baseline windows, and how to direct cache writes outside the checkout. If the repository has no local timing history, configure the job for hosted measurements only.

Before enabling the schedule, check that a manual run reads the harness, uses the external cache, and saves a report with both comparison windows and any missing measurements.

## Prompt

```text
Load `managing-issues`. If it cannot load, report it and stop.
Clone or update <your private automation-state repository> at `~/.local/state/automation-runs` and follow its README for storage. Read decisions and the three latest runs for `optimize-ci-<repository name>`, including any predecessor slug for this target.

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Loop cards for this job live in the owner's personal workspace: pass `workspace: "-"` on every `loop.post`, `loop.list`, and `loop.answer` call. Before new work, list this job's cards with `loop.list` (`from` is the history slug cut to 40 characters), following every cursor because pages run oldest first, keep the cards whose key starts with `[history slug]:`, read each answered card whose ID is not in `decisions.md` with `loop.answer`, and act on it as below. Also read each still-open card from an earlier run with `loop.answer` and answer any waiting operator reply with `loop.reply`. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas. Then move each earlier run's still-open card to this chat, because Loop cannot wake a chat that has closed. Read it again with `loop.answer` and act on any answer or reply that arrived meanwhile. If it is still open, withdraw it with `loop.withdraw` (`all_sessions: true`, the same `from`, and a one-line `reason`). Then post its replacement right away, carrying over any reply you gave, unless this run's evidence shows the finding is resolved or obsolete. Post one Impeccable Loop card for each other recommendation the owner must accept, decline, or defer. Give every card, replacements included, your recommendation, the same `from`, `question_key` `[history slug]:[finding's stable title]`, the UTC run timestamp, and the owning `owner/name` in the card notes; omit `repo`. Scrub secrets, personal data, session excerpts, account details, local host paths, and unrelated private repository names, and name no private repository on a public repository's card. Then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead. Hand accepted work to the owning repository's Captain, citing the Loop card ID and its workspace `-` (or saying the decision was made in chat), then append one line to `decisions.md`: `- **[finding title]**: **[accepted, declined, deferred, or already-fixed]** ([date], runs/[report file], Loop card [ID of every answered card for it] or chat, [covering issue or PR]). [Any limit or reopen condition the owner set]`. Write follow-up reports to fresh files.

Use the history clone's `optimize-ci/harness/` read-only. Run its documented hosted measurement against existing CI records and its local measurement only where timing history is configured. Direct downloaded responses and other caches to `$HOME/.local/state/ci-optimize/<repository name>/` on this host. If a command fails, is missing, or would write to the harness or target, report the broken measurement as a finding and continue with the available evidence.

Compare the reviewed week with the harness's baseline window using the same method for both. For hosted CI, report total runner minutes for pull-request and merge-queue runs, merged PR count, minutes per merged PR, and the median and 90th-percentile time from a run's start to its last required check. Take anything the harness does not report from the CI records. Mark a zero denominator or incomplete window as unavailable. For local verification, compare suite durations, reuse of prior results, and failed attempts only on the same host. Name the host and note changes in workload mix, sample size, or machine load that limit the comparison.

Then find what sets those numbers. In passing runs, trace back from the last required check to finish through the jobs it waited for. Count how often each job is on that path, because shortening any other job does not shorten the wait. For the jobs on it, split the time into queueing, setup, and test execution. Check for idle cores, steps that could run in parallel, work repeated across jobs, cache misses, and failures that passed on a rerun without a code change. Name the slowest test files and leave decisions about deleting or merging tests to the Test audit. Moving time between jobs or adding shards can shorten the wait while raising runner minutes, so report both.

Report the dates, measurements, and evidence for each candidate, including plausible explanations for differences. A faster week alone cannot establish the cause. The Captain handles harness repairs and runs native `ce-optimize` experiments under a separate authorization and budget.
```
