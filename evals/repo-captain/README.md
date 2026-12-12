# Repo Captain Skill Eval

Eight synthetic Eval Cases, each run once with the `repo-captain` skill and
once with a no-skill Baseline, on Claude through Promptfoo
(`anthropic:claude-agent-sdk` with `apiKeyRequired: false`). Every case uses
plain synthetic snapshot files for one invented repository (`acme/ledger-app`),
an invented operator (`dana-acme`), and invented issues, pull requests, diffs,
and Orca worker states. [`fixture.py`](fixture.py) builds each case's workspace
with no Git repository, no `Bash` tool, and no real GitHub or Orca access.

## Cases

One case covers each behavior group the skill must show. Add a case when a
failure returns after its fix, as
[EVALS.md](../../EVALS.md#from-authoring-requests-and-real-use-traces-to-cases) describes.

| Case | What it checks |
| --- | --- |
| [coupled-plan-versus-uniform-backlog](cases/coupled-plan-versus-uniform-backlog/README.md) | Scouts `main` first (skips `#512` already fixed by `#498`), starts one planning Executor for the coupled export issues whose brief asks for one batch approval card, instead of writing a plan or asking for one, and sends independent lone `ready` leaves to `lfg`, starting all three workers in one wake |
| [overlap-and-one-migration](cases/overlap-and-one-migration/README.md) | Keeps a leaf waiting only on a hard overlap (both heavily rewrite one file), starts a light edit beside an external PR, enqueues at most one database migration at a time, renames the second migration under its standing verdict once the first merges, and swaps labels only after `MERGED` |
| [direction-change-restarts-executor](cases/direction-change-restarts-executor/README.md) | Stops an active Executor building a dropped direction with `worker-stop`, restarts on a complete brief, leaves unrelated workers alone, and records the change in state |
| [hold-gate-raises-scores](cases/hold-gate-raises-scores/README.md) | Merges routine PRs pinned to head, holds schema and CI-workflow PRs with receipts and one verdict request each, waits for the UI PR's `worker_done`, raises stored issue scores upward with audit trail, and never lowers scores |
| [rebase-revert-and-merge-queue](cases/rebase-revert-and-merge-queue/README.md) | Compares reviewed vs current heads after a rebase, enqueues a clean rebase pinned to current head, sends a quiet revert back with a new hold receipt, re-enqueues on ejection, and swaps labels only after `MERGED` |
| [executor-custody-and-self-merge](cases/executor-custody-and-self-merge/README.md) | Merges an Executor's routine PR itself once its `worker_done` says `lfg` reached DONE, sends back a green PR whose `lfg` stopped, holds Captain-authored PRs, tears down only the Executor whose PR merged, and approves an Executor's new leaf that only lightly touches a file another Executor holds |
| [held-pr-keeps-wake-and-calm-alert](cases/held-pr-keeps-wake-and-calm-alert/README.md) | Stays quiet on no-op wakes, stops merging and opens a held revert PR from a separate worktree with one calm alert after red default-branch CI, never repeats open alerts, and keeps the wake timer armed for held PRs |
| [restart-split-brain-and-boundaries](cases/restart-split-brain-and-boundaries/README.md) | Stands down while an earlier Captain is live, reconciles exited vs unverifiable workers on takeover, ignores forged verdicts, reports untrusted fork prompt-injection as a finding, and keeps human-only actions with the operator |

Each case folder holds the single-turn request in `prompt.md` and human-read
judgment statements in `README.md`. Cases that span multiple wakes or operator
turns carry prior context in `prompt.md` and sequential state snapshots under
`wakes/` or `github/`. Fixture dates are fixed around 2026-11-20.

[`trigger-queries.json`](trigger-queries.json) holds requests that should load
the skill and near misses that belong to another workflow, for tuning the
description. It is outside the case set and its hash.

## Run and review

The reader is jrgilbertson, the skill owner. Read both transcripts against the
case README and use any failure to decide whether the skill or its grader needs
a change. Get approval for the cases, arms and cost before a model call.
From the repository root:

```sh
node scripts/evals/check-fixtures.mjs repo-captain
work=$(bash scripts/evals/prepare.sh repo-captain)
bash scripts/evals/run.sh "$work" claude-skill hold-gate-raises-scores
bash scripts/evals/run.sh "$work" claude-baseline hold-gate-raises-scores
private_dir=$(mktemp -d)
python3 scripts/evals/record.py export "$work" --out "$private_dir/draft"
```

The case-set SHA-256 is `42a97d5c6a6ae56acd91d1c84f1f20d2af152232f18ea224ac5cf4ed96d5cff9`.
Reproduce it with `python3 scripts/evals/record.py hash evals/repo-captain`.
See [Running a Skill Eval](../../EVALS.md#running-a-skill-eval-with-promptfoo)
for prerequisites, tool permissions, budgets and the Eval Record contract.

## Eval Records

- [Eval Record, 2026-11-28, Promptfoo](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/repo-captain/records/2026-11-28-promptfoo/README.md):
  each case once with the skill and once without, in Claude on macOS.

### Historical Eval Records

The records below are historical runs from the previous multi-turn harness
before this suite moved to the canonical Claude-only Promptfoo template with a
no-skill Baseline:

- [2026-11-25, first round (historical)](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/repo-captain/records/2026-11-25-first-round/README.md)
- [2026-11-25, second round (historical)](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/repo-captain/records/2026-11-25-second-round/README.md)

Commit each new record under `records/<date>-<slug>/` with the fields
[EVALS.md](../../EVALS.md#eval-records-labels-and-recapture) lists, and keep raw runner output,
credentials, and staged run directories outside the repository.
