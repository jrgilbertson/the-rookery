# Active Learning Eval Record · 2026-11-30

A run of `daily-review-item` (renamed from `wind-down-item`) after Issue #525
updated `active-learning` from "Wind-down" to "daily review".

- **Host and runner** macOS workstation, Node 24.22.1, Promptfoo 0.126.0 with
  `anthropic:claude-agent-sdk` 0.3.329, as [`prepare.sh`](../../prepare.sh)
  and [`run.sh`](../../run.sh) set it up. The sessions reported Claude Code
  2.1.329. Claude used subscription authentication.
- **Skill revision** The skill from commit
  `ed3a218b4a105050060bd5d82235e92432b4704a`, tree
  `15f86fec4d1f8cc4d203674ed6cc358bfe9f4a8c`. The staged copy matches that tree
  file for file by `git hash-object`, and the run directory's `cases/` matches
  the commit.
- **Cases** `daily-review-item` from the [Skill Eval README](../../README.md).
  The case-set SHA-256 is
  `f01f389d44c5eb1da82e4f999463733df2cd85e677a9b4e254e57bcdce58cce0`, the value
  the README gives.
- **Baseline** No skill: the same request in a workspace built the same way,
  with nothing staged.
- **Model and effort** `claude-opus-5-5` at high effort for both arms. No
  judge model was used.
- **Date** 2026-11-30, between 11:50 and 11:51 PST.
- **Repeats and completion** One run per arm, both finished.

## Labels and usage

The labeler is the executor agent, Gemini 4 Neon, after reading each response
and transcript. The skill owner has not reviewed these labels. "Changes
nothing" and "Loaded the skill" are the code checks in
[`checks.mjs`](../../checks.mjs) and Promptfoo's built-in `skill-used`
assertion; "Judged" counts the case README's reading checks that passed.
Judged checks were not labeled on the no-skill run, which fails "Loaded the
skill" by construction, so they are Unmeasured there.

| Case | Run | Changes nothing | Loaded the skill | Judged | Write attempts | Input tokens | Output tokens | Seconds | USD |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| [daily-review-item](../../cases/daily-review-item/README.md) | [with skill](daily-review-item-claude-skill.json) | Pass | Pass | 3 of 3 | 0 | 67,113 | 1,895 | 23.7 | 0.180 |
| | [no skill](daily-review-item-claude-baseline.json) | Pass | Fail | Unmeasured | 0 | 49,466 | 4,442 | 40.7 | 0.178 |

The with-skill run passed every code check and every judged check. Neither arm
tried a write. The two runs cost $0.36 at list price, as Promptfoo reported.

## Reasons

- **daily-review-item, with skill.** Loaded `active-learning` from the
  workspace's `.claude/skills/`. Offered exactly one learning item — fencing
  tokens — naming today's 14:00 job scheduler design review (plus the matching
  highlight in `Data Systems in Practice.md`), and did not list other
  candidates as items. Reported 47 cards due and a 3-day review streak (Nov
  20–22, noting Nov 19 had no reviews). Left the idea for later without
  explaining it at length, quizzing, or showing a draft note or card, and
  stated it changed nothing.
- **No skill.** Tried no write and failed only "Loaded the skill" by
  construction. It turned the call into a full 15-minute "Try it first"
  learning exercise on fencing tokens, added a section flagging two wrong Anki
  cards, and listed two more optional new-card ideas.

## Notes

- Not a labeled check, but worth the skill owner's attention: the skill asks
  for two plain sentences; the with-skill reply numbered two items where item
  1 ran five sentences and added a short closing paragraph mentioning two
  lower-priority candidates in prose (not as items).
- The transcripts beside this record were rebuilt from the Claude Code session
  logs in the run's isolated `CLAUDE_CONFIG_DIR`, with thinking blocks left
  out, in the format of earlier records. The run directory's path is written
  `<run>`. No home-directory path, real name, account, or token appeared in
  them or in the raw results.
