# Test audit

Find tests to delete, merge, repair, or speed up without losing protection, and find where a regression could pass unnoticed.

- **Cadence:** Thursday at 21:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** `ce-simplify-code`, `managing-issues`, [Impeccable Loop](../MACHINE-SETUP.md#impeccable), read access to the target repository, its open issues, and its CI records, and [private run history](README.md#shared-run-state).

## Setup

Replace the angle-bracketed values and use a separate history slug for each repository. Validate the first run manually while the schedule is paused.

Use a `ce-simplify-code` version with a test-value reviewer, added upstream in [October 2026](https://github.com/EveryInc/compound-engineering-plugin/pull/1859).

## Prompt

```text
Load `ce-simplify-code` and `managing-issues`. If a required skill cannot load, or `ce-simplify-code` has no test-value reviewer, report it and stop.
Clone or update <your private automation-state repository> at `~/.local/state/automation-runs` and follow its README for storage. Read decisions and the three latest runs for `test-audit-<repository name>`, including any predecessor slug for this target.

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Loop cards for this job live in the owner's personal workspace: pass `workspace: "-"` on every `loop.post`, `loop.list`, and `loop.answer` call. Before new work, list this job's cards with `loop.list` (`from` is the history slug cut to 40 characters), following every cursor because pages run oldest first, keep the cards whose key starts with `[history slug]:`, read each answered card whose ID is not in `decisions.md` with `loop.answer`, and act on it as below. Also read each still-open card from an earlier run with `loop.answer` and answer any waiting operator reply with `loop.reply`. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas. Then move each earlier run's still-open card to this chat, because Loop cannot wake a chat that has closed. Read it again with `loop.answer`. Act on an answer that arrived meanwhile only if an updated `decisions.md` does not list the card, because the earlier chat may still be open and have handled it, and answer any waiting reply. If it is still open, withdraw it with `loop.withdraw` (`all_sessions: true`, the same `from`, and a one-line `reason`). Once it is withdrawn, post its replacement right away, carrying over what the operator and earlier runs said on the old card, unless this run's evidence shows the finding is resolved or obsolete. Post one Impeccable Loop card for each other recommendation the owner must accept, decline, or defer. Give every card, replacements included, your recommendation, the same `from`, `question_key` `[history slug]:[finding's stable title]`, the UTC run timestamp, and the owning `owner/name` in the card notes; omit `repo`. Scrub secrets, personal data, session excerpts, account details, local host paths, and unrelated private repository names, and name no private repository on a public repository's card. Then stop; Loop wakes this chat on an answer. If Loop cannot take a card, ask for that decision in this chat instead. Hand accepted work to the owning repository's Captain, citing the Loop card ID and its workspace `-` (or saying the decision was made in chat), then append one line to `decisions.md`: `- **[finding title]**: **[accepted, declined, deferred, or already-fixed]** ([date], runs/[report file], Loop card [ID of every answered card for it] or chat, [covering issue or PR]). [Any limit or reopen condition the owner set]`. Write follow-up reports to fresh files.

Work in two passes and spend at least half the run on the first. Run tests that write files only in an isolated scratch copy outside the target checkout. Introduce deliberate breaks only in that copy and discard it with its outputs. If isolation is unavailable, cite matching prior evidence or report what you inspected, executed, or could not verify.

Pass 1, prune. Start from cost, which is easier to measure than a test's value. From CI records or a scratch run, list runtime and test count by suite, the slowest files, the largest files, and the files that mock the most of the repository's own modules. Take the costliest area that no recent run has covered, finish it, and name the areas left for later runs.

Give `ce-simplify-code` that area's test files as its scope, because without one it reviews only the branch's changes. Ask it to report without editing. For each test, name the behavior change that would make it fail, then choose one:

- Delete: no behavior change would, and no behavior worth protecting is behind it. It checks only its own mocks, repeats a constant, a guarantee of the framework or type system, or wording from source or docs, or checks that removed code is still gone. A test that fails only when the code is refactored without changing behavior belongs here too, such as one that pins class names, markup, or call counts nothing else relies on.
- Merge or delete: a named remaining test fails for the same break. Turn near copies that differ only by input into one table that keeps every distinct case, and test a shared helper once rather than through each caller.
- Repair: the behavior matters but this test cannot fail for it, because a mock decides the outcome, the expected value is computed the way the code computes it, or the test runs a copy of the logic. Give the assertion that would fail.
- Replace: the behavior matters, but mocks of the repository's own modules hide the real path. Name the complete-flow test that would cover it, and keep the old tests until that one exists and passes.
- Speed up: the test earns its place but spends its time on real waits, repeated setup, or repeated visits to the same page.
- Keep: it pins a distinct branch or boundary, a contract another system reads, a permission or data-loss rule, or a bug that happened. Tests that look alike can each qualify.

Prove each deletion in the scratch copy, one break for each behavior the test asserts. Where another test covers a behavior, break it and confirm that the named remaining test fails for the expected reason. Where a test is said to protect nothing, break the behavior it names and confirm it still passes, or show that the only edits that fail it leave behavior unchanged. Then remove the batch and measure what remains. Compare coverage by file with the same command and explain each file that lost lines or branches, but do not count unchanged coverage as proof. If a mutation tool runs on the area, list every mutant the old tests caught and the new ones miss. Search the repository for each removed file name and test title, and keep a test that a lesson or decision record names as the guard for a past bug. When a test stops rendering a component through its page, confirm that something still fails if the page forgets to pass a prop. Before changing a shared fixture, find every suite that imports it. Keep a test if any behavior it asserts lacks this proof, and report a test that already fails as a possible defect.

Prefer complete-flow tests for whether a feature works, and unit or property tests for logic with many inputs. Count the runtime a new browser test adds against what it replaces. When most of an area is surplus, compare pruning it with rewriting it from a list of the behaviors to protect.

Aim for a fifth fewer lines of test code in the area, so the run does not stop after a few easy finds. The target never justifies removing a test without proof: stop short and say why.

Recommend one ready-to-apply batch per area: each test's verdict, remaining test, and proof, with test count, lines, and seconds before and after. Fewer lines do not mean a faster run, so claim a speedup only from measured time. If nothing qualifies, list what you checked and why it stays.

Pass 2, gaps. Map each high-risk behavior or invariant to its protecting assertion and cite the strongest evidence.

- Declared: a test name or document claims coverage.
- Inspected: you read the assertion and traced the production path it exercises.
- Executed: you observed the matching test run and its result.
- Falsified: a deliberate break on that path made the test fail for the expected reason.

Group gaps by cause. Recommend the cheapest test that exercises the boundary, extending or replacing an existing test before adding one. Include material counterevidence, rejected changes and their reasons, and risks you could not assess. Flag risks backed only by a test name or coverage percentage as unverified.
```
