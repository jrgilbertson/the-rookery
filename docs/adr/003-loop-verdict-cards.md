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

The Captain posts one Loop verdict card for each pull request it holds and
transcribes the operator's Merge or Request changes answer as the standard
`Verdict:` comment, with the card's head on the `Head:` line.

Trust holds for two reasons. The Loop answer is tied to the operator's
Impeccable sign-in rather than to a GitHub comment any session could write,
and the transcribed comment keeps the same GitHub audit trail every other
verdict leaves.

These guards keep the transcription honest:

- The Captain transcribes only an answer from the card ID it recorded for the
  pull request's current hold, and only when Loop reports the answer came from
  the operator's Loop identity, which the charter records in the operator's
  own words. With no identity recorded, it transcribes nothing.
- A `Verdict:` comment the operator posts on GitHub after the card's answer
  wins, and the card is withdrawn.
- A crash between posting the comment and recording it is harmless: at the
  next wake the posted comment is simply the newer verdict.
- In a public repository, the Captain scrubs the operator's note of private
  paths, repository names, and credentials before posting, and keeps the full
  note for the rework.

## What reverses this

The same trigger as ADR 001: giving agents their own GitHub App identity, so
GitHub's required approvals carry the operator's sign-off. Verdict comments,
whoever posts them, stop being the record of approval at that point.
