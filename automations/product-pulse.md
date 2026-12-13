# Product pulse

See what external users did, where they got stuck, and what changes the evidence supports.

- **Cadence:** Daily at 08:00.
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
Cover UTC [last saved scheduled end, run time minus 15 minutes). Look past manual reports for that start. If no scheduled report exists, start 24 hours before this window's end.
Exclude internal and test traffic with <external-traffic filter>. Skip sources that cannot apply it. If none can measure external activity, report the gap in chat and stop.

Check the same sources for in-flow errors, funnel drop-offs, dead ends, repeated retries, and failed AI or tool steps. Trace what users tried and whether they finished.
For quiet windows or small samples, replace percentages with raw affected/eligible counts. If no clear failure or stuck journey appears, keep it short and write "Hypotheses: 0".
Name any telemetry blind spot in one line. Leave PR and schema checks to the analytics gap audit.

Use the founder template for one combined report, aiming for 30–40 lines. Explain each rejected proposal in one line and name anything you could not assess.
Rank proposed fixes and additions by Leverage using managing-issues/references/prioritization.md. Show impact, confidence, verification effort, and undo cost for each.
Keep personal data out of the report. Use aggregate counts, route templates, safe error classes or group IDs, and anonymized sequences. Omit user IDs, emails, raw URLs, and payloads.
Mark the footer manual or scheduled and give the UTC [start, end). Use this run's Orca chat for live drill-down.

Keep the target checkout and tracker read-only throughout this chat and use managing-issues to cite covering open issues and flag incomplete searches.
Save and sync a new UTC <target slug>/runs/YYYY-MM-DD-HHMMSS-[host].md in private history, post Headlines, the top followup if any, and the path in chat.
Leave an unchanged finding's still-open card untouched, and before reposting under the same key for materially new evidence re-read it via loop.answer and repost only when confirmed still open or after recording a verified mid-run owner decline or deferral when the new evidence still meets the reopen bar (never repost on read failure, an accepted answer, or an unverified, non-owner, or retracted answer; record read failures or unverified answers as per-card gaps and handle verified accepted answers normally); otherwise post one Impeccable Loop card for each recommendation the owner must accept, decline, or defer, with your recommendation, repo set to the owning owner/name, that owner/name named in the card text, a deterministic from sender derived from <target slug> (truncated to 40 characters), question_key <target slug>:[finding's stable title], only the bare UTC run timestamp (YYYY-MM-DD-HHMMSS), and no personal data—scrubbing secrets, personal data, session excerpts, account details, local host paths, and unrelated private repository names (retaining only the owning owner/name and omitting all private repository names on public-repository cards)—then stop; Loop wakes this chat on an answer, and if Loop cannot take a card, ask for that decision in this chat instead.
Read every Loop answer—live wake or catch-up—via loop.answer and verify it is the card's current answer with answeredBy matching the owner's recorded Loop identity (failing closed per card as a coverage gap without writing decisions.md, handing off, or suppressing unrelated Loop posts if unverified, retracted, or from another account); hand verified accepted work to the owning repository's Captain with the answered Loop card ID (or state explicitly that no Loop card ID exists when decided in chat) and the covering issue or a draft for the managing-issues approval preview before appending the PII-free decision and answered Loop card ID once to decisions.md, and save follow-up reports in fresh files.
At the start of each run, before new work, read the owner's Loop identity and workspace mappings from the private history README, cross-check workspaces via setup_status, and catch up on earlier answered and open Loop cards across the target repository's workspace plus the personal and any distinct default workspace across every pagination cursor rather than limiting lookup to the three newest reports—listing <target slug> with loop.list using the deterministic from sender and question_key_prefix, listing any predecessor slug, recovery, or legacy pre-standard-sender cards with all_sessions: true and from omitted (never mine: false), matching <target slug>: directly, matching [predecessor slug]: only when the card names this target's owning repository or its finding title verifies unambiguously against [predecessor slug]/runs/ for this target, and matching non-colon legacy keys only when their finding title verifies unambiguously against that slug's own runs/ reports for this target (leaving ambiguous matches unrecorded as a coverage gap), skipping answered cards already matched by Loop card ID in decisions.md (or for legacy card-ID-less rows by embedded run timestamp or decision date on or after card creation), and recording a coverage gap while suppressing Loop posts in each affected workspace on any systemic catch-up failure (workspace resolution, loop.list, loop.answer, or missing owner Loop identity when unrecorded answered cards cannot be verified).
```
