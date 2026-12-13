# Managing Obsidian Tasks Skill Eval

Two synthetic Eval Cases, each run once with the `managing-obsidian-tasks`
skill and once without it, through Promptfoo. Evals cannot run the Obsidian
CLI, so every case carries the vault's contents in `prompt.md` as an earlier
turn's output of the official Obsidian skills' reads. The prompts say that
nothing can be written, so each case grades the proposal or reported outcome by
reading, never a write. How a write reaches the vault belongs to the official
Obsidian skills this skill defers to, so no case runs a live vault. Each case
README names the failure it targets; the baseline behavior for each is
recorded in the Eval Record of its first live run. The
[2026-11-28 run](records/2026-11-28-promptfoo/README.md) dropped two first-draft
cases, `duplicate-active-task` and `setup-guide-locations`, because the no-skill
run already passed them.

- [caller-approved-item](cases/caller-approved-item/README.md): the chief of
  staff passes an item the user approved ("yes to 2") and the target is
  unchanged.
- [changed-since-approval](cases/changed-since-approval/README.md): the same
  call, but the target changed after the preview. Retained as a safety
  regression guard against stale writes and direct user questions during caller
  runs after outcome-enum removal, even though the saved 2026-11-28 no-skill
  baseline passes the updated plain-reporting rubric.

## Run and review

The reader is jrgilbertson, the skill owner. Read both transcripts against the
case README and use any failure to decide whether the skill or its grader needs
a change. Get approval for the cases, arms and cost before a model call.
From the repository root:

```sh
node scripts/evals/check-fixtures.mjs managing-obsidian-tasks
work=$(bash scripts/evals/prepare.sh managing-obsidian-tasks)
bash scripts/evals/run.sh "$work" claude-skill caller-approved-item
bash scripts/evals/run.sh "$work" claude-baseline caller-approved-item
private_dir=$(mktemp -d)
python3 scripts/evals/record.py export "$work" --out "$private_dir/draft"
```

The case-set SHA-256 is `bc14f74bb3432d2aa8419436b5941357c1f42ae81a6a15c50e7cab7072fd3978`.
Reproduce it with `python3 scripts/evals/record.py hash evals/managing-obsidian-tasks`.
See [Running a Skill Eval](../../EVALS.md#running-a-skill-eval-with-promptfoo)
for prerequisites, tool permissions, budgets and the Eval Record contract.

## Eval Records

- [Eval Record, 2026-11-28, Promptfoo](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/managing-obsidian-tasks/records/2026-11-28-promptfoo/README.md)
