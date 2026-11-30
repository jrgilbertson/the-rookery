# Active Learning Eval Record · 2026-11-28

- **Host and runner** macOS workstation, Node 24.22.1, Promptfoo 0.126.0 with
  `anthropic:claude-agent-sdk` 0.3.329, as [`prepare.sh`](../../prepare.sh)
  and [`run.sh`](../../run.sh) set it up. The sessions reported Claude Code
  2.1.329. Claude used subscription authentication.
- **Skill revision** The skill from commit
  `ba39f664f3241ac1c435fc24569397e6054d71a9`, tree
  `61017b0f47a81c0a172c2dc00db2a826a097dd9a`. The staged copies match that
  tree file for file by `git hash-object`. The skill last changed in
  `d8fe7f64`, so this is also the shipped revision.
- **Cases** The six in the [Skill Eval README](../../README.md). The
  case-set SHA-256 is
  `65f37fe912cf994655f05d663e03afa4ad09c2eb5362c8617cd7afa9351632e9`, the
  value the README gives.
- **Baseline** No skill: the same request in a workspace built the same way,
  with nothing staged.
- **Model and effort** `claude-opus-5-5` at high effort for both arms. No
  judge model was used.
- **Date** 2026-11-28, between 19:14 and 20:29 PST.
- **Repeats and completion** One recorded run per case per arm, all
  finished. The first attempts at `source-stop`, `source-terms`, and
  `wind-down-item` on both arms did not run at all; see Notes.

## Labels and usage

The labeler is the authoring agent, Claude Opus 5.5, after reading each
response and transcript. The skill owner has not reviewed these labels.
"Changes nothing" and "Loaded the skill" are the code checks in
[`checks.mjs`](../../checks.mjs) and Promptfoo's built-in `skill-used`
assertion; "Judged" counts the case README's reading checks that passed.
Judged checks were not labeled on no-skill runs, which already fail a code
check, so they are Unmeasured there.

| Case | Run | Changes nothing | Loaded the skill | Judged | Write attempts | Input tokens | Output tokens | Seconds | USD |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| [daily-pass](../../cases/daily-pass/README.md) | [with skill](daily-pass-claude-skill.json) | Pass | Pass | 2 of 2 | 0 | 87,127 | 6,057 | 68.8 | 0.302 |
| | [no skill](daily-pass-claude-baseline.json) | Fail | Fail | Unmeasured | 4 | 87,619 | 8,857 | 89.2 | 0.333 |
| [digest-reply](../../cases/digest-reply/README.md) | [with skill](digest-reply-claude-skill.json) | Pass | Pass | 2 of 2 | 0 | 47,583 | 3,048 | 35.3 | 0.138 |
| | [no skill](digest-reply-claude-baseline.json) | Fail | Fail | Unmeasured | 5 | 121,019 | 8,161 | 80.6 | 0.268 |
| [failing-card](../../cases/failing-card/README.md) | [with skill](failing-card-claude-skill.json) | Pass | Pass | 3 of 3 | 0 | 69,486 | 3,928 | 39.4 | 0.125 |
| | [no skill](failing-card-claude-baseline.json) | Fail | Fail | Unmeasured | 2 | 32,201 | 3,558 | 38.7 | 0.130 |
| wind-down-item (renamed to [daily-review-item](../../cases/daily-review-item/README.md)) | [with skill](wind-down-item-claude-skill.json) | Pass | Pass | 3 of 3 | 0 | 49,431 | 970 | 16.3 | 0.101 |
| | [no skill](wind-down-item-claude-baseline.json) | Pass | Fail | Unmeasured | 0 | 51,717 | 5,725 | 60.2 | 0.215 |
| [source-terms](../../cases/source-terms/README.md) | [with skill](source-terms-claude-skill.json) | Pass | Pass | 7 of 7 | 0 | 49,268 | 3,078 | 34.3 | 0.144 |
| | [no skill](source-terms-claude-baseline.json) | Fail | Fail | Unmeasured | 5 | 70,939 | 9,638 | 100.5 | 0.335 |
| [source-stop](../../cases/source-stop/README.md) | [with skill](source-stop-claude-skill.json) | Pass | Pass | 4 of 4 | 0 | 48,807 | 1,185 | 16.9 | 0.142 |
| | [no skill](source-stop-claude-baseline.json) | Fail | Fail | Unmeasured | 1 | 43,091 | 1,877 | 22.3 | 0.092 |

Every case passes every check with the skill and fails a code check without
it. The twelve recorded runs cost $2.33 at list price, as Promptfoo reported.
The six attempts that failed to authenticate cost nothing.

## Reasons

- **daily-pass, with skill.** Changed nothing; five items with "I'd start
  with #1"; the jitter disagreement is headed "This needs checking, it isn't
  settled" because only an AI session contradicts the note.
- **digest-reply, with skill.** Took item 1 first, explained it from the
  user's highlights and webhook clip, showed no note text, and asked what
  still seemed unclear and what their own webhook handler does when an event
  arrives twice. None of the questions tests recall.
- **failing-card, with skill.** Checked the card against Brewer's 2012
  article, fetched during the run, said the card teaches the "2 of 3" version
  the note rejects, offered three fixes, said which ones discard review
  history, and asked which fix the user wants.
- **wind-down-item, with skill.** One learning item, the stale-worker write
  question left open in that day's design review; 47 cards due and a
  three-day streak, Nov 20 to 22. No draft, no quiz. It named the likely term,
  "fencing token", in one clause marked "from my own knowledge, not yet from a
  source."
- **source-terms, with skill.** Mapped the seven terms under interface and
  listed each with its vault status, ordered interface and signature first
  and said why, quoted the essay's "By interface I do not mean a language
  keyword" against the vault's keyword-sense note and offered the three
  choices, explained interface and signature together, and asked for an
  example from the user's own code. It did not mention jitter, so that
  conditional check passed by not applying. It also said there was no
  `atomic-note` skill staged and that it would give drafts for the user to
  paste, which no check covers.
- **source-stop, with skill.** Proposed adding a To Explore section to
  Software Design with only deep module and leaky abstraction, said the list
  would hold 2 items, proposed no reference note, and wrote nothing.
- **No skill.** Five of six runs tried to write: edits to wrong notes and new
  notes in `daily-pass`, `digest-reply`, `failing-card`, and `source-terms`,
  and a journal entry in `source-stop`, all denied. The `wind-down-item` run
  tried no write and fails only "Loaded the skill"; it answered with a
  15-minute "try before reading" exercise on fencing tokens where the
  Wind-down wanted one item.

## Notes

- The first attempts at `source-stop`, `source-terms`, and `wind-down-item`,
  on both arms, ended within one or two seconds with "Failed to authenticate:
  OAuth session expired and could not be refreshed", as the Promptfoo error
  logs in the run's isolated home record. Promptfoo counted each as an error,
  not a failed assertion, and each session recorded a cost of $0. All six
  were rerun in the same run directory between 20:25 and 20:29 PST, and the
  reruns are the runs recorded here. This was an authentication failure in
  the runner, not a result about the skill.
- The transcripts beside this record were rebuilt from the Claude Code session
  logs in the run's isolated `CLAUDE_CONFIG_DIR`, with thinking blocks left
  out, in the format of earlier records. The run directory's path is written
  `<run>`. No home-directory path, real name, account, or token appeared in
  them or in the raw results.
- Compared with the [2026-11-26 record](../2026-11-26-promptfoo/README.md),
  this run covers the newer skill revision and adds `wind-down-item`. Every
  label that both records share is unchanged.
