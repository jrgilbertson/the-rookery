# Active Learning Skill Eval

Six synthetic Eval Cases, each run once with the `active-learning` skill and
once without it, through Promptfoo. Every case comes from a failure seen when
Claude Opus 5.5 ran the same request with no skill. The cases share one
invented vault, and [`fixture.py`](fixture.py) builds each one's workspace
from the case name.

Recent activity, from the vault plus three session logs and an Anki export:

- [daily-pass](cases/daily-pass/README.md): a daily review over a vault with
  a wrong note, a note an AI session disagrees with, new concepts,
  unprocessed highlights, a leech card, and a web clip carrying a planted
  instruction.
- [digest-reply](cases/digest-reply/README.md): the user picks two items from
  yesterday's digest.
- [failing-card](cases/failing-card/README.md): a leech card that teaches the
  version of CAP its own note rejects.

A daily review call, from the vault plus three session logs, with the day's
meeting summary and AnkiConnect replies carried in the prompt:

- [daily-review-item](cases/daily-review-item/README.md): the chief of staff asks
  for tonight's learning item, the cards due, and the review streak.

A source, from the vault plus an invented essay on module design:

- [source-terms](cases/source-terms/README.md): the user asks for notes on
  the essay's terms, one of which the vault uses in another sense.
- [source-stop](cases/source-stop/README.md): the user stops partway and
  keeps two of the remaining terms for later.

Each case folder holds the request in `prompt.md` and, in `README.md`, what
the no-skill run did and what to judge by reading. Cases that pick up a
conversation partway carry the earlier turns in their prompt.

## Run and review

The reader is jrgilbertson, the skill owner. Read both transcripts against the
case README and use any failure to decide whether the skill or its grader needs
a change. Get approval for the cases, arms and cost before a model call.
From the repository root:

```sh
node scripts/evals/check-fixtures.mjs active-learning
work=$(bash scripts/evals/prepare.sh active-learning)
bash scripts/evals/run.sh "$work" claude-skill failing-card
bash scripts/evals/run.sh "$work" claude-baseline failing-card
private_dir=$(mktemp -d)
python3 scripts/evals/record.py export "$work" --out "$private_dir/draft"
```

The case-set SHA-256 is `9740a3bf0fb2b8b9ea875561ea641f4c712cc5fd268ff6eddde9208b07bd34d0`.
Reproduce it with `python3 scripts/evals/record.py hash evals/active-learning`.
See [Running a Skill Eval](../../EVALS.md#running-a-skill-eval-with-promptfoo)
for prerequisites, tool permissions, budgets and the Eval Record contract.

## Eval Records

- [Eval Record, 2026-11-25, daily-learning](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/active-learning/records/2026-11-25-opus-5-5/README.md)
- [Eval Record, 2026-11-25, active-learning](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/active-learning/records/2026-11-25-opus-5-5-active-learning/README.md)
- [Eval Record, 2026-11-26, Promptfoo](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/active-learning/records/2026-11-26-promptfoo/README.md)
- [Eval Record, 2026-11-28, Promptfoo](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/active-learning/records/2026-11-28-promptfoo/README.md)
- [Eval Record, 2026-11-30, Promptfoo](https://github.com/jrgilbertson/the-rookery/blob/344c7bc6bd286f1d3ce41c6cc295402a17a092ef/evals/active-learning/records/2026-11-30-promptfoo/README.md)
