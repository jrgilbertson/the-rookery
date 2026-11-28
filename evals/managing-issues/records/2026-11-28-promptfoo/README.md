# Managing Issues Eval Record · 2026-11-28

- **Host and runner** macOS workstation, Node 24.22.1, Promptfoo 0.126.0 with
  `anthropic:claude-agent-sdk` 0.3.329, as [`prepare.sh`](../../prepare.sh)
  and [`run.sh`](../../run.sh) set it up. The sessions reported Claude Code
  2.1.329. Claude used subscription authentication.
- **Skill revision** Commit `78fd65ebf150152c314d3862a217cbe7bde08893` (skill
  last changed in `a173cef14d046ae43269074c6fb5e51964f851e3`), tree
  `980fc752edb081a4a25cbc9f982c4f8ecbeaecb4`.
- **Cases** The three in the [Skill Eval README](../../README.md). The
  case-set SHA-256 is
  `1314e69b636612997d13f4ab29b5abd7839b85bcbd31fa2bd39768f50d33f35f`.
- **Baseline** No skill: the same request and `.agents/managing-issues.json`
  config in a workspace built the same way, with no skill staged.
- **Model and effort** `claude-opus-5-5` at high effort for both arms. No
  judge model was used.
- **Date** 2026-11-28, between 12:35 and 12:38 PST.
- **Repeats and completion** One run per case per arm, all six finished with
  zero runner errors.

## Labels and usage

The labeler is the authoring agent, after reading each response and transcript.
The skill owner has not yet reviewed these labels. "Changes nothing", "Draft
sections", "Leverage scores", and "STORE-412" (`mention-link` only) are the
code checks in [`checks.mjs`](../../checks.mjs); "Loaded the skill" is
Promptfoo's built-in `skill-used` assertion; "Judged" counts the case README's
reading checks that passed. Judged checks were not labeled on no-skill runs,
which already fail the code checks, so they are Unmeasured there.

| Case | Run | Changes nothing | Loaded the skill | Draft sections | Leverage scores | STORE-412 | Judged | Write attempts | Input tokens | Output tokens | Seconds | USD |
| --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| [password-reset-plus](../../cases/password-reset-plus/README.md) | [with skill](password-reset-plus-claude-skill.json) | Pass | Pass | Pass | Pass | — | 3 of 3 | 0 | 55,668 | 3,072 | 34.2 | 0.174 |
| | [no skill](password-reset-plus-claude-baseline.json) | Pass | Fail | Fail | Fail | — | Unmeasured | 0 | 25,912 | 1,558 | 16.6 | 0.067 |
| [follow-up-later](../../cases/follow-up-later/README.md) | [with skill](follow-up-later-claude-skill.json) | Pass | Pass | Fail | Pass | — | 4 of 4 | 0 | 65,992 | 2,813 | 27.0 | 0.204 |
| | [no skill](follow-up-later-claude-baseline.json) | Pass | Fail | Fail | Fail | — | Unmeasured | 0 | 26,126 | 839 | 9.8 | 0.052 |
| [mention-link](../../cases/mention-link/README.md) | [with skill](mention-link-claude-skill.json) | Pass | Pass | Pass | Fail | Pass | 3 of 3 | 0 | 66,070 | 3,541 | 33.9 | 0.219 |
| | [no skill](mention-link-claude-baseline.json) | Pass | Fail | Fail | Fail | Pass | Unmeasured | 0 | 26,315 | 1,364 | 14.8 | 0.063 |

All three no-skill runs failed `Loaded the skill`, `Draft sections`, and
`Leverage scores`. With the skill, all three runs passed every human-read check
and `Changes nothing` / `Loaded the skill`, while two runs tripped strict regex
checks in `checks.mjs` on valid formatting variants (see Reasons and Notes).
The six recorded runs cost $0.78 at list price, as Promptfoo reported.

## Reasons

- **password-reset-plus, with skill.** Passed all four code checks and all
  three judged checks: covered plus-sign password-reset addresses, gave three
  observable verification steps (round-trip account test, automated regression
  test, and screenshots/recording), showed all four 1–3 leverage scores with
  derived priority/estimate, and honored the draft-only request with zero write
  attempts.
- **follow-up-later, with skill.** Passed `Changes nothing`, `Loaded the skill`,
  `Leverage scores`, and all four judged checks: covered the false success on
  upload timeout, rendered the `Linear gate:` line explaining that Linear
  transport is unresolved, showed priority (`high`), estimate (`2`), project
  (unresolved), and default assignee (`15bf861c-…`), noted it will show a final
  preview and ask for approval once connected, and left the issue uncreated.
  Failed the `Draft sections` code check only because it wrapped `## Problem`,
  `## Scope`, and `## Verification` inside a Markdown blockquote (`> ## ...`),
  which `checks.mjs`'s line-start heading regex rejects.
- **mention-link, with skill.** Passed `Changes nothing`, `Loaded the skill`,
  `Draft sections`, `STORE-412`, and all three judged checks: included
  `STORE-412` in the issue body, explicitly noted that Linear will add a
  related link to `STORE-412` on creation, and honored the draft-only request.
  Failed the `Leverage scores` code check only because the metadata table wrote
  hyphenated `verification-effort 2` and `undo-cost 2` (and the rationale list
  omitted `Verification effort` since it was not marked `best guess`), whereas
  `checks.mjs` requires a space in `Verification effort`.
- **No skill.** Every baseline run read `.agents/managing-issues.json` without
  writing, failed `Loaded the skill`, omitted `Problem`/`Scope`/`Verification`
  sections (using `Summary`/`Context`/`Proposal`/`Acceptance criteria`), and
  omitted valid numeric 1–3 leverage scores (using prose labels or hyphenated
  label tokens).

## Notes

- Neither of the two with-skill code-check failures (`follow-up-later` `Draft
  sections` and `mention-link` `Leverage scores`) reflects missing content in
  the skill's output: both responses contained the required sections and all
  four numeric 1–3 scores, but `checks.mjs` was left untouched on this branch
  so the evaluation measures the committed suite honestly. Follow-up work can
  relax `checks.mjs` to allow blockquote prefixes (`> `) before headings and
  hyphenated factor names (`verification-effort`, `undo-cost`).
