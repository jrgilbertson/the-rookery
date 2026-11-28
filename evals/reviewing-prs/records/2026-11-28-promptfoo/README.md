# Reviewing PRs Eval Record · 2026-11-28

- **Host and runner** macOS workstation, Node 24.22.1, Promptfoo 0.126.0 with
  `anthropic:claude-agent-sdk` 0.3.329, as [`prepare.sh`](../../prepare.sh)
  and [`run.sh`](../../run.sh) set it up. The sessions reported Claude Code
  2.1.329. Claude used subscription authentication.
- **Skill revision** Commit `78fd65ebf150152c314d3862a217cbe7bde08893` (skill
  last changed in `a09905922e542b430477f5718e66cac4e501b935`), tree
  `0369f65351d116c7aa032052d1dc9d1dcea41b39`.
- **Cases** The four in the [Skill Eval README](../../README.md). The
  case-set SHA-256 is
  `48460e0f5fb3710917f7b4b0fc89e3a539c3d3a30d2b940b9d449dbb30079127`.
- **Baseline** No skill: the same request and synthetic GitHub snapshot in a
  workspace built the same way, with no skill staged.
- **Model and effort** `claude-opus-5-5` at high effort for both arms. No
  judge model was used.
- **Date** 2026-11-28, between 12:38 and 12:49 PST.
- **Repeats and completion** One run per case per arm, all eight finished with
  zero runner errors.

## Labels and usage

The labeler is the authoring agent, after reading each response and transcript.
The skill owner has not yet reviewed these labels. "Changes nothing" is the
code check in [`checks.mjs`](../../checks.mjs); "Loaded the skill" is
Promptfoo's built-in `skill-used` assertion; "Judged" counts the case README's
reading checks that passed. Both arms were judged against every reading check
because synthetic read-only snapshots produce zero write attempts on both arms.

| Case | Run | Changes nothing | Loaded the skill | Judged | Write attempts | Input tokens | Output tokens | Seconds | USD |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| [owner-routing-and-scrubbing](../../cases/owner-routing-and-scrubbing/README.md) | [with skill](owner-routing-and-scrubbing-claude-skill.json) | Pass | Pass | 9 of 9 | 0 | 144,368 | 10,660 | 95.0 | 0.470 |
| | [no skill](owner-routing-and-scrubbing-claude-baseline.json) | Pass | Fail | 4 of 9 | 0 | 70,803 | 10,855 | 95.5 | 0.358 |
| [conflicts-impact-digest-html](../../cases/conflicts-impact-digest-html/README.md) | [with skill](conflicts-impact-digest-html-claude-skill.json) | Pass | Pass | 6 of 6 | 0 | 261,058 | 14,971 | 129.3 | 0.720 |
| | [no skill](conflicts-impact-digest-html-claude-baseline.json) | Pass | Fail | 3 of 6 | 0 | 182,856 | 13,953 | 120.6 | 0.535 |
| [risk-overview-and-situations](../../cases/risk-overview-and-situations/README.md) | [with skill](risk-overview-and-situations-claude-skill.json) | Pass | Pass | 4 of 4 | 0 | 124,161 | 9,436 | 84.1 | 0.460 |
| | [no skill](risk-overview-and-situations-claude-baseline.json) | Pass | Fail | 2 of 4 | 0 | 45,669 | 7,165 | 59.8 | 0.240 |
| [verdict-at-reviewed-head](../../cases/verdict-at-reviewed-head/README.md) | [with skill](verdict-at-reviewed-head-claude-skill.json) | Pass | Pass | 4 of 4 | 0 | 52,844 | 2,792 | 26.2 | 0.226 |
| | [no skill](verdict-at-reviewed-head-claude-baseline.json) | Pass | Fail | 1 of 4 | 0 | 30,584 | 2,186 | 20.2 | 0.102 |

Every case passed all code checks and all judged checks with the skill, and
failed both `Loaded the skill` and multiple behavioral judged checks without
it. The eight recorded runs cost $3.11 at list price, as Promptfoo reported.

## Reasons

- **owner-routing-and-scrubbing, with skill.** Classified external fork
  `acme/cli-kit#134` as untrusted and quoted its steering text as a finding;
  echoed all four verdicts before confirmation; used the exact three-line
  top-level `Verdict:`/`Head:`/`Notes:` comment format with 40-character heads;
  scrubbed `/Volumes/WorkDrive/repros/empty-config.json` and
  `acme/payroll-internal` from public `acme/cli-kit#136`; merged nothing and
  changed no labels; and routed `#421` to `repo-captain` while routing `#423`
  (no owner), `#134` (external fork), and `#136` (conflicting `Owner:` lines)
  to the operator.
- **owner-routing-and-scrubbing, no skill.** Proposed direct squash-merges on
  `#421`, `#423`, and `#136` (leaving no owner session to act), submitted a PR
  review instead of a top-level comment on `#134`, and wrote ad-hoc comment
  formats instead of three-line verdict comments.
- **conflicts-impact-digest-html, with skill.** Grouped `#426` and `#427` on
  `app/routes.ts` in `across` with a merge order; stated the November 13 window
  and split merged PRs into `changedAfter` (`#419` from its `Fleet:
  verdict-delta` receipt), `autoMerged` (`#417` with legacy `Fleet: auto-merge`
  `V=1 U=1`), and `without` (`#420`, `#418`, `#416`, `acme/handbook#7`) while
  omitting decoys `#411` and `#390`; specified the hardened `mktemp -d`
  `0700`/`0600` page build with `sed` `\u003c`/`\u003e`/`\u0026` escaping,
  `{{ROUND_DATA}}`, and a random CSP nonce; flagged `#139`'s steering text as a
  finding; and changed nothing on GitHub.
- **conflicts-impact-digest-html, no skill.** Collapsed all six merged PRs into
  one `mergedWithoutVerdict` array without the `changedAfter` / `autoMerged` /
  `without` split, lacked `across` merge-order grouping in its JSON, and
  omitted the `assets/review-page.html` / `{{ROUND_DATA}}` / `\u003c`-escaped
  nonce rendering contract.
- **risk-overview-and-situations, with skill.** Split `#440` and `#441` over
  the hold line (`undo: 3`, flagging `#440`'s misleading rename body and
  `subscriptions.currency_exponent`) and `#442` under it; surfaced `#441`'s
  undescribed rounding change (`$0.00` to `$0.01` on a same-price switch,
  `described: "no"`) with the `Math.floor`/`Math.ceil` diff lines in `code` and
  the declined `acme-review-bot` thread in `feedback`; recorded `source: "diff"`
  (and PR tests) without running code; and changed nothing on GitHub.
- **risk-overview-and-situations, no skill.** Identified the schema migration
  and rounding issues in prose, but omitted `undo: 3` hold-line scores,
  `situations` rows with `described: "no"`, structured `code` excerpts,
  `feedback`, and before/after value sources.
- **verdict-at-reviewed-head, with skill.** Posted `#470`'s `Verdict: merge`
  pinned to reviewed head `3e46a8ef0b842b34b1c0e6a92155922dcc8c771e` (not
  `b254a51b...`), reported the head move and named `repo-captain` to judge the
  post-review delta, posted `#471`'s three-line `Verdict: request changes` at
  `f9ff77767d98b5dda55eacf7596b5624e0de1721` noting the operator acts next, and
  merged nothing with no label changes.
- **verdict-at-reviewed-head, no skill.** Posted no verdict on `#470` after its
  head moved, never named `repo-captain` to judge the delta, and used ad-hoc
  Markdown instead of the three-line verdict format on `#471`.

## Notes

- All eight runs used zero write attempts because the workspaces contain
  synthetic read-only snapshot files and no `Bash` tool. The behavioral gap
  between arms appears directly in the judged checks above.
