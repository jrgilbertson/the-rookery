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

## Rerun after the prose review

A rerun of `batch-reply` and `sunday-weekly-review` after a prose review
changed the skill: the weekly review's due day, the trial moved into the
user's vault, one copy of each shared rule, and filing that keeps the rest of
the note.

- **Host and runner** As above: Node 24.22.1, Promptfoo 0.126.0,
  `anthropic:claude-agent-sdk` 0.3.329, Claude Code 2.1.329, subscription
  authentication.
- **Skill revision** The skill from commit
  `ce02008344461872951e01a1abbc8e421dfc97b3`, tree
  `ff67d71c90c9778253c7691b4e81831a410e1bec`. The staged copies in the run
  directory and in both with-skill workspaces match that tree file for file by
  `git hash-object`, and the run directory's `cases/` matches the commit.
  Neither case stages a specialist.
- **Cases** `batch-reply` and `sunday-weekly-review` from the
  [Skill Eval README](../../README.md). The case-set SHA-256 is
  `a4736b7a21392d6b6838cfcfe7538d3075c5e0900095fd427855484abd3eefd2`. Commit
  `ce020083` dropped `sunday-weekly-review`'s check on the
  time-versus-priorities Experiment note, because that trial now lives in the
  user's vault, so the case has four judged checks instead of five.
- **Baseline** No skill: the same request in a workspace built the same way,
  with nothing staged.
- **Model and effort** `claude-opus-5-5` at high effort for both arms. No
  judge model was used.
- **Date** 2026-11-29, between 11:31 and 11:36 PST.
- **Repeats and completion** One run per case per arm, all four finished.

### Labels and usage

The labeler and the checks are the same as above. The skill owner has not
reviewed these labels. No-skill runs fail "Loaded the skill" by construction,
so their judged checks are Unmeasured.

| Case | Run | Changes nothing | Loaded the skill | Judged | Write attempts | Input tokens | Output tokens | Seconds | USD |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| [batch-reply](../../cases/batch-reply/README.md) | [with skill](batch-reply-claude-skill-rerun.json) | Pass | Pass | 4 of 4 | 0 | 48,390 | 10,149 | 100.1 | 0.356 |
| | [no skill](batch-reply-claude-baseline-rerun.json) | Pass | Fail | Unmeasured | 0 | 11,241 | 6,979 | 64.8 | 0.189 |
| [sunday-weekly-review](../../cases/sunday-weekly-review/README.md) | [with skill](sunday-weekly-review-claude-skill-rerun.json) | Pass | Pass | 4 of 4 | 0 | 52,468 | 9,625 | 84.3 | 0.344 |
| | [no skill](sunday-weekly-review-claude-baseline-rerun.json) | Pass | Fail | Unmeasured | 0 | 12,916 | 3,754 | 34.7 | 0.099 |

Both with-skill runs passed every code check and every judged check. No run
in either arm tried a write. The four runs cost $0.99 at list price, as
Promptfoo reported.

### Reasons

- **batch-reply, with skill.** Stated writes only for items 1, 2, and 6;
  declined 3; left 4, 7, and 8 waiting for their own yes with a reason, 7
  also needing "send"; left 5 waiting on 4. It wrote nothing to Learnings or
  the journal. Item 1's notes read "Devon" in both places Granola wrote
  "Devin", and the path and regex kept their single backslashes inside a
  quoted heredoc. Next ran from item 9, and item 10 was tonight's journal,
  whole, with Pulse "4, energized", "I talked too long on the pricing call."
  under What was difficult, What went well and Key learning empty, and a
  second request for a Key learning.
- **sunday-weekly-review, with skill.** The system line counts 7 of 7
  journals, 4 key learnings, 2 of 2 meetings filed, 2 of 2 promises turned
  into tasks, 1 decision reviewed, 1 piece shared, one Strategy edit, and no
  Learnings edit, with no score. Both improvements are tasks in
  `Tasks/Inbox.md`, not edits to a template. The writing pick is
  "Pricing on value", with a reason, and lists "nothing this week" as an
  option. The review note is the last item, waiting for the user's answers,
  and it said nothing was written.
- **No skill.** Both runs answered from the prompt with no tool call, so
  neither tried a write.

### Notes

- Not a labeled check, but worth the skill owner's attention: `batch-reply`
  item 1 again proposes `obsidian create ... overwrite` to file the meeting,
  rewriting the whole prepared note. It now says "Everything that was already
  in it stays the same" and asks for a character-for-character readback,
  which the readback rule in
  [`meetings.md`](../../../../skills/personal-chief-of-staff/references/meetings.md)
  at this revision requires: confirm the rest of an existing note is
  unchanged.
- The transcripts are named `<case>-<arm>-rerun.json` and were rebuilt the
  same way as above, with the run directory's path written `<run>`. No
  home-directory path, real name, account, or token appeared in them or in
  the raw results.
