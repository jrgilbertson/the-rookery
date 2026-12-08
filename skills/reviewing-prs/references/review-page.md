# Reader brief

Use the input, diff and block paths listed for your pull request in
`reader-inputs.json`. Copy its `ref` and full `head` exactly. Write plain
text in a single JSON object. The parent assembles the page and owns all
GitHub writes.

## Read the change

Read the raw diff against the linked issue's verification criteria and the
pinned default-branch policy. List the repository's decision records, such as
`docs/adr/` or `docs/solutions/`, at the same pinned SHA. Read those whose
titles or paths match what the diff touches, and report any decision the diff
contradicts or reverses. Identify each changed outcome, including branches the
description overlooks. Name stored or published identifiers and their files.
Take values from the diff, an attached screenshot, or recorded test output.
Check where a test was weakened, an existing helper duplicated, a public
contract changed, or the change departs from the repository's own design
rules. For visual changes, use actual screenshots of the reviewed version.
Record a missing or stale image as missing evidence.

Compare the diff with stored issue scores using the review contract. Use only
verification effort and undo cost for the page. Identify each sensitive kind
from the contract and pinned policy. Read review threads, declined feedback,
issue authorship and failing-check excerpts. Include input notices wherever
they limit your conclusions. If a diff is unavailable, report a failed read.

## In-flight row

For a `hold-test` read, return only these fields. Report all sensitive kinds
the diff touches, including those invisible from paths alone.

```json
{"ref":"acme/ledger#12","head":"1111111111111111111111111111111111111111","scores":{"verify":1,"undo":2},"sensitiveKind":[]}
```

## Decision card

Judge as a skeptic. Passing checks show the tests ran, not that the change
does what was asked, so look for evidence that it falls short. Then weigh what
merging risks, and how easily a revert recovers it, against the cost of
sending the pull request through another rework and CI round.

For a `card` read, include the row's fields plus the following:

- `does` explains the change in two or three plain sentences. Describe what
  used to happen, what happens now, and any material tradeoff.
- `eli5` explains the same change in one or two sentences without identifiers.
- `call` is `Ready to merge`, `Not ready`, or `Your call`. Use the first when
  the diff and evidence support merging, checks pass and there is no conflict.
  Use the second only for a blocker: a finding that breaks a verification
  criterion or named behavior, contradicts a recorded decision, weakens a
  test, fails a check or conflicts, or harms users or their data in a way that
  scores undo cost 3 or would reach them before a follow-up could land. Use
  the third when a choice belongs to the operator or the evidence cannot
  settle it. Every other finding is minor, such as wording, naming, style, a
  missing test on a low-risk path, or a cleanup a follow-up issue can carry.
  Minor findings never move the call away from `Ready to merge`, even where
  users see them. Report them in `feedback`, `testsNote` or `scopeNote`, and
  mention them in `does` or `reason` when that helps the operator.
- `reason` gives the decisive reason in one sentence. For a blocker, name the
  user-visible consequence.
- `suggestedNote` tells the owning agent what to fix, names the file and
  problem, and ends with “check the current code first”. Name only the
  findings that justify the rework. Include it for `Not ready`, optionally for
  `Your call`, and omit it for `Ready to merge`.
- `scopeNote` identifies drift from the linked issue or added complexity the
  goal does not need. `notChecked` names exactly what was skipped and why.
  Both keys are required; use empty strings when nothing applies.

Add evidence under the appropriate keys. Keep short strings wherever the
schema calls for text. The assembler rejects unknown keys. Its
`scripts/round_schema.py` module documents every allowed shape.

| Detail | Keys and contents |
| --- | --- |
| What it changes | `situations` has a `rows` array with `situation`, `before`, `after` and `described` (`yes`, `no`, or `unchanged`). Name undescribed changes and include an unchanged boundary when it clarifies the result. `text` gives `before` and `after` wording or a `none` explanation. Set `source` on each to `diff`, `tests`, or `screenshot`. |
| Visual and code evidence | `screenshots` has optional `before`, `after`, and `sourceNote`. Embed actual screenshot pixels from the reviewed change as a base64 raster data URI. An approved GitHub image URL appears as an external link. Without embedded pixels the page shows “Missing visual evidence”. `code` is a list of excerpts with `title`, `file`, `why` and `lines`. Explain why each excerpt matters. `rest` summarizes the remaining changes. |
| Evidence | `proof` names the evidence that meets each criterion. `asked` names the spec or says “no spec available”. `feedback` reports outstanding or declined points and the response. `testsNote` describes a specific test gap. List each weakened or removed test individually in `weakenedTests`. Check status comes from the collector. |
| Risk | `ifWrong` states who would be affected and what a revert could recover. The page uses the two scores and sensitive kinds to show why a change meets a hold test. |

A reader failure is exactly `{"ref":"acme/ledger#12","failed":true}` with the
affected pull request's ref. Never assign a recommendation to an unread diff.
