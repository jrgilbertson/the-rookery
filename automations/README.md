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
(`<...>`) and leave square-bracketed run values (`[...]`) for the agent. Use
the [routing guide](../ROUTING.md) to choose a model and effort.

Keep live Orca prompts aligned with merged changes in `automations/*.md`
through this post-merge CLI sync contract:

1. **Sync only after merge.** Update matching live Orca jobs only after a
   prompt change in `automations/*.md` merges to the default branch. Never edit
   live Orca jobs from an unmerged branch or pull request.
2. **Cover the local host and all reachable paired hosts.** List saved paired
   hosts with `orca environment list --json`, then list automations on the
   local host and each reachable paired host with
   `orca automations list --json [--environment <name>]`. Update every matching
   live job, including disabled jobs (preserving `enabled: false`), and report
   any unreachable paired host as unsynced instead of silently skipping it.
3. **Snapshot, edit only the prompt, and read back.** Before editing a job,
   snapshot its full state with
   `orca automations show <id> --json [--environment <name>]`. Apply the
   merged prompt with
   `orca automations edit <id> --prompt <text> [--environment <name>]`,
   preserving the live job's target-specific `<...>` setup values and omitting
   every non-prompt flag so schedule/RRULE, timezone, `agentId`,
   `launchPreferences` (model and effort), `extraAgentArgs`, workspace mode,
   setup policy, precheck (and timeout), and `enabled` state remain unchanged.
   Read the job back with
   `orca automations show <id> --json [--environment <name>]` and confirm that
   only `prompt` changed among the job's settings (ignoring server-managed
   metadata such as `updatedAt`).
4. **Stop and confirm before editing on three conditions.** Pause for operator
   confirmation before running `orca automations edit` whenever:
   - the merged prompt adds a new `<...>` placeholder without an unambiguous
     value in the live job,
   - the live job has unported local method customizations that the sync would
     overwrite (port the generic method change to `automations/*.md` via pull
     request first, or get operator confirmation), or
   - any non-prompt setting would change (matching the
     [routing guide](../ROUTING.md) confirmation gate for `agentId`,
     `launchPreferences`, and `extraAgentArgs`).
5. **Port live-first method edits back by pull request.** When you change a
   live Orca job's method first, port the generic method change to its
   `automations/*.md` file via pull request in generic words with `<...>` setup
   placeholders, keeping target-specific values in Orca.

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
the audit could not assess. Save the report in private history and post one
Impeccable Loop card for each recommendation the owner must accept, decline, or
defer, with the audit's recommendation on it, then stop. Before posting any Loop
card, scrub secrets, personal data, session excerpts, account details, local host paths, and
unrelated private repository names (such as the private run-history repository
and other private repositories, and all private repository names on
public-repository or non-repository cards). For repository-owned work, set
`repo` to the owning repository's `owner/name` and name that owning `owner/name`
in the card text; for non-repository operator repairs such as host or sign-in
fixes, omit `repo`, pin `workspace` explicitly to the operator's recorded
non-shared personal Loop workspace (cross-checked via `setup_status`; fail
closed as a coverage gap and suppress host-only posts if unmapped or shared),
and route to the operator. On every card, use a deterministic `from` sender
derived from the job's history slug (truncated to Loop's 40-character limit), a
`question_key` of `<history slug>:<finding's stable title>`, and only the bare
UTC run timestamp (`YYYY-MM-DD-HHMMSS`) so catch-up resolves the matching
`runs/` report without scanning history or exposing local hostnames. Leave an
unchanged finding's still-open card untouched; before reposting under the same
key for materially new evidence, re-read the card via `loop.answer` and repost
only when confirmed still open or, after recording a verified mid-run owner
decline or deferral, when the new evidence still meets the reopen bar (never
repost on read failure, an accepted answer, or an unverified, non-owner, or
retracted answer; record read failures or unverified answers as per-card
coverage gaps and handle verified accepted answers normally). Loop wakes the
audit's chat on an answer; on Linux the key also ends with that chat's ID (see
[Loop answers on Linux](../MACHINE-SETUP.md#loop-answers-on-linux)), which the
prefix lookups below ignore. If Loop cannot take a card, the audit asks for that
decision in its chat instead.

A wake can still be missed, for example when a scheduled run's chat has ended,
so each run starts—before new audit work—by catching up on earlier `answered`
and `open` Loop cards across every resolved workspace (each target repository's
workspace and the operator's personal Loop workspace from the private history
README, cross-checked via `setup_status`, plus any distinct session default
workspace for pre-migration cards) and across every pagination cursor, without
limiting lookup to the three newest reports. Routine catch-up lists the current
slug with `loop.list` using the job's deterministic `from` sender and
`question_key_prefix`; predecessor-slug, recovery, or legacy pre-standard-sender
catch-up calls `loop.list` with `all_sessions: true` and `from` omitted (never
`mine: false`). Keys starting with `<slug>:` match directly; keys starting with
`<predecessor-slug>:` match only when the card names this target's owning
repository or its finding title verifies unambiguously against
`<predecessor-slug>/runs/` for this target; and any other legacy key starting
with `<slug>` or `<predecessor-slug>` followed by a non-colon separator matches
only when its finding title verifies unambiguously against `<slug>/runs/` (for
current-slug keys) or `<predecessor-slug>/runs/` for this target (for
predecessor-slug keys), resolving embedded run timestamps from that matching
directory and leaving ambiguous matches unrecorded as a coverage gap. Skip an `answered` card only when its Loop card ID is already in
`decisions.md` or, for legacy card-ID-less rows, when a decision for that
finding already exists for the card's embedded run timestamp (or, on pre-change
cards lacking one, a recorded decision date on or after the card's creation
timestamp). On systemic catch-up failures (failed or incomplete workspace
resolution, `loop.list`, or `loop.answer`, or a missing owner Loop identity when
unrecorded answered cards cannot be verified) or for any dynamically discovered
repository whose workspace is unmapped or was not covered by clean catch-up this
run, record a coverage gap and suppress Loop posts in each affected workspace or
unmapped repository until catch-up succeeds.

Read every Loop answer—live wake or catch-up—via `loop.answer` and verify it is
the card's current answer with `answeredBy` matching the owner's recorded Loop
identity; if unverified, retracted, or from another account, fail closed per
card by recording a coverage gap without writing `decisions.md`, handing off, or
suppressing unrelated Loop posts in that workspace. For verified accepted
repository work, hand it to the owning repository's Captain before appending the
finalized decision once to `decisions.md`, citing the answered Loop card ID (or
stating explicitly that no Loop card ID exists when Loop could not take a card
and the decision was taken in chat), along with the problem, approved scope, a
check that would prove it fixed, and the covering issue or an issue-ready draft.
Route verified accepted host or sign-in repairs to the operator before
recording. Use `managing-issues` for the draft and its approval preview before
any tracker write. If a Captain is unavailable, give the operator the private
handoff. Code edits, branches, and PRs belong to the Captain's delivery
workflow. Keep secrets, personal data, session excerpts, account details, local
host paths, and unrelated private repository names out of every Loop card and
public handoff (retaining only the card's own owning `owner/name` on
repository-owned cards and omitting all private repository names on
non-repository or public-repository cards).

## Shared run state

Keep one private Git repository at `~/.local/state/automation-runs` on each
host that writes history. A paired Sessions reader needs no clone. The [daily review](#the-daily-review-keeps-no-history) is
the exception. Keep large measurement caches on the host that produced them.

Copy these storage instructions into the private repository's README, and record
the owner's Loop identity, the operator's personal Loop workspace, and each
target repository's Loop workspace identifier there before enabling updated
prompts. If it provides a helper, document its commands there.

```markdown
# Automation runs

1. Clone the private repository if needed, then run
   `git -C ~/.local/state/automation-runs pull --rebase --autostash`.
   Read the owner's Loop identity and Loop workspace mappings recorded in this
   README, plus the slug's decisions and three newest reports across hosts for
   audit context (Loop catch-up queries Loop across all earlier runs rather than
   limiting lookup to those three reports). Give each repository target its own
   `<slug>-<repository name>`. When migrating a live job from a bare slug,
   record that predecessor in the pasted prompt and read its history for this
   target alongside the new slug's. Write new records under the new slug.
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
   date, run file, finding title, answered Loop card ID when decided on Loop,
   owner's words and scope, disposition (`accepted`, `declined`, `deferred`, or
   `already-fixed`), and any covering issue or PR. Check for an existing
   decision before appending or retrying. Commit and publish new decisions the
   same way as reports.
```

### The daily review keeps no history

The [daily review](daily-review.md) uses the personal vault as its only
record. It neither reads nor writes audit history. The owner approves
actions on Loop cards, or in the run's own chat when Loop cannot take one,
under the vault's permissions. When Sessions
audit reviews that conversation, it records personal material by category
only.
