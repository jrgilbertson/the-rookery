---
title: "Keep the wake timer alive for any work the Captain defers"
date: 2026-12-12
category: workflow-issues
module: "skills/repo-captain"
problem_type: workflow_issue
component: development_workflow
severity: medium
applies_when:
  - "A repo-captain rule tells the Captain to hold, release, or wait on work until a later wake"
  - "A plan says deferred work will be picked up at the next wake, heartbeat, or sweep"
tags: [repo-captain, wake-timer, deferral, host-load-gate, liveness]
---

# Keep the wake timer alive for any work the Captain defers

## Context

The host-load gate tells the Captain to hold a worker start while the
1-minute load is at or above the CPU count and to leave that work for the next
wake. The same change tells it to release a worker that would only wait, with
`worker-stop`, and restart it once its condition clears. The plan behind it
assumed held work would be picked up at the next wake or, at worst, at the
2-hour sweep.

That assumption was wrong as first written. The Wake timer section of
`skills/repo-captain/SKILL.md` keeps the timer running only while one of its
listed counts is nonzero, and the wake-timer reference has step 9 stop the
timer at zero. Before the fix, held starts and released workers were in none
of those counts. A Captain whose only pending work was a held start, such as
when another Captain's fleet loads the shared host, would stop its timer. Then
no heartbeat, sweep or pull-request wake would come, and the held work would
wait until the operator happened to message the Captain. Code review caught
this before merge, and the fix added the count "starts the host-load gate
held, released workers waiting on it included". A wait on the operator needs
no count, because their answer or message wakes the Captain.

## Guidance

Whenever a rule defers work to a later wake, check the Wake timer count list
in the same change. Deferred work must appear in a count, or the timer that is
supposed to bring it back can stop first.

Ask three questions of any new hold, wait or release rule:

1. What wakes the Captain when the condition clears? A pull request, worker
   message or Loop answer only wakes it if that event can actually happen.
2. If nothing else is in flight, is any count still nonzero? If not, step 9
   stops the timer and the sweep never runs.
3. Does the rule's own text promise a pickup, such as "for the next wake" or
   "until the sweep"? That promise holds only if a count keeps the timer up.

## Why This Matters

A stalled hold is silent. Nothing fails, no card posts, and the Captain's
quiet-wake line looks normal, so the operator learns about it only by
noticing that approved work never started. That is the outcome the gate's
design rules out: the Captain should pick work up again on its own once load
falls.

## When to Apply

- Adding or changing any rule that holds a start, parks or releases a worker,
  or waits on an outside condition.
- Reviewing a plan whose assumptions say deferred work waits for the sweep or
  heartbeat.
- Removing a count from the Wake timer list: first check that no deferral
  depends on it.

## Examples

Before the fix, the Wake timer list ended with the pull-request counts:

```markdown
- held pull requests the Captain owns
- unadopted pull requests awaiting the Captain's review or the operator's verdict
```

After the fix, it also counts the deferred work:

```markdown
- held pull requests the Captain owns
- unadopted pull requests awaiting the Captain's review or the operator's verdict
- starts the host-load gate held, released workers waiting on it included
```

Related: [shipping-executable-helpers-in-a-markdown-skill-catalog.md](../conventions/shipping-executable-helpers-in-a-markdown-skill-catalog.md)
covers bundling helpers such as `skills/repo-captain/scripts/host-load.py` in a skill.
