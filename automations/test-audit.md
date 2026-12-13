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

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. At the start of each run, before new work, read the owner's Loop identity and workspace mappings from the private history README, cross-check workspaces via `setup_status`, and catch up on earlier `answered` and `open` Loop cards across the target repository's workspace plus the personal and any distinct default workspace across every pagination cursor rather than limiting lookup to the three newest reports: list the current slug with `loop.list` using this job's deterministic `from` sender (the history slug truncated to 40 characters) and `question_key_prefix`, and list any predecessor slug, recovery, or legacy pre-standard-sender cards with `all_sessions: true` and `from` omitted (never `mine: false`). Match keys starting with `[history slug]:` directly; match keys starting with `[predecessor slug]:` only when the card names this target's owning repository or its finding title verifies unambiguously against `[predecessor slug]/runs/` for this target; and match any legacy key with a non-colon separator after either slug only when its finding title verifies unambiguously against that slug's own `runs/` reports for this target (resolving embedded run timestamps from that matching directory and leaving ambiguous matches unrecorded as a coverage gap). Skip an `answered` card only when its Loop card ID is already in `decisions.md` or, for legacy card-ID-less rows, when a decision for that finding already exists for its embedded run timestamp (or, on pre-change cards lacking one, a recorded decision date on or after the card's creation timestamp). On systemic catch-up failure (failed or incomplete workspace resolution, `loop.list`, or `loop.answer`, or a missing owner Loop identity when unrecorded answered cards cannot be verified), record a coverage gap and suppress Loop posts in each affected workspace until catch-up succeeds. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas. Leave an unchanged finding's still-open card untouched; before reposting under the same key for materially new evidence, re-read it via `loop.answer` and repost only when confirmed still open or, after recording a verified mid-run owner decline or deferral, when the new evidence still meets the reopen bar (never repost on read failure, an accepted answer, or an unverified, non-owner, or retracted answer; record read failures or unverified answers as per-card gaps and handle verified accepted answers normally). Otherwise, post one Impeccable Loop card for each recommendation the owner must accept, decline, or defer, with your recommendation, `repo` set to the owning `owner/name`, that `owner/name` named in the card text, the deterministic `from` sender, `question_key` `[history slug]:[finding's stable title]`, and only the bare UTC run timestamp (`YYYY-MM-DD-HHMMSS`), after scrubbing secrets, personal data, session excerpts, account details, local host paths, and unrelated private repository names (retaining only the owning `owner/name` and omitting all private repository names on public-repository cards), then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead. Read every Loop answer—live wake or catch-up—via `loop.answer` and verify it is the card's current answer with `answeredBy` matching the owner's recorded Loop identity; if unverified, retracted, or from another account, fail closed per card by recording a coverage gap without writing `decisions.md`, handing off, or suppressing unrelated Loop posts in that workspace. Hand verified accepted work to the owning repository's Captain before appending the finalized decision once to `decisions.md`, citing the answered Loop card ID (or stating explicitly that no Loop card ID exists when decided in chat), record the answered Loop card ID in `decisions.md` when decided on Loop, and write follow-up reports to fresh files.

Apply the `ce-simplify-code` review criteria to the tests. Map each high-risk behavior or invariant to its protecting assertion and cite the strongest evidence.

- Declared: a test name or document claims coverage.
- Inspected: you read the assertion and traced the production path it exercises.
- Executed: you observed the matching test run and its result.
- Falsified: a deliberate break on that path made the test fail for the expected reason.

Run tests that write files only in an isolated scratch copy outside the target checkout. Introduce deliberate breaks only in that copy and discard it with its outputs. If isolation is unavailable, cite matching prior evidence or report what you inspected, executed, or could not verify.

Group gaps by cause and recommend the cheapest test that exercises the boundary. Include material counterevidence, rejected changes and their reasons, and risks you could not assess. Flag risks backed only by a test name or coverage percentage as unverified.
```
