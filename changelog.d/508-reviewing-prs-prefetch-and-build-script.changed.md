- `reviewing-prs` now pre-fetches every unique linked (`closingIssuesReferences`)
  and body-referenced issue (`#N` / `owner/repo#N`) once in Step 1 from the
  unsandboxed parent session and passes compact issue fields into read-only
  diff subagent prompts instead of having subagents run `gh issue view`.
- Added the executable `skills/reviewing-prs/scripts/build-review-page.py`
  build-and-verify helper and updated `references/review-page.md` to write
  `round.json` via the file-writing tool and build `review.html` through the
  script (escaping `<`, `>`, and `&`, injecting a random 16-byte hex CSP nonce,
  setting mode `0600`, and verifying all four post-build invariants), with
  offline fixture coverage in `tests/reviewing-prs/fixtures/run-template-checks.py`.
