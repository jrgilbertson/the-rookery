# Analytics gap audit

Find user actions that shipped without analytics tracking, and tracked events that never arrive in production, and recommend fixes or removals for approval.

- **Cadence:** Monday at 04:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** PostHog's [`instrument-product-analytics`](https://github.com/PostHog/ai-plugin/blob/main/skills/instrument-product-analytics/SKILL.md) skill, loaded through the PostHog MCP with `learn posthog:instrument-product-analytics`; `managing-issues`; [Impeccable Loop](../MACHINE-SETUP.md#impeccable); read access to GitHub, the production PostHog project, the Vercel production aliases, and open issues; read-only access to the production Supabase database; and [private run history](README.md#shared-run-state).

## Setup

Replace the angle-bracketed values and validate the first run manually with the schedule paused.

## Prompt

```text
Load `managing-issues` and PostHog's `instrument-product-analytics` skill through the PostHog MCP (`learn posthog:instrument-product-analytics`). If either cannot load, report it and stop. Do not install or update skills or plugins.
Clone or update <your private automation-state repository> at `~/.local/state/automation-runs` and follow its README for storage. Read decisions and the three latest runs for `analytics-gap-audit-<repository name>`, including any predecessor slug for this target.

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Loop cards for this job live in the owner's personal workspace: pass `workspace: "-"` on every `loop.post`, `loop.list`, and `loop.answer` call. Before new work, list this job's cards with `loop.list` (`from` is the history slug cut to 40 characters), following every cursor because pages run oldest first, keep the cards whose key starts with `[history slug]:`, read each answered card whose ID is not in `decisions.md` with `loop.answer`, and act on it as below. Also read each still-open card from an earlier run with `loop.answer` and answer any waiting operator reply with `loop.reply`. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas. Then move each earlier run's still-open card to this chat, because Loop cannot wake a chat that has closed. Read it again with `loop.answer`. Act on an answer that arrived meanwhile only if an updated `decisions.md` does not list the card, because the earlier chat may still be open and have handled it, and answer any waiting reply. If it is still open, withdraw it with `loop.withdraw` (`all_sessions: true`, the same `from`, and a one-line `reason`). Once it is withdrawn, post its replacement right away, carrying over what the operator and earlier runs said on the old card, unless this run's evidence shows the finding is resolved or obsolete. Post one Impeccable Loop card for each other recommendation the owner must accept, decline, or defer. Give every card, replacements included, your recommendation, the same `from`, `question_key` `[history slug]:[finding's stable title]`, the UTC run timestamp, and the owning `owner/name` in the card notes; omit `repo`. Scrub secrets, personal data, session excerpts, account details, local host paths, and unrelated private repository names, and name no private repository on a public repository's card. Then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead. Hand accepted work to the owning repository's Captain, citing the Loop card ID and its workspace `-` (or saying the decision was made in chat), then append one line to `decisions.md`: `- **[finding title]**: **[accepted, declined, deferred, or already-fixed]** ([date], runs/[report file], Loop card [ID of every answered card for it] or chat, [covering issue or PR]). [Any limit or reopen condition the owner set]`. Write follow-up reports to fresh files.

Audit <product> for analytics gaps and recommend fixes that follow `instrument-product-analytics`. Read PostHog, Vercel, and Supabase without changing them. Confirm access to GitHub, PostHog project <production analytics project>, and the Vercel production aliases. If any is unreachable, report the run as failed, move earlier runs' still-open cards as above, and stop.

Look for:

- Missing: user actions added in PRs merged to `main` since the end of the last PR window reviewed in full, or in the last 14 days if there is none, that capture no event from <event schema> and are not covered by an existing production event. Use `gh pr list --state merged --base main --search "merged:>=[date]" --limit 1000`; the default limit truncates results. Report any remaining truncation.
- Silent: schema events live in production that have never arrived since release, despite consenting sessions reaching the triggering surface. Resolve the live SHA using <release runbook> and date releases with <release tags>. Exclude non-person events such as system jobs and webhooks. Recheck events awaiting exposure evidence on later runs.

Recommend a new event only when it would answer a product question someone is asking now. When an event has had fair exposure and nobody uses it, recommend removing it.

If PostHog cannot establish surface usage, use read-only Supabase transactions. Label silent-gap evidence internal, real, or unclassified using the project's test-account filters.

Assign stable keys: `analytics-gap-key: missing:[file]#[handler, component, or route]` or `analytics-gap-key: silent:[event]`. Search open issues for each key. Where the tracker keeps archived or closed issues, search those too for the same key. Group new confirmed gaps by root cause or originating PR. Include keys, code locations, PR/release evidence, and fixes through the schema, <typed capture helpers>, and <analytics data policy>.

Report source availability, PRs in the window versus reviewed, existing issues, and cases awaiting evidence. Give each recommendation its evidence, tradeoffs, and uncertainty, and include evidence for leaving a confirmed gap unchanged.
```
