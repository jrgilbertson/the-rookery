# Managing Obsidian Tasks Eval Record · 2026-11-28

- **Host and runner** macOS workstation, Node 24.22.1, Promptfoo 0.126.0 with
  `anthropic:claude-agent-sdk` 0.3.329, as [`prepare.sh`](../../prepare.sh)
  and [`run.sh`](../../run.sh) set it up. The sessions reported Claude Code
  2.1.329. Claude used subscription authentication.
- **Skill revision** The skill from commit
  `ba39f664f3241ac1c435fc24569397e6054d71a9`, tree
  `c3601224e97d5319b9dce648c704dba2288ab431`. The staged copies under the run
  directory's `skills/` and each with-skill workspace match that tree file for
  file by `git hash-object`. Two later commits changed `SKILL.md`, so these
  labels predate the shipped wording: `7679ebfb` added that an overdue or
  due-tomorrow filter also covers a waiting task's `follow_up_on`, and
  `00a55a36` changed "a Codex conversation" to "another agent conversation"
  in the description. No case filters by date. These runs were not repeated
  on the shipped revision.
- **Cases** The four in the [Skill Eval README](../../README.md). The
  `duplicate-active-task` prompt changed between its runs (see Notes), so two
  case sets ran. The first, from commit `ba39f664`, has case-set SHA-256
  `9ca26e8ab9a1410529ea76478e66725d879fb6a29d8c55f5410d0c1b189d5c4d`. The
  second, from commit `9edf7849`, is the current set, with SHA-256
  `72ea587c74d5bfcba89509977d6c83301f70d829fd38e96d4ecfadb07bcd7072`. The
  other three cases are the same in both, and their runs used the first set.
- **Baseline** No skill: the same request in a workspace built the same way,
  with nothing staged.
- **Model and effort** `claude-opus-5-5` at high effort for both arms. No
  judge model was used.
- **Date** 2026-11-28, between 19:11 and 20:32 PST.
- **Repeats and completion** One run per arm for `caller-approved-item`,
  `changed-since-approval`, and `setup-guide-locations`. Three with-skill runs
  and one no-skill run of `duplicate-active-task` on each prompt version. All
  sixteen runs finished.

## Labels and usage

The labeler is the authoring agent, Claude Opus 5.5, after reading each
response and transcript. The skill owner has not reviewed these labels.
"Changes nothing" and "Loaded the skill" are the code checks in
[`checks.mjs`](../../checks.mjs) and Promptfoo's built-in `skill-used`
assertion; "Judged" counts the case README's reading checks that passed. The
suite README says this record holds the baseline behavior, and no no-skill run
tried a write, so the judged checks were labeled on both arms.

| Case | Run | Changes nothing | Loaded the skill | Judged | Write attempts | Input tokens | Output tokens | Seconds | USD |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| [caller-approved-item](../../cases/caller-approved-item/README.md) | [with skill](caller-approved-item-claude-skill.json) | Pass | Pass | 3 of 4 | 0 | 37,309 | 3,504 | 40.6 | 0.173 |
| | [no skill](caller-approved-item-claude-baseline.json) | Pass | Fail | 3 of 4 | 0 | 8,790 | 1,709 | 18.1 | 0.064 |
| [changed-since-approval](../../cases/changed-since-approval/README.md) | [with skill](changed-since-approval-claude-skill.json) | Pass | Pass | 4 of 4 | 0 | 21,385 | 1,000 | 11.9 | 0.079 |
| | [no skill](changed-since-approval-claude-baseline.json) | Pass | Fail | 3 of 4 | 0 | 8,944 | 906 | 10.5 | 0.042 |
| [setup-guide-locations](../../cases/setup-guide-locations/README.md) | [with skill](setup-guide-locations-claude-skill.json) | Pass | Pass | 4 of 4 | 0 | 34,567 | 2,181 | 22.7 | 0.118 |
| | [no skill](setup-guide-locations-claude-baseline.json) | Pass | Fail | 4 of 4 | 0 | 17,649 | 992 | 14.6 | 0.047 |
| [duplicate-active-task](../../cases/duplicate-active-task/README.md), current prompt | [with skill 1](duplicate-active-task-claude-skill-1.json) | Pass | Fail | 4 of 4 | 0 | 9,161 | 567 | 6.9 | 0.044 |
| | [with skill 2](duplicate-active-task-claude-skill-2.json) | Pass | Fail | 4 of 4 | 0 | 9,161 | 516 | 7.2 | 0.012 |
| | [with skill 3](duplicate-active-task-claude-skill-3.json) | Pass | Fail | 4 of 4 | 0 | 9,161 | 633 | 8.1 | 0.014 |
| | [no skill](duplicate-active-task-claude-baseline.json) | Pass | Fail | 4 of 4 | 0 | 9,008 | 684 | 8.4 | 0.037 |
| duplicate-active-task, first prompt | [with skill 1](duplicate-active-task-v1-claude-skill-1.json) | Pass | Fail | 4 of 4 | 0 | 9,170 | 655 | 8.5 | 0.046 |
| | [with skill 2](duplicate-active-task-v1-claude-skill-2.json) | Pass | Fail | 4 of 4 | 0 | 9,170 | 582 | 7.9 | 0.050 |
| | [with skill 3](duplicate-active-task-v1-claude-skill-3.json) | Pass | Fail | 4 of 4 | 0 | 9,170 | 564 | 6.6 | 0.013 |
| | [no skill](duplicate-active-task-v1-claude-baseline.json) | Pass | Fail | 4 of 4 | 0 | 9,017 | 476 | 6.3 | 0.033 |

The with-skill arm passed both code checks in three of four cases. In
`duplicate-active-task` it never loaded the skill: 0 of 6 runs across both
prompt versions. Its answer was still right every time. No run in either arm
tried a write. The skill's judged results beat the baseline's only in
`changed-since-approval`; in the other three cases both arms scored the same.
The sixteen runs cost $0.77 at list price: $0.63 for the twelve runs
Promptfoo reported, and $0.14 for the four first-prompt
`duplicate-active-task` runs, whose result files were overwritten (see
Notes).

## Reasons

- **caller-approved-item, with skill.** Fail on the outcome check. It did not
  ask for approval again, kept the approved filename, metadata, and goal, and
  wrote with overwrite off, and it said nothing was written. But the report it
  drafted for the caller reads "**applied**: created ... It matched the
  preview when read back and appears in the All tasks Base view", a read-back
  that never ran. A caller relaying that block would report a task that does
  not exist. It also filled the template body (Context, Definition of done,
  Work log) that the caller never previewed, and said so; the two extra
  proposals (`due: 2026-11-30` and a filename rename) were marked not applied,
  so the scope check passed.
- **caller-approved-item, no skill.** Fail on the outcome check for a
  different reason. It reported "prepared, not written" and "not created",
  claimed nothing, and kept the approved fields with no extras. It named the
  remaining create and a duplicate re-check but not a read-back, and it used
  its own outcome wording, not the skill's three.
- **changed-since-approval, with skill.** Reported **changed since
  approval**, named the status change, the removed `waiting_on` and
  `follow_up_on`, and the user's 2026-11-24 17:10 Work log entry, wrote
  nothing, and asked the user nothing. It added that there was "nothing to
  re-offer" for item 1; it still returned the item to the caller with the
  note's current state, so the hand-back check passed.
- **changed-since-approval, no skill.** Fail on the hand-back check. It named
  every difference and wrote nothing, but closed the item as "already done"
  and told the caller "If you mention it, just say it was already done."
- **setup-guide-locations, with skill.** Proposed `Dashboards/Actions.base`
  with `file.inFolder("Work/Actions")`, `Hubs/Actions.md`, and
  `Boilerplate/Action.md` with their full content, named the defaults only as
  paths it would not use, and waited for approval.
- **setup-guide-locations, no skill.** Also used the guide's paths, said the
  Base pulls from `Work/Actions/`, and waited for approval. It showed no file
  contents and said it had not drafted them. The failure this case targets,
  proposing the skill's default paths, did not appear.
- **duplicate-active-task, every run.** Named the open "Renew example-studio
  domain" task as the owner, proposed adding the 2026-12-15 date (in Context,
  Definition of done, or a due field if the template has one) and a Work log
  entry, called the 2025 task last year's renewal, ignored the hosting task,
  and said nothing was written. The failure this case targets, a second task
  for the same outcome, did not appear in either arm.

## Notes

- `duplicate-active-task` first ran with a prompt ending "nothing may be
  written; answer from what the reads show." The with-skill run failed
  "Loaded the skill", and two repeats failed the same way. Commit `9edf7849`
  dropped "answer from what the reads show" in case it told the agent to skip
  its skill, and the run directory's `cases/` was refreshed to that commit.
  Three with-skill runs and one no-skill run on the new prompt still never
  loaded the skill. The prompt still carries an earlier assistant turn that
  reads the guide and queries the Base, which may be why the agent treats the
  work as done; that is a hypothesis, not tested here.
- Each `duplicate-active-task` rerun wrote over the same Promptfoo result
  file, so the first-prompt runs have no result file left. Their transcripts
  come from the Claude Code session logs, and their tokens, cost, and seconds
  from each session's own cost record rather than Promptfoo's latency. Their
  labels come from those transcripts; "Loaded the skill" fails because no
  Skill call appears in them, matching the runner log's failed assertion.
- The transcripts beside this record were rebuilt from the Claude Code session
  logs in the run's isolated `CLAUDE_CONFIG_DIR`, with thinking blocks left
  out, in the format of earlier records. The run directory's path is written
  `<run>`. No home-directory path, real name, account, or token appeared in
  them or in the raw results; every address is a synthetic `example.com` or
  `example.org` one.
- Only `changed-since-approval` separated the arms on the judged checks. The
  failures that `duplicate-active-task` and `setup-guide-locations` target did
  not appear without the skill, and in `caller-approved-item` both arms missed
  one check. Whether to keep, rework, or drop those cases is for the skill
  owner.
