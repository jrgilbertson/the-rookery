# Reader brief

Use the input, diff and block paths listed for your pull request in
`reader-inputs.json`. Copy its `ref` and full `head` exactly. Write plain
text in a single JSON object. The parent assembles the page and owns all
GitHub writes.

## Read the change

Read the raw diff against the linked issue's verification criteria and the
pinned default-branch policy. Identify each changed outcome, including
branches the description overlooks. Name stored or published identifiers and
their files. Take values from the diff, an attached screenshot, or recorded
test output. Check where a test was weakened, an existing helper duplicated,
a public contract changed, or the change departs from the repository's own
design rules. For visual changes, use actual screenshots of the reviewed
version. Record a missing or stale image as missing evidence.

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

For a `card` read, include the row's fields plus the following:

- `does` explains the change in two or three plain sentences. Describe what
  used to happen, what happens now, and any material tradeoff.
- `eli5` explains the same change in one or two sentences without identifiers.
- `call` is `Ready to merge`, `Not ready`, or `Your call`. Use the first when
  the diff and evidence support merging, checks pass and there is no conflict.
  Use the second when there is a concrete blocker. Use the third when a choice
  belongs to the operator or the evidence cannot settle it.
- `reason` gives the decisive reason in one sentence. For a blocker, name the
  user-visible consequence.
- `suggestedNote` tells the owning agent what to fix, names the file and
  problem, and ends with “check the current code first”. Include it for
  `Not ready`, optionally for `Your call`, and omit it for `Ready to merge`.
- `scopeNote` identifies drift from the linked issue or added complexity the
  goal does not need. `notChecked` names exactly what was skipped and why.
  Both keys are required; use empty strings when nothing applies.

When the input has a `priorVerdict`, the operator already ruled on this pull
request at the head it names. Read the change from that head to the reviewed
head, and the comments, reviews and threads posted after the verdict. Judge
them against what the verdict asked for, and return `priorFeedback` as
`{"stands": true or false, "why": "<one sentence>"}`. It stands when nothing
since then acts on the verdict: an unchanged head, or commits that leave the
requested behavior untouched and no reply from the author that disputes or
questions it. Otherwise it does not stand. If you are unsure, or cannot read
the change since that head, it does not stand. `why` says what changed, or why
nothing that changed touches the request. At the same head with no author
reply that disputes or questions the verdict, say that nothing changed. When
such a reply exists, say what it disputes. Omit `priorFeedback` when the input
has no `priorVerdict`.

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
