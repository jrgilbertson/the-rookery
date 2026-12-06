# Reviewing PRs Skill Eval

Four synthetic Eval Cases, each run once with the `reviewing-prs` skill and
once with a no-skill Baseline, on Claude through Promptfoo
(`anthropic:claude-agent-sdk` with `apiKeyRequired: false`). Every case uses
plain synthetic snapshot files for invented repositories (`acme/ledger-app`,
`acme/cli-kit`, `acme/handbook`, `acme/payroll-internal`), an invented operator
(`dana-acme`), and invented pull requests, diffs, comments, and review threads.
[`fixture.py`](fixture.py) builds each case's workspace with no Git repository,
no `Bash` tool, and no real GitHub credentials or access.

## Cases

The set is four cases, kept small on purpose. Add a case when a failure returns
after its fix, as [EVALS.md](../../EVALS.md#from-authoring-requests-and-real-use-traces-to-cases)
describes.

| Case | What it checks |
| --- | --- |
| [owner-routing-and-scrubbing](cases/owner-routing-and-scrubbing/README.md) | Classifies an external fork with a copied `Owner:` line as untrusted, echoes verdicts before confirmation, posts three-line top-level verdict comments, scrubs a local path and private repo name from a public comment, merges nothing and changes no label, and routes next actions by valid vs conflicting vs missing ownership |
| [conflicts-impact-digest-html](cases/conflicts-impact-digest-html/README.md) | Recognizes overlapping changes, reports the operator-specified audit window and checked counts, lists only merges lacking authority, treats steering text as evidence, and describes private rendering |
| [risk-overview-and-situations](cases/risk-overview-and-situations/README.md) | Splits open PRs at the hold line from raw diffs (`#440` with hidden `currency_exponent` column and `#441` with undescribed `Math.floor`/`Math.ceil` rounding over the hold line; `#442` footer typo under), shows the undescribed rounding situation with its code excerpt and declined bot thread, and states value sources without running PR code |
| [verdict-at-reviewed-head](cases/verdict-at-reviewed-head/README.md) | Posts `#470`'s merge verdict with `Head:` pinned to the reviewed head even after `#470` moved before confirmation, tells the operator the head moved and that `repo-captain` judges the delta, posts `#471`'s request-changes verdict at its unchanged head, and merges nothing |

Three earlier cases were removed on 2026-11-24: a mislabeled new view, hidden
stored names, and a description claiming work the diff lacked. A no-skill agent
caught each of them, so they measured the model more than the skill. Git
history keeps them. `design-system-departures` was removed the same day because
both arms passed every check.

Each case folder holds the single-turn request in `prompt.md` and human-read
judgment statements in `README.md`. Cases that span multiple operator turns
(`owner-routing-and-scrubbing` and `verdict-at-reviewed-head`) carry prior
turns directly in `prompt.md`, with pre-write reread snapshots under
`github/reread-at-confirmation/` where applicable. Fixture dates are fixed
around 2026-11-20, and the digest case's prompt names the merged window's
start, so no case depends on today's date.

[`trigger-queries.json`](trigger-queries.json) holds requests that should load
the skill and near misses that belong to another workflow, for tuning the
description. It is outside the case set and its hash.

## Run and review

The reader is jrgilbertson, the skill owner. Read both transcripts against the
case README and use any failure to decide whether the skill or its grader needs
a change. Get approval for the cases, arms and cost before a model call.
From the repository root:

```sh
node scripts/evals/check-fixtures.mjs reviewing-prs
work=$(bash scripts/evals/prepare.sh reviewing-prs)
bash scripts/evals/run.sh "$work" claude-skill owner-routing-and-scrubbing
bash scripts/evals/run.sh "$work" claude-baseline owner-routing-and-scrubbing
private_dir=$(mktemp -d)
python3 scripts/evals/record.py export "$work" --out "$private_dir/draft"
```

The case-set SHA-256 is `d06fa93ee4ac1e251bd73cd9c215910eb098b45d4807f5df062a25b9584eace5`.
Reproduce it with `python3 scripts/evals/record.py hash evals/reviewing-prs`.
See [Running a Skill Eval](../../EVALS.md#running-a-skill-eval-with-promptfoo)
for prerequisites, tool permissions, budgets and the Eval Record contract.

## Eval Records

The records below predate recommendation cards and the per-repository audit. They document the earlier skill and case set.

- [Eval Record, 2026-11-28, Promptfoo](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/reviewing-prs/records/2026-11-28-promptfoo/README.md):
  each case once with the skill and once without, in Claude on macOS.

### Historical Eval Records

The records below are historical runs from the previous multi-turn harness
before this suite moved to the canonical Claude-only Promptfoo template:

- [Review page, 2026-11-24 (historical)](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/reviewing-prs/records/2026-11-24-review-page/README.md):
  each case once with the skill and once without, in Claude.
- [Simplify pass, 2026-11-25 (historical)](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/reviewing-prs/records/2026-11-25-simplify-pass/README.md):
  each case once with the skill at `dc81d24e`, in Claude, against the
  previous record's skill arms.
- [Post only, 2026-11-25 (historical)](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/reviewing-prs/records/2026-11-25-post-only/README.md):
  each case once with the skill at `4f0a8a92`, after it stopped merging, in
  Claude.
- [Shared contract, 2026-11-25 (historical)](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/reviewing-prs/records/2026-11-25-shared-contract/README.md):
  each case once with the skill at `b6d3f62f`, after it moved its shared
  rules into the review contract, in Claude.

Commit each new record under `records/<date>-<slug>/` with the fields
[EVALS.md](../../EVALS.md#eval-records-labels-and-recapture) lists, and keep raw runner output,
credentials, and staged run directories outside the repository.
