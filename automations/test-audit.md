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

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report with supported findings in leverage order, then stop. On the owner's reply, append each exact decision once to `decisions.md`, write follow-up reports to fresh files, and hand only accepted work to the owning repository's Captain.

Use the review criteria from `ce-simplify-code` to find tests worth simplifying. Map high-risk behaviors and invariants to the assertions that would catch a regression at the real boundary. For each, cite the strongest evidence you have:

- Declared: a test name or document claims coverage.
- Inspected: you read the assertion and traced the production path it exercises.
- Executed: you observed the matching test run and its result.
- Falsified: a deliberate break on that path made the test fail for the expected reason.

Run tests that write files only in an isolated scratch copy outside the target checkout. Make any deliberate break only in that copy, keep its outputs disposable, and discard it afterward. If isolation is unavailable, cite prior evidence that still matches the code or report what you inspected and what remains unknown.

Group gaps by cause and recommend the cheapest test that exercises the boundary. Include material counterevidence, rejected changes and their reasons, and risks you could not assess. Flag risks backed only by a test name or coverage percentage as unverified.
```
