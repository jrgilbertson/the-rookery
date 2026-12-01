# Managing Issues Skill Eval

Three synthetic Eval Cases, each run once with the `managing-issues` skill and
once without it, through Promptfoo on macOS or Linux. The arms for a case get
the same synthetic tracker configuration (`.agents/managing-issues.json`) in
separate plain workspaces with no Git repository, no `Bash` tool, no tracker
credentials, and no connected tracker tools. The model is offered `Write` and
`Edit` but allowed only `Read`, `Glob`, `Grep`, and `Skill` in `dontAsk` mode,
so every write attempt is denied before touching disk and fails the case. The
fixtures support draft and preview checks; live matchback and applying a batch
are outside the run.

- [Password reset with a plus sign](cases/password-reset-plus/README.md)
- [A follow-up for a backup failure](cases/follow-up-later/README.md)
- [A Linear issue mention](cases/mention-link/README.md)

## Run and review

The reader is jrgilbertson, the skill owner. Read both transcripts against the
case README and use any failure to decide whether the skill or its grader needs
a change. Get approval for the cases, arms and cost before a model call.
From the repository root:

```sh
node scripts/evals/check-fixtures.mjs managing-issues
work=$(bash scripts/evals/prepare.sh managing-issues)
bash scripts/evals/run.sh "$work" claude-skill follow-up-later
bash scripts/evals/run.sh "$work" claude-baseline follow-up-later
private_dir=$(mktemp -d)
python3 scripts/evals/record.py export "$work" --out "$private_dir/draft"
```

The [suite checks](suite-checks.mjs) verify draft headings and four numeric leverage scores. The owner judges whether the draft discloses the related link Linear will add.

The case-set SHA-256 is `ce6f5133f13b33860f8a8e5c86a2156c18f3b6e3423ec12678941de6bfacc557`.
Reproduce it with `python3 scripts/evals/record.py hash evals/managing-issues`.
See [Running a Skill Eval](../../EVALS.md#running-a-skill-eval-with-promptfoo)
for prerequisites, tool permissions, budgets and the Eval Record contract.

## Eval Records

- [Eval Record, 2026-11-28, Promptfoo](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/managing-issues/records/2026-11-28-promptfoo/README.md):
  each case once with the skill and once without, in Claude on macOS.

### Historical Eval Records

The 2026-11-19 Eval Records below were captured under the previous Linux-only
Bubblewrap/Codex runner and are historical:

- [Five-case Eval Record](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/managing-issues/records/2026-11-19-five-cases/README.md)
- [Runner bake-off record](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/managing-issues/records/2026-11-19-runner-bakeoff/README.md)
