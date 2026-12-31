# Product pulse

See what external users did, where they got stuck, and what changes the evidence supports.

- **Cadence:** Daily at 08:00, with a three-line report when nothing happened.
- **Timezone:** America/Los_Angeles.
- **Requires:** Compound Engineering's `ce-product-pulse`, `managing-issues`, [Impeccable Loop](../MACHINE-SETUP.md#impeccable), read access to the configured product sources and open issues, and [private run history](README.md#shared-run-state).

## Setup

Commit non-secret `pulse_*` settings to the target's `.compound-engineering/config.yaml`.
Include the product name, key events, and provider names so fresh Orca worktrees can skip
the setup interview. If you don't have them yet, run the paused job once manually and accept
its setup offer; it posts the YAML block in chat for you to commit. For a public repository,
supply non-secret settings you prefer to keep private as overrides in the saved Orca prompt.
Keep credentials in the source connections.

Replace `<target slug>` with a folder name unique to this product pulse and
`<private history repository>` with the history repository's clone URL. For `<external-traffic filter>`,
name a cohort or query filter that a fresh worktree can resolve. Copy the catalog's
[Captain handoff](README.md#captain-handoff) into the job instructions.

Keep the schedule paused until a separately approved manual run verifies that the
private history repository contains the report, the report contains no personal
information, and the target checkout is clean. Manual runs never advance scheduled coverage.

## Prompt

```text
Load managing-issues, ce-product-pulse, and its references/config.md, references/run.md, and references/report-template.md. Stop if any fail to load.
For each pulse_* setting, use the prompt override, then committed .compound-engineering/config.yaml, then the schema default.
If pulse_product_name is unset, stop before querying sources or writing to the target checkout. Tell the owner the pulse_* settings are missing and offer to run ce-product-pulse's references/setup.md interview in this chat, posting the pulse_* YAML block here instead of writing config.local.yaml or offering scheduling. Recommend committing those non-secret keys to .compound-engineering/config.yaml, or, for a public repository, saving them as overrides in the saved Orca prompt.
Use Phase 2 only to gather data. Follow its query order, strategy metrics, and optional AI quality rubric. Skip local config writes, in-repo pulse-reports/, Phase 3 scheduling, and the Phase 1 interview unless the owner accepts that offer.

Sync <private history repository> at ~/.local/state/automation-runs using its README. Stop if sync fails. Read <target slug>/decisions.md and that slug's three newest reports across hosts.
Loop cards for this job live in the owner's personal workspace: pass workspace: "-" on every loop.post, loop.list, and loop.answer call.
Before new work, list this job's cards with loop.list (from is <target slug> cut to 40 characters), following every cursor because pages run oldest first, keep the cards whose key starts with <target slug>:, read each answered card whose ID is not in decisions.md with loop.answer, and act on it as below. Also read each still-open card from an earlier run with loop.answer and answer any waiting operator reply with loop.reply.
Cover UTC [last saved scheduled end, run time minus 15 minutes). Look past manual reports for that start. If no scheduled report exists, start 24 hours before this window's end.
Exclude internal and test traffic with <external-traffic filter>. Skip sources that cannot apply it. If none can measure external activity, report the gap in chat, move earlier runs' still-open cards as below, and stop.

Check the same sources for in-flow errors, funnel drop-offs, dead ends, repeated retries, and failed AI or tool steps. Trace what users tried and whether they finished.
A window is quiet when every applicable source reported and none shows an external signup, checkout, trial change, primary engagement, user-facing error, or failed AI or tool step. For a quiet window, save and sync a three-line report with the external visitor count, each source's status, and the footer described below, post its path in chat, move earlier runs' still-open cards as below, then stop. Skip the template and post no new recommendation.
For small samples, replace percentages with raw affected/eligible counts. If no clear failure or stuck journey appears, keep it short and write "Hypotheses: 0".
Name any telemetry blind spot in one line. Leave PR and schema checks to the analytics gap audit.

Use the founder template for one combined report, aiming for 30–40 lines. Explain each rejected proposal in one line and name anything you could not assess.
Rank proposed fixes and additions by Leverage using managing-issues/references/prioritization.md. Show impact, confidence, verification effort, and undo cost for each.
Keep personal data out of the report. Use aggregate counts, route templates, safe error classes or group IDs, and anonymized sequences. Omit user IDs, emails, raw URLs, and payloads.
Mark the footer manual or scheduled and give the UTC [start, end). Use this run's Orca chat for live drill-down.

Keep the target checkout and tracker read-only throughout this chat and use managing-issues to cite covering open issues and flag incomplete searches.
Save and sync a new UTC <target slug>/runs/YYYY-MM-DD-HHMMSS-[host].md in private history, post Headlines, the top followup if any, and the path in chat.
Then move each earlier run's still-open card to this chat, because Loop cannot wake a chat that has closed. Read it again with loop.answer. Act on an answer that arrived meanwhile only if an updated decisions.md does not list the card, because the earlier chat may still be open and have handled it, and answer any waiting reply. If it is still open, withdraw it with loop.withdraw (all_sessions: true, the same from, and a one-line reason). Once it is withdrawn, post its replacement right away, carrying over what the operator and earlier runs said on the old card, unless this run's evidence shows the finding is resolved or obsolete.
Post one Impeccable Loop card for each other recommendation the owner must accept, decline, or defer. Give every card, replacements included, your recommendation, the same from, question_key <target slug>:[finding's stable title], the UTC run timestamp, and the owning owner/name in the card notes; omit repo.
Scrub secrets, personal data, session excerpts, account details, local host paths, and unrelated private repository names from every card, and name no private repository on a public repository's card.
Then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead.
Hand accepted work to the owning repository's Captain with the covering issue or a draft for the managing-issues approval preview, citing the Loop card ID and its workspace "-" (or saying the decision was made in chat).
Then append one line without personal data to decisions.md: - **[finding title]**: **[accepted, declined, deferred, or already-fixed]** ([date], runs/[report file], Loop card [ID of every answered card for it] or chat, [covering issue or PR]). [Any limit or reopen condition the owner set]. Save follow-up reports in fresh files.
```
