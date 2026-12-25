# Agent entropy audit

Find duplicated rules, dead code, stale guidance, and checks that have stopped catching regressions.

- **Cadence:** Saturday at 07:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** Read access to the target, PRs and reviews, installed diagnostics, current primary sources for stack-specific claims, `managing-issues` and read access to open and closed issues, [Impeccable Loop](../MACHINE-SETUP.md#impeccable), and [private run history](README.md#shared-run-state).

## Setup

Use `agent-entropy-audit-<repository name>` for this target. When replacing a coding standards audit, copy its decisions from `coding-standards-audit-<repository name>/decisions.md` and leave the new slug's `runs/` empty for the first entropy baseline. Validate the first run manually with the schedule paused.

## Prompt

```text
Load `managing-issues`. If it cannot load, report it and stop.
Clone or update <your private automation-state repository> at `~/.local/state/automation-runs` and follow its README for storage. Read decisions and the three latest runs for `agent-entropy-audit-<repository name>`, including any predecessor slug for this target.

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Loop cards for this job live in the owner's personal workspace: pass `workspace: "-"` on every `loop.post`, `loop.list`, and `loop.answer` call. Before new work, list this job's cards with `loop.list` (`from` is the history slug cut to 40 characters), following every cursor because pages run oldest first, keep the cards whose key starts with `[history slug]:`, read each answered card whose ID is not in `decisions.md` with `loop.answer`, and act on it as below. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas. Then post one Impeccable Loop card for each recommendation the owner must accept, decline, or defer, with your recommendation, the same `from`, `question_key` `[history slug]:[finding's stable title]`, the UTC run timestamp, and the owning `owner/name` in the card notes; omit `repo`. Leave a still-open card alone unless the evidence materially changed. Scrub secrets, personal data, session excerpts, account details, local host paths, and unrelated private repository names, and name no private repository on a public repository's card. Then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead. Hand accepted work to the owning repository's Captain, citing the Loop card ID and its workspace `-` (or saying the decision was made in chat), then append one line to `decisions.md`: `- **[finding title]**: **[accepted, declined, deferred, or already-fixed]** ([date], runs/[report file], Loop card [ID of every answered card for it] or chat, [covering issue or PR]). [Any limit or reopen condition the owner set]`. Write follow-up reports to fresh files.

With no prior entropy run for this target, survey the whole repository for a baseline. On later runs, inspect changes since the last run, check whether fixes and ratchets held, and take one targeted pass over remaining baseline debt. A ratchet caps existing violations at their current count and tightens as they fall. Use installed diagnostics in non-interactive, read-only mode. Inspect wrappers for hidden cache or build writes. Skip tools that need installs, downloads, or checkout writes and record gaps. Use counts from existing checks.

- Guardrails. Look for changed suppressions, allowlists, disabled rules, or looser thresholds. Outside generated, vendored, or build output, check whether each non-obvious exception still has a reason.
- Comments and docs. Flag stale guidance, session narration, commented-out code, and comments that explain away a defect. Look up each tracker issue that a comment says it is waiting for, including closed issues. When that issue is done or canceled, flag the comment and recommend removing it or naming the open issue that now covers the work. Preserve constraints the code cannot express and pointers to decisions. Where a type, assertion, or test can enforce the rule, propose it.
- Dead code and duplicated rules. Check dynamic entry points and public exports before declaring files, dependencies, flags, or scaffolding unused. Trace repeated business rules across layers and flag differences that affect behavior.
- Standards. Compare code conventions with actual source, recent reviews, installed versions, and relevant primary sources. For code repositories, review `CODING_STANDARDS.md` or propose a short first edition. For documentation or skill repositories, use their existing convention docs. Flag conflicts with global instructions or duplication in `AGENTS.md`. Identify rules an existing tool could enforce and stale rules worth retiring.

For each recommendation, show what enforces the rule now, the edit or check that would improve it, and any dated primary source behind an external claim. Apply proposed rules to new or materially changed code first and scope older cleanup separately when needed. Report uncertainty, skipped areas, and reasons to leave working code alone. A run can finish with no changes warranted.
```
