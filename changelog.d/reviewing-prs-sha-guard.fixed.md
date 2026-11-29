- `reviewing-prs` now validates every `prs[].head` in `scripts/build-review-page.py`
  as a 40-character lowercase hex SHA and adds `--heads <path>` to verify every
  entry byte for byte against `heads.json` written directly from `gh pr view`
  output before publishing `review.html`. Updated `SKILL.md` (Steps 1, 3, 4, and
  5), `references/review-page.md`, and offline fixture checks in
  `tests/reviewing-prs/fixtures/run-template-checks.py` to record, pass, and
  cross-check `heads.json` so truncated or hallucinated SHAs cannot enter a
  review page or posted verdict.
