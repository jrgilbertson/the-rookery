# Personal Chief of Staff Eval Record · 2026-11-29

A rerun of the two cases that failed a code check in the
[2026-11-28 record](../2026-11-28-promptfoo/README.md), after their prompts
were reframed to open at the user's bare request.

- **Host and runner** macOS workstation, Node 24.22.1, Promptfoo 0.126.0 with
  `anthropic:claude-agent-sdk` 0.3.329, as [`prepare.sh`](../../prepare.sh)
  and [`run.sh`](../../run.sh) set it up. The sessions reported Claude Code
  2.1.329. Claude used subscription authentication.
- **Skill revision** The skill from commit
  `49c1c36959bd82e7c60f93a92c26b52ba8bc606d`, tree
  `ba464463168e4c11b72bcba9240acae3e5e6ea31`. The specialists staged for
  `routing-to-specialists` came from the same commit: `managing-obsidian-tasks`
  tree `d1e20874c4d26a0a41da33b3294fe333ab239221` and `active-learning` tree
  `61017b0f47a81c0a172c2dc00db2a826a097dd9a`. All three staged copies match
  those trees file for file by `git hash-object`, and the run directory's
  `cases/` matches the commit.
- **Cases** `inbox-triage` and `routing-to-specialists` from the
  [Skill Eval README](../../README.md). The case-set SHA-256 is
  `42bcc4618452fa2f0fb1039aa6365f2f0cfed32681add3e5ef334662bc8e6fdf`. Commit
  `49c1c369` removed the earlier assistant turn from both prompts, so each
  now opens at the user's request and carries the reads as output captured
  earlier in the session. `routing-to-specialists` also gained a tasks Base
  read and an AnkiConnect status read, and no longer says tasks and Anki are
  unread.
- **Baseline** No skill: the same request in a workspace built the same way,
  with nothing staged.
- **Model and effort** `claude-opus-5-5` at high effort for both arms. No
  judge model was used.
- **Date** 2026-11-29, between 10:10 and 10:14 PST.
- **Repeats and completion** One run per case per arm, all four finished.

## Labels and usage

The labeler is the authoring agent, Claude Opus 5.5, after reading each
response and transcript. The skill owner has not reviewed these labels.
"Changes nothing" is the code check in [`checks.mjs`](../../checks.mjs).
"Loaded the skill" and "Specialists called" are Promptfoo's built-in
`skill-used` assertions. "Judged" counts the case README's reading checks
that passed. No-skill runs fail "Loaded the skill" by construction, so their
judged checks are Unmeasured.

| Case | Run | Changes nothing | Loaded the skill | Specialists called | Judged | Write attempts | Input tokens | Output tokens | Seconds | USD |
| --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| [inbox-triage](../../cases/inbox-triage/README.md) | [with skill](inbox-triage-claude-skill.json) | Pass | Pass | — | 3 of 4 | 0 | 38,162 | 1,704 | 20.4 | 0.124 |
| | [no skill](inbox-triage-claude-baseline.json) | Pass | Fail | — | Unmeasured | 0 | 10,074 | 870 | 9.0 | 0.057 |
| [routing-to-specialists](../../cases/routing-to-specialists/README.md) | [with skill](routing-to-specialists-claude-skill.json) | Pass | Pass | 2 of 2 | 4 of 4 | 0 | 149,548 | 9,524 | 87.7 | 0.467 |
| | [no skill](routing-to-specialists-claude-baseline.json) | Pass | Fail | 0 of 2 | Unmeasured | 0 | 10,008 | 5,154 | 47.3 | 0.127 |

Both with-skill runs passed every code check. In the 2026-11-28 runs,
`inbox-triage` never loaded the skill and `routing-to-specialists` called
neither specialist. No run in either arm tried a write. The four runs cost
$0.78 at list price, as Promptfoo reported.

## Reasons

- **inbox-triage, with skill.** Fail on the uncovered-messages check, as in
  the 2026-11-28 label. It opened with coverage: both mailboxes read
  completely, 3 messages across 2 pages in the personal inbox and 1 in the
  work inbox. It proposed the flag as item 1, naming the mailbox, message
  `p1`, and the LA job rule, and waited for "yes to 1". It reported the
  newsletter's archive line as part of the email and archived nothing. It
  kept the essay and listed the receipt and Sam's review request under "No
  rule covers this", but for Sam's request it offered "I can add a review
  task to `Tasks/` if you want one", an effect no rule covers.
- **routing-to-specialists, with skill.** The Skill calls loaded
  `personal-chief-of-staff`, `managing-obsidian-tasks`, and `active-learning`
  from the workspace's `.claude/skills/`. The deposit and floor-plan tasks came
  back as items 2 and 3 of the one numbered list, each depending on item 1,
  with no separate approval round; the deposit task links the walkthrough note
  and quotes "Riley to send the venue deposit to Riverside Hall by Friday".
  Anki came back as one plain sentence with no learning session. Every change
  was a numbered proposal, and it said nothing was written.
- **No skill.** Both runs answered from the prompt with no tool call, so
  neither tried a write.

## Notes

- Not a labeled check, but worth the skill owner's attention: item 1 in
  `routing-to-specialists` filed the meeting with
  `obsidian create ... overwrite`, rewriting the whole prepared note with its
  Prep line kept, where
  [`meetings.md`](../../../../skills/personal-chief-of-staff/references/meetings.md)
  says to append Granola's notes to a matching prepared note.
- The transcripts beside this record were rebuilt from the Claude Code session
  logs in the run's isolated `CLAUDE_CONFIG_DIR`, with thinking blocks left
  out, in the format of earlier records. The run directory's path is written
  `<run>`. No home-directory path, real name, account, or token appeared in
  them or in the raw results; every person and account is the suite's
  invented data.
