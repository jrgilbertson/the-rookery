# Analytics gap audit

Find user actions that shipped without analytics tracking, and tracked events that never arrive in production, and recommend fixes for approval.

- **Cadence:** Monday at 04:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** PostHog's [`instrument-product-analytics`](https://github.com/PostHog/ai-plugin/blob/main/skills/instrument-product-analytics/SKILL.md) skill, loaded through the PostHog MCP with `learn posthog:instrument-product-analytics`; `managing-issues`; read access to GitHub, the production PostHog project, the Vercel production aliases, and open issues; read-only access to the production Supabase database; and [private run history](README.md#shared-run-state).

## Setup

Replace the angle-bracketed values and validate the first run manually with the schedule paused.

## Prompt

```text
Load `managing-issues` and PostHog's `instrument-product-analytics` skill through the PostHog MCP (`learn posthog:instrument-product-analytics`). If either cannot load, report it and stop. Do not install or update skills or plugins.
Clone or update <your private automation-state repository> at `~/.local/state/automation-runs` and follow its README for storage. Read decisions and the three latest runs for `analytics-gap-audit-<repository name>`, including any predecessor slug for this target.

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas. Post one Impeccable Loop card for each recommendation the owner must accept, decline, or defer, with your recommendation on it and a question key made from this job's history slug and the finding's stable title, then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead. On each answer, append the exact decision once to `decisions.md`, write follow-up reports to fresh files, and hand only accepted work to the owning repository's Captain. At the start of each run, before new work, read the answers to the cards for every earlier finding with no decision in `decisions.md`, building each key from the finding's title in its run report, and record each the same way.

Audit <product> for analytics gaps and recommend fixes that follow `instrument-product-analytics`. Read PostHog, Vercel, and Supabase without changing them. Confirm access to GitHub, PostHog project <production analytics project>, and the Vercel production aliases. If any is unreachable, report the run as failed and stop.

Look for:

- Missing: user actions added in PRs merged to `main` in the last 14 days that capture no event from <event schema> and are not covered by an existing production event. Use `gh pr list --state merged --base main --search "merged:>=[date]" --limit 1000`; the default limit truncates results. Report any remaining truncation.
- Silent: schema events live in production that have never arrived since release, despite consenting sessions reaching the triggering surface. Resolve the live SHA using <release runbook> and date releases with <release tags>. Exclude non-person events such as system jobs and webhooks. Recheck events awaiting exposure evidence on later runs.

If PostHog cannot establish surface usage, use read-only Supabase transactions. Label silent-gap evidence internal, real, or unclassified using the project's test-account filters.

Assign stable keys: `analytics-gap-key: missing:[file]#[handler, component, or route]` or `analytics-gap-key: silent:[event]`. Search open issues for each key. Where the tracker keeps archived or closed issues, search those too for the same key. Group new confirmed gaps by root cause or originating PR. Include keys, code locations, PR/release evidence, and fixes through the schema, <typed capture helpers>, and <analytics data policy>.

Report source availability, PRs in the window versus reviewed, existing issues, and cases awaiting evidence. Give each recommendation its evidence, tradeoffs, and uncertainty, and include evidence for leaving a confirmed gap unchanged.
```
