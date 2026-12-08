---
title: "Grant skill-internal subagents in Orca worker briefs"
date: 2026-12-07
last_updated: 2026-12-08
category: workflow-issues
module: "skills/repo-captain"
problem_type: workflow_issue
component: development_workflow
severity: medium
applies_when:
  - "A brief dispatches an Orca worker to run a skill that launches its own subagents, such as ce-plan, ce-doc-review, ce-code-review, or lfg"
  - "Someone proposes deleting the repo-captain brief's subagent rule as redundant"
  - "A brief tells a worker to start no other workers or sessions"
tags: [orca, worker-briefs, subagents, delegation, repo-captain, planning-executors]
retire_when: "Orca's dispatched-worker preamble no longer forbids subagents; check the worker preamble text a fresh Orca worker receives for the 'no subagents or helper workers unless the task asks' line"
---

# Grant skill-internal subagents in Orca worker briefs

> **Historical note:** `repo-captain`'s Domain and Design Leads were retired
> on 2026-12-08, and the Captain now starts every Executor directly. The
> paragraph below about coordinating roles records why the rule once carried
> an exception for Leads; the rule now reads "start no other workers".

## Context

Orca prepends a standard preamble to every dispatched worker's task. It
includes the line "Do only this task, yourself: no subagents or helper workers
unless the task asks." The line comes from Orca, not from this repository's
`AGENTS.md` or anyone's global guidance, and those say the opposite: delegate
when a skill or workflow calls for it.

A `repo-captain` planning worker was told to run `ce-brainstorm` and `ce-plan`.
`ce-plan`'s research and its mandatory `ce-doc-review` step launch subagents,
and so does `ce-code-review` later in `lfg`. The worker hit the conflicting
instructions, followed the stricter one, and treated the Orca line as
forbidding the subagents those skills need. Every planning Executor would hit
the same conflict, since each one runs `ce-brainstorm` and `ce-plan`.

## Guidance

The preamble already makes an exception "unless the task asks", so the brief
should ask. `repo-captain`'s worker brief template in
`skills/repo-captain/references/briefs.md` carries a subagent rule:
the skills the brief names, and the skills they call, may run their own
subagents. Keep that rule in every brief that names such a skill. Do not edit
Orca's installed preamble: an update overwrites it, and installed tools stay
read-only.

Scope the grant to subagents a named skill launches as part of its own
procedure. Do not widen it into permission to start arbitrary workers. When
the rule also limits starting other workers, leave room for any role whose
job is starting them. While `repo-captain` had coordinating roles that
started Executors of their own, the first wording of the rule, "start no
other workers", told those roles not to do their job. Review caught it, and
the rule carried an exception for them until they were retired. Every worker
is now an Executor, so the rule reads "start no other workers" again.

## Why This Matters

Without the grant, a strict worker either skips a mandatory skill step, such
as `ce-plan`'s document review, or stalls on it. The run looks complete while
it is missing the review it was supposed to get. With no record of why the
rule exists, it reads as a restatement of the default and invites deletion in
a simplification pass, which would bring the failure back.

## When to Apply

- Writing or amending any brief for an Orca worker that runs a Compound
  Engineering skill, inside or outside `repo-captain`.
- Reviewing a proposal to cut the subagent rule. Check first whether Orca's
  preamble still carries the "no subagents" line.
- Writing any "start no other workers" limit. Check every role the brief
  template covers before stating it absolutely.

## Examples

Before, the brief named the skill and nothing else, and the worker read the
Orca preamble as banning the skill's subagents:

```text
Run `ce-brainstorm`, then `ce-plan`, asking the operator through Loop.
```

After, the brief template states the grant once for every worker:

```text
- the subagent rule: the skills the brief names, such as `lfg`, `ce-plan`, and
  the skills they call, may run their own subagents; start no other workers
```

See also
[Defer to the gates a routed workflow already owns](../architecture-patterns/defer-to-the-gates-a-routed-workflow-already-owns.md).
That learning covers a wrapper that restates a gate the wrapped workflow
owns. This one covers the inverse: a wrapper that forbids delegation the
wrapped skills need.
