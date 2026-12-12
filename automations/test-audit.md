# Test audit

Review what the tests protect and where a regression could pass unnoticed.

- **Cadence:** Thursday at 21:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** `ce-simplify-code`, `managing-issues`, read access to the target repository and its open issues, and [private run history](README.md#shared-run-state).

## Setup

Replace the angle-bracketed values and use a separate history slug for each repository. Validate the first run manually while the schedule is paused.

## Prompt

```text
Load `ce-simplify-code` and `managing-issues`. If a required skill cannot load, report it and stop.
Clone or update <your private automation-state repository> at `~/.local/state/automation-runs` and follow its README for storage. Read decisions and the three latest runs for `test-audit-<repository name>`, including any predecessor slug for this target.

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas. Post one Impeccable Loop card for each recommendation the owner must accept, decline, or defer, with your recommendation on it and a question key made from this job's history slug and the finding's stable title, then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead. On each answer, append the exact decision once to `decisions.md`, write follow-up reports to fresh files, and hand only accepted work to the owning repository's Captain. At the start of each run, before new work, read the answers to the cards for every earlier finding with no decision in `decisions.md`, building each key from the finding's title in its run report, and record each the same way.

Apply the `ce-simplify-code` review criteria to the tests. Map each high-risk behavior or invariant to its protecting assertion and cite the strongest evidence.

- Declared: a test name or document claims coverage.
- Inspected: you read the assertion and traced the production path it exercises.
- Executed: you observed the matching test run and its result.
- Falsified: a deliberate break on that path made the test fail for the expected reason.

Run tests that write files only in an isolated scratch copy outside the target checkout. Introduce deliberate breaks only in that copy and discard it with its outputs. If isolation is unavailable, cite matching prior evidence or report what you inspected, executed, or could not verify.

Group gaps by cause and recommend the cheapest test that exercises the boundary. Include material counterevidence, rejected changes and their reasons, and risks you could not assess. Flag risks backed only by a test name or coverage percentage as unverified.
```
