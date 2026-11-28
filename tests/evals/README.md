# Skill Eval conformance checks

Deterministic offline checks for Promptfoo Skill Eval suites under `evals/`.

[`fixtures/run-eval-checks.py`](fixtures/run-eval-checks.py) discovers every
`evals/*/check-fixtures.mjs` and `evals/*/package.json`, confirms the required
suites (`_template`, `active-learning`, `managing-issues`, `repo-captain`, and
`reviewing-prs`) are present, executes each suite's offline checks with Node.js,
and enforces `evals/*/package.json` `dependencies` parity against
`evals/_template/package.json` (with negative mutation checks proving a
`dependencies` mismatch fails loudly).

It also verifies in disposable temporary copies across **every discovered
suite** (including `_template`, `active-learning`, `managing-issues`,
`repo-captain`, and `reviewing-prs`) that `check-fixtures.mjs` fails when key
invariants break (auto-memory disabling, `Bash` and `NotebookEdit` omission,
per-run timeout, subscription auth, `dontAsk` permission mode, write-tool
denial, committed `package-lock.json`, `npm ci`, and isolated temporary `HOME`
and `CLAUDE_CONFIG_DIR`). Because those negative mutation checks match canonical
template patterns in `promptfooconfig.cjs`, `checks.mjs`, `prepare.sh`, and
`run.sh`, non-template config formatting fails loudly rather than silently
skipping mutation coverage.

It never installs packages or calls a model.
