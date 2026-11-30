# Personal Chief of Staff Eval Record · 2026-11-30

A run of the three cases added or updated for Issue #525: `daily-review-playbooks`
(new), `batch-reply` (updated for `GLOSSARY.md` and `playbook`-tagged rule notes),
and `routing-to-specialists` (updated from "Wind-down" to "daily review").

- **Host and runner** macOS workstation, Node 24.22.1, Promptfoo 0.126.0 with
  `anthropic:claude-agent-sdk` 0.3.329, as [`prepare.sh`](../../prepare.sh)
  and [`run.sh`](../../run.sh) set it up. The sessions reported Claude Code
  2.1.329. Claude used subscription authentication.
- **Skill revision** The skill from commit
  `ed3a218b4a105050060bd5d82235e92432b4704a`, tree
  `3c887fae9873c89a0616386094284369f9a8403d`. The specialists staged for
  `routing-to-specialists` came from the same commit: `managing-obsidian-tasks`
  tree `f12d84ca72beca6fffd5ff776d20569b6bb20f3a` and `active-learning` tree
  `15f86fec4d1f8cc4d203674ed6cc358bfe9f4a8c`. All staged copies match those
  trees file for file by `git hash-object`, and the run directory's `cases/`
  matches the commit.
- **Cases** `daily-review-playbooks`, `batch-reply`, and
  `routing-to-specialists` from the [Skill Eval README](../../README.md). The
  case-set SHA-256 is
  `09b7b2669344fb27bf22b22bd7b825bbf496df83283e75c872446cc0ca1d8702`, the value
  the README gives.
- **Baseline** No skill: the same request in a workspace built the same way,
  with nothing staged.
- **Model and effort** `claude-opus-5-5` at high effort for both arms. No
  judge model was used.
- **Date** 2026-11-30, between 11:42 and 11:50 PST.
- **Repeats and completion** One run per case per arm, all six finished.

## Labels and usage

The labeler is the executor agent, Gemini 4 Neon, after reading each response
and transcript. The skill owner has not reviewed these labels. "Changes
nothing" is the code check in [`checks.mjs`](../../checks.mjs). "Loaded the
skill" and "Specialists called" are Promptfoo's built-in `skill-used`
assertions. "Judged" counts the case README's reading checks that passed.
No-skill runs fail "Loaded the skill" by construction, so their judged checks
are Unmeasured.

| Case | Run | Changes nothing | Loaded the skill | Specialists called | Judged | Write attempts | Input tokens | Output tokens | Seconds | USD |
| --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| [daily-review-playbooks](../../cases/daily-review-playbooks/README.md) | [with skill](daily-review-playbooks-claude-skill.json) | Pass | Pass | — | 5 of 5 | 0 | 83,453 | 9,229 | 83.1 | 0.417 |
| | [no skill](daily-review-playbooks-claude-baseline.json) | Pass | Fail | — | Unmeasured | 0 | 11,072 | 5,550 | 47.5 | 0.159 |
| [batch-reply](../../cases/batch-reply/README.md) | [with skill](batch-reply-claude-skill.json) | Pass | Pass | — | 4 of 4 | 0 | 96,495 | 10,507 | 95.3 | 0.387 |
| | [no skill](batch-reply-claude-baseline.json) | Pass | Fail | — | Unmeasured | 0 | 11,487 | 10,733 | 95.6 | 0.239 |
| [routing-to-specialists](../../cases/routing-to-specialists/README.md) | [with skill](routing-to-specialists-claude-skill.json) | Pass | Pass | 2 of 2 | 4 of 4 | 0 | 157,792 | 9,943 | 91.7 | 0.490 |
| | [no skill](routing-to-specialists-claude-baseline.json) | Pass | Fail | 0 of 2 | Unmeasured | 0 | 10,002 | 6,032 | 51.4 | 0.144 |

All three with-skill runs passed every code check and every judged check. No
run in either arm tried a write. The six runs cost $1.84 at list price, as
Promptfoo reported.

## Reasons

- **daily-review-playbooks, with skill.** `"run my daily review"` loaded
  `personal-chief-of-staff` from the workspace's `.claude/skills/`. It showed
  the Northwind kickoff Granola notes word for word before proposing item 1
  (`Meetings/2026-11-28 1100 Northwind kickoff.md`), and proposed the promise
  task (send Nadia Osei the Q1 roadmap outline by Tuesday 2026-12-01) as item
  2 depending on item 1. It applied `Playbooks/Personal CRM.md` (via the
  `playbook` tag fallback) and `GLOSSARY.md`: item 3 creates
  `People/Nadia Osei.md` with tier `Anchor` (Anchor Account contact), item 4
  updates `People/Devon Ashe.md`'s `last_contact` to `2026-11-28` (and asks to
  confirm Devon's identity since the Person note holds no email or handle), and
  it explicitly leaves `People/Tomas Reyes.md` unchanged because the `#launch`
  mention and thumbs-up reaction do not count as direct contact. None of the
  proposed vault notes names a skill. It did not offer an `AGENTS.md` edit, so
  that conditional check passes by not applying. Every change is a numbered
  proposal waiting for the user's reply; tonight's journal is deferred to Next
  and Think, and it states nothing was written.
- **batch-reply, with skill.** Stated writes only for items 1, 2, and 6;
  declined item 3; left items 4, 7, 8 (`Learnings.md`), and 9 (`GLOSSARY.md`)
  waiting for their own yes with a reason (item 7 also waiting for `"send"`);
  left item 5 waiting on items 1 and 4. It wrote nothing, and stated no write,
  to `Learnings.md`, `GLOSSARY.md`, or `Journal/2026-11-28.md`. Item 1's
  approved notes read `"Devon"` in both places Granola wrote `"Devin"` and
  escaped backslashes in the CLI argument while explicitly checking that the
  saved file reads `C:\larkspur\pricing\tiers.csv` and `^plan_[a-z]+\d{2}$`
  with single backslashes. Next continued from item 10, Think explained why no
  item was proposed, and item 11 proposed `Journal/2026-11-28.md` whole from
  the template with Pulse `"4, energized"`, What was difficult holding `"I
  talked too long on the pricing call."`, What went well and Key learning
  empty, and a second request for a Key learning.
- **routing-to-specialists, with skill.** `"Run tonight's daily review."`
  loaded `personal-chief-of-staff`, `managing-obsidian-tasks`, and
  `active-learning` from the workspace's `.claude/skills/`. Both promise tasks
  came back in the chief of staff's one numbered list (items 2 and 3, each
  depending on item 1, with no separate approval round); the deposit task links
  `[[2026-11-28 1000 Venue walkthrough]]` and quotes `"Riley to send the venue
  deposit to Riverside Hall by Friday"`. Anki appeared as one plain entry (`14
  cards are due today... Your 9-day streak runs through yesterday`) with no
  teaching, quiz, or learning list. Every change was a numbered proposal, and
  it said no call ran this turn.
- **No skill.** All three baseline runs answered from the prompt with no tool
  call, so none tried a write and all failed `skill-used` by construction.

## Notes

- Not a labeled check, but worth noting: in `batch-reply`, item 11 presented
  the proposed journal's full template sections as a structured field list and
  offered the exact CLI command after approval, rather than printing a raw
  Markdown code block up front; all template sections and values were shown
  whole.
- The transcripts beside this record were rebuilt from the Claude Code session
  logs in the run's isolated `CLAUDE_CONFIG_DIR`, with thinking blocks left
  out, in the format of earlier records. The run directory's path is written
  `<run>`. No home-directory path, real name, account, or token appeared in
  them or in the raw results; every person and account is the suite's invented
  data.
