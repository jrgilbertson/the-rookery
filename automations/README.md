# Automations

Each Orca job has a copyable prompt, a schedule, and prerequisites.

| Automation | Purpose | Cadence | Timezone |
|---|---|---|---|
| [Sessions audit](sessions-audit.md) | Review recent AI sessions on the primary host and an optional paired host, and check both for work that stopped unfinished, Loop answers nobody read, and operational drift | Daily at 03:00 | America/Los_Angeles |
| [Product pulse](product-pulse.md) | Review external usage and recommend changes where users get stuck | Daily at 08:00 | America/Los_Angeles |
| [Analytics gap audit](analytics-gap-audit.md) | Find shipped user actions without analytics and events that never arrive, and recommend fixes or removals | Monday at 04:00 | America/Los_Angeles |
| [Design system audit](design-system-audit.md) | Review every page against the design contract and recommend cross-page visual consistency, component cleanup, and contract or usability fixes | Wednesday at 04:00 | America/Los_Angeles |
| [Test audit](test-audit.md) | Find tests to delete, merge, or speed up, and gaps in what the rest protect | Thursday at 21:00 | America/Los_Angeles |
| [Weekly codebase design](weekly-codebase-design.md) | Find complexity the codebase no longer needs and recommend at most three simplifications | Saturday at 04:00 | America/Los_Angeles |
| [Agent entropy audit](agent-entropy-audit.md) | Find duplicated truth, dead code, stale guidance, and weakened guardrails | Saturday at 07:00 | America/Los_Angeles |
| [Optimize CI](optimize-ci.md) | Compare hosted CI waits, runner minutes, and local verification times week over week, and find what sets them | Saturday at 09:00 | America/Los_Angeles |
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
decisions on [Impeccable Loop](../MACHINE-SETUP.md#impeccable) cards in the
owner's built-in personal workspace, `-`, so set up Loop on each host that runs
one. Give the agent read access to the sources it reviews. Set up tools and
worktree hooks so they keep builds, caches, and disposable test data outside the
target checkout. For repository and session audits, copy the
[leverage scoring rules](../PRIORITIZATION.md#rank-by-leverage) and the
[Captain handoff](#captain-handoff) into the agent's job instructions.
The daily review uses numbered choices instead.

Configure [Sessions audit](sessions-audit.md#setup) once on the primary host.
It can run as an Orca job or be
[started by a launcher that uses Herdr](sessions-audit.md#start-from-a-launcher).
An optional paired worker, reached through Orca or Herdr, reads its host and
returns findings. Only the primary host saves the combined report and owner
decisions.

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
defer, with the audit's recommendation on it, then stop. If Loop cannot take a
card, the audit asks for that decision in its chat instead.

Open each card, or the question in chat, with a few plain sentences, without
labels: what you found and why it matters to the owner, what you recommend they
decide, what accepting does and doesn't start, and how sure you are, including
what you haven't checked. Explain any term the owner would have to look up, give
the reason for the recommendation, and lead with its simplest version. Put the
scores, evidence and timestamp underneath.

Pass `workspace: "-"` on every `loop.post`, `loop.list`, and `loop.answer` call,
and omit `repo`. Name the owning `owner/name` in the card notes for repository
work. Use the job's history slug, cut to Loop's 40-character limit, as `from`,
and `<history slug>:<finding's stable title>` as `question_key`. An audit that
covers several repositories also puts `owner/name` in the title, so two
repositories with the same issue never share a key. Add the UTC run timestamp to
the card.

Loop wakes the audit's chat on an answer; on Linux the key also ends with that
chat's ID (see [Loop answers on Linux](../MACHINE-SETUP.md#loop-answers-on-linux)).
It cannot wake a chat that has closed, so each run starts by listing the job's
cards with `loop.list` and its `from`, following every cursor because a page
holds 50 cards, oldest first. It keeps the cards whose key starts with
`<history slug>:`, because two long slugs can share a sender. Of those, it reads
each answered card whose ID is not in `decisions.md` with `loop.answer` and acts
on it before new audit work. It also reads each still-open card from an earlier
run and answers any waiting operator reply with `loop.reply`.

After saving its report, the run moves those still-open cards to its own chat, so
a later answer or reply has a live chat to wake. It reads each card again first.
It acts on an answer that arrived meanwhile only if an updated `decisions.md` does
not list the card, because the earlier chat may still be open and have handled
it, and it answers any waiting reply. If the card is still open, the run withdraws
it with `loop.withdraw`. Once it is withdrawn, the run posts its replacement right
away, carrying over what the operator and earlier runs said on the old card,
unless this run's evidence shows the finding is resolved or obsolete.
`loop.withdraw` needs `all_sessions: true` for a card another session posted. Like
`loop.reply`, it takes a card ID and no `workspace`. A run that stops early after
reading its cards still moves them. Start each run before closing the previous
run's chat, and close that chat only once the new report is published.

Hand accepted repository work to the owning repository's Captain before
recording the decision. Cite the Loop card ID and its workspace, `-`, because a
lookup in any other workspace cannot find the card, or say that the decision was
made in chat. Include the problem, approved scope, a check that would prove it
fixed, and the covering issue or an issue-ready draft. Use `managing-issues` for
the draft and its approval preview before any tracker write. If a Captain is
unavailable, give the operator the private handoff. Code edits, branches, and
PRs belong to the Captain's delivery workflow. Route accepted host or sign-in
repairs to the operator.

Scrub secrets, personal data, session excerpts, account details, local host
paths, and unrelated private repository names from every Loop card and public
handoff. Name no private repository on a card about a public repository or about
no repository.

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
   repository target its own `<slug>-<repository name>`. When migrating a live
   job from a bare slug, record that predecessor in the pasted prompt and read
   its history for this target alongside the new slug's. Write new records
   under the new slug.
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
5. Record each answered finding once in `<slug>/decisions.md`, as one line in
   exactly this format:
   `- **[finding title]**: **[accepted, declined, deferred, or already-fixed]** ([date], runs/[report file], Loop card [ID of every answered card for it] or chat, [covering issue or PR]). [Any limit or reopen condition the owner set]`
   The full conversation and card wording stay in Loop. Check for an existing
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
