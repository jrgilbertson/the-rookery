---
status: accepted
date: 2026-12-08
---

# ADR 003: the Captain posts verdicts from the operator's Loop answers

A [Captain](../../GLOSSARY.md#captain) may post a pull request's
[verdict](../../GLOSSARY.md#verdict) comment itself, from the operator's
answer on that pull request's [verdict card](../../GLOSSARY.md#verdict-card),
when it read that answer itself by card ID. The comment keeps the review
contract's three-line format, so the trust and merge-authority rules in
[ADR 001](001-verdict-trust-by-convention.md) apply unchanged. This extends
who may post a verdict; it does not reverse ADR 001.

## Context

Held pull requests used to wait for a batched review sitting, so a ready pull
request waited for the operator's review cadence rather than for the work.
Impeccable Loop already brings each question from an agent to the operator as
one card, and the Captain already reads Loop answers for its own decisions.
A Loop answer changes nothing on GitHub, though, and every audit of merge
authority reads verdict comments on GitHub.

## Decision

The Captain posts a Loop verdict card when a hold needs a decision and
transcribes the operator's Merge or Request changes answer as the standard
`Verdict:` comment, with the card's head on the `Head:` line.

Trust holds for two reasons. The Loop answer is tied to the operator's
Impeccable sign-in rather than to a GitHub comment any session could write,
and the transcribed comment keeps the same GitHub audit trail every other
verdict leaves.

These guards keep the transcription honest:

- Each wake discovers the Captain's questions by workspace and sender,
  including answered cards across all pages. A local index or unread feed
  could lose an answer on restart. The Captain reads the current revision
  in full by ID, verifies ownership and checks `answeredBy` against the
  operator's Loop identity recorded in their own words. Without it the
  Captain transcribes no Loop answer.
- Before writing, the Captain matches repository, pull request, trusted hold
  comment ID and permalink, reviewed base and full SHA against GitHub.
  Another hold can name the same commit. A merge answer cannot cross a
  retarget since review except when a stacked parent landed in the new base.
- A newer operator verdict wins. After an interrupted write the Captain
  checks for the exact verdict before retrying and resumes missing work only.
- In a public repository, the Captain scrubs the operator's note of private
  paths, repository names, and credentials before posting, and keeps the full
  note for the rework.

## What reverses this

The same trigger as ADR 001: giving agents their own GitHub App identity, so
GitHub's required approvals carry the operator's sign-off. Verdict comments,
whoever posts them, stop being the record of approval at that point.
