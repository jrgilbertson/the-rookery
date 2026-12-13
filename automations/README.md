# Automations

Each Orca job has a copyable prompt, a schedule, and prerequisites.

| Automation | Purpose | Cadence | Timezone |
|---|---|---|---|
| [Sessions audit](sessions-audit.md) | Review recent AI sessions on the primary host and an optional paired host, and check both for operational drift | Daily at 03:00 | America/Los_Angeles |
| [Product pulse](product-pulse.md) | Review external usage and recommend changes where users get stuck | Daily at 08:00 | America/Los_Angeles |
| [Analytics gap audit](analytics-gap-audit.md) | Find shipped user actions without analytics and events that never arrive, and recommend fixes | Monday at 04:00 | America/Los_Angeles |
| [Design system audit](design-system-audit.md) | Review every page against the design contract and recommend cross-page visual consistency, component cleanup, and contract or usability fixes | Wednesday at 04:00 | America/Los_Angeles |
| [Test audit](test-audit.md) | Review tests, find protection gaps, and recommend improvements | Thursday at 21:00 | America/Los_Angeles |
| [Weekly codebase design](weekly-codebase-design.md) | Survey the codebase for modules worth deepening | Saturday at 04:00 | America/Los_Angeles |
| [Agent entropy audit](agent-entropy-audit.md) | Find duplicated truth, dead code, stale guidance, and weakened guardrails | Saturday at 07:00 | America/Los_Angeles |
| [Optimize CI](optimize-ci.md) | Compare hosted CI minutes and local verification times week over week | Saturday at 09:00 | America/Los_Angeles |
| [State-machine correctness audit](state-machine-audit.md) | Assess lifecycle correctness and recommend fixes | Sunday at 04:00 | America/Los_Angeles |
| [Daily review](daily-review.md) | Start the nightly personal daily review with `personal-chief-of-staff`; it [keeps no run history](#the-daily-review-keeps-no-history) | Nightly, at a time you choose | Yours |

All schedules except the daily review's use America/Los_Angeles. Choose a cadence
and timezone that suit your work.

## Set up a scheduled review

Create an Orca automation in Chat mode. Select the target, schedule, agent,
model, and effort, then paste the prompt. Replace angle-bracketed setup values
(`<...>`) and leave square-bracketed run values (`[...]`) for the agent.
Copy prompt changes into existing jobs yourself. When you change an Orca
job's method, make the same change to its prompt file here at the same
time, in generic words with angle-bracketed setup values. Target-specific
values stay in Orca. Use the [routing guide](../ROUTING.md) to choose a model
and effort.

Install the named skills before enabling a job. Every job asks the owner for
decisions on [Impeccable Loop](../MACHINE-SETUP.md#impeccable) cards, so set up
Loop on each host that runs one. Give the agent read access to the sources it
reviews. Set up tools and worktree hooks so they keep builds,
caches, and disposable test data outside the target checkout. For repository
and session audits, copy the [leverage scoring rules](../PRIORITIZATION.md#rank-by-leverage)
and the [Captain handoff](#captain-handoff) into the agent's job instructions.
The daily review uses numbered choices instead.

Configure [Sessions audit](sessions-audit.md#setup) once on the primary host.
An optional paired worker reads its host and returns findings. Only the
primary host saves the combined report and owner decisions.

## Captain handoff

Scheduled repository and session audits read target code and issue trackers
without changing them. Before reporting, use
[`managing-issues`](../skills/managing-issues/SKILL.md) to search open issues
in each owning repository's canonical tracker by key terms for each finding.
Read matching issues to compare Scope and Verification with each finding. Link
covering issues, identify any uncovered work, and mark coverage unknown where
search or access failed.

Rank supported recommendations by leverage. Give each a stable title,
evidence, the four scores, tradeoffs, and uncertainty. Include evidence
against a change, one line for each rejected recommendation, and anything
the audit could not assess. Save the report in private history, post one
Impeccable Loop card for each recommendation the owner must accept, decline,
or defer, with the audit's recommendation on it, and stop. Key each card by
the history slug and the finding's stable title. Loop wakes the audit's chat
on an answer. If Loop cannot take a card, the audit asks for that decision in
its chat instead. A wake can still be missed, for example when a scheduled
run's chat has ended, so each run starts by recording any answer to an
earlier card whose finding has no decision in `decisions.md`, building each
card's key from the finding's title in its run report.

When the owner answers, record each decision once. Hand accepted work to the
owning repository's Captain with the problem, approved scope, a check that
would prove it fixed, and the covering issue or an issue-ready draft. Use
`managing-issues` for the draft and its approval preview before any tracker
write. If a Captain is unavailable, give the operator the private handoff.
Code edits, branches, and PRs belong to the Captain's delivery workflow.
Keep session excerpts, account details, and host paths out of public handoffs.

## Shared run state

Keep one private Git repository at `~/.local/state/automation-runs` on each
host that writes history. A paired Sessions reader needs no clone. The [daily review](#the-daily-review-keeps-no-history) is
the exception. Keep large measurement caches on the host that produced them.

Copy these storage instructions into the private repository's README. If it
provides a helper, document its commands there.

```markdown
# Automation runs

1. Clone the private repository if needed, then run
   `git -C ~/.local/state/automation-runs pull --rebase --autostash`.
   Read the slug's decisions and three newest reports across hosts. Give each
   repository target its own `<slug>-<repository name>`. When migrating a
   live job from a bare slug, record that predecessor in the pasted prompt
   and read its history for this target alongside the new slug's. Write new
   records under the new slug.
2. Mark repeat findings and check whether earlier fixes held. Revisit a
   declined item only with materially new evidence and a deferred item when
   its recorded condition is met.
3. Save each report under `<slug>/runs/YYYY-MM-DD-HHMMSS-[host].md`.
   Use UTC and the short host name (`hostname -s`). Include the window and
   numbered findings with stable titles. Create a new file every time. If a
   timestamp collides, use the next free UTC timestamp. For a substantive
   follow-up, link the original report from a new one. Never overwrite an
   earlier report.
4. Commit only the files for this run, pull with rebase and autostash, and
   push. On a push race, rebase, check for filename or decision conflicts,
   and retry. If publication fails, keep a temporary copy outside the
   target checkout and report where to find it.
5. Append each answered finding to `<slug>/decisions.md` once. Include the
   date, run file, finding title, owner's words and scope, disposition
   (`accepted`, `declined`, `deferred`, or `already-fixed`), and any covering
   issue or PR. Check for an existing decision before appending or retrying.
   Commit and publish new decisions the same way as reports.
```

### The daily review keeps no history

The [daily review](daily-review.md) uses the personal vault as its only
record. It neither reads nor writes audit history. The owner approves
actions on Loop cards, or in the run's own chat when Loop cannot take one,
under the vault's permissions. When Sessions
audit reviews that conversation, it records personal material by category
only.
