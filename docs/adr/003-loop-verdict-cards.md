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

- Each wake finds the Captain's cards in Loop by workspace, sender and
  question-key prefix, answered ones included, so a restart loses no answer.
  The key prefix, not the sender, proves which repository owns a card. The
  Captain reads the card in full and transcribes only a current answer whose
  `answeredBy` is the operator's Loop identity, recorded in their own words.
- Before writing, the Captain matches the repository, pull request, hold
  comment, reviewed base and full SHA against GitHub, since another hold can
  name the same commit. A merge answer cannot cross a retarget since review,
  except when a stacked parent landed in the new base.
- A newer operator verdict wins, and an interrupted write is checked on
  GitHub before any retry.
- In a public repository, the posted note is scrubbed of private paths,
  repository names and credentials, and the full note is kept for the rework.

## What reverses this

The same trigger as ADR 001: giving agents their own GitHub App identity, so
GitHub's required approvals carry the operator's sign-off. Verdict comments,
whoever posts them, stop being the record of approval at that point.
