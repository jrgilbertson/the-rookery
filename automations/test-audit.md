# Test audit

Review what the tests protect and where a regression could pass unnoticed.

- **Cadence:** Thursday at 21:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** `ce-simplify-code`, `managing-issues`, [Impeccable Loop](../MACHINE-SETUP.md#impeccable), read access to the target repository and its open issues, and [private run history](README.md#shared-run-state).

## Setup

Replace the angle-bracketed values and use a separate history slug for each repository. Validate the first run manually while the schedule is paused.

## Prompt

```text
Load `ce-simplify-code` and `managing-issues`. If a required skill cannot load, report it and stop.
Clone or update <your private automation-state repository> at `~/.local/state/automation-runs` and follow its README for storage. Read decisions and the three latest runs for `test-audit-<repository name>`, including any predecessor slug for this target.

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Loop cards for this job live in the owner's personal workspace: pass `workspace: "-"` on every `loop.post`, `loop.list`, and `loop.answer` call. Before new work, list this job's cards with `loop.list` (`from` is the history slug cut to 40 characters), following every cursor because pages run oldest first, keep the cards whose key starts with `[history slug]:`, read each answered card whose ID is not in `decisions.md` with `loop.answer`, and act on it as below. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas. Then post one Impeccable Loop card for each recommendation the owner must accept, decline, or defer, with your recommendation, the same `from`, `question_key` `[history slug]:[finding's stable title]`, the UTC run timestamp, and the owning `owner/name` in the card notes; omit `repo`. Leave a still-open card alone unless the evidence materially changed. Scrub secrets, personal data, session excerpts, account details, local host paths, and unrelated private repository names, and name no private repository on a public repository's card. Then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead. Hand accepted work to the owning repository's Captain, citing the Loop card ID and its workspace `-` (or saying the decision was made in chat), then append one line to `decisions.md`: `- **[finding title]**: **[accepted, declined, deferred, or already-fixed]** ([date], runs/[report file], Loop card [ID of every answered card for it] or chat, [covering issue or PR]). [Any limit or reopen condition the owner set]`. Write follow-up reports to fresh files.

Apply the `ce-simplify-code` review criteria to the tests. Map each high-risk behavior or invariant to its protecting assertion and cite the strongest evidence.

- Declared: a test name or document claims coverage.
- Inspected: you read the assertion and traced the production path it exercises.
- Executed: you observed the matching test run and its result.
- Falsified: a deliberate break on that path made the test fail for the expected reason.

Run tests that write files only in an isolated scratch copy outside the target checkout. Introduce deliberate breaks only in that copy and discard it with its outputs. If isolation is unavailable, cite matching prior evidence or report what you inspected, executed, or could not verify.

Group gaps by cause and recommend the cheapest test that exercises the boundary. Include material counterevidence, rejected changes and their reasons, and risks you could not assess. Flag risks backed only by a test name or coverage percentage as unverified.
```
