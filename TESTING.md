# Testing with agents

I give agents as much freedom as possible to figure out how to do the work. I
put checks and governance around that freedom, then turn recurring failures
into durable safeguards instead of accumulating instructions.

I want the agent to understand the goal and have enough context to choose a
good approach. I also want limits on what it can change and evidence that its
work does what we intended. Instructions help it make decisions, but
permissions and checks carry the parts that should not depend on it
remembering a rule.

This is how I set up a repository for agent work. The same approach can help
you set up your own, whether you are working on a small project or several
connected applications. Start with the tools and checks you already have. Add
something when a problem you have observed, or a limit you need to enforce,
gives it a job.

## How work moves

![Six steps from defining the outcome through agent work, complete-flow verification, independent checks, delivery, and learning, with returns for failures and future improvements](docs/assets/testing-flow.svg)

These six steps describe what needs to happen as the work progresses. They can
use the same tools, and they do not require the agent to stop and ask at every
step. Focused checks run while it works, permissions apply throughout, and a
recurring failure can lead to an improvement before the run is finished.

### Define the outcome and boundaries

Before the agent starts, I describe the result I want, what it may change, and
which actions need approval. I give it the project context and a way to check
its work. That lets it make decisions without having to guess what a good
result looks like. Where the environment can restrict access, I use
permissions and sandboxing to enforce those limits.

Within those limits, the agent can choose how to solve the problem and take
ordinary reversible steps without asking me about each one. Actions outside
its authority still need the required approval. I want the controls to protect
the work while leaving the agent room to exercise judgment.

### Let the agent work

Fast feedback lets the agent correct a failure while the relevant context is
still available. Use focused tests during development, then run the required
checks for the affected work before handoff. For a bug, first reproduce the
failure, then verify the fix through the same path.

Give people and agents the same repository-owned commands. Native test
runners, Git hooks, and CI should work across harnesses without depending on
an agent hook. Keep checkpoints cheap enough that agents use them
regularly.

Use those repository-owned commands as completion evidence. They may refresh
dependencies or generated output that a direct compiler or test-runner call
skips, so a raw call can fail on stale state or pass against the wrong one.
Direct calls remain useful for diagnosis. When you filter a check's output,
keep the check's own exit status: in a shell pipeline such as `check | tail`,
the pipeline reports `tail`'s status unless `pipefail` is set.

### Verify the complete flow

Individual components can pass their tests while the complete operation still
fails. I want to exercise the path someone will actually use, including the
connections between its parts. For an application, that may be a browser test
of a user completing a task. For setup scripts, it may be an actual
installation in a disposable environment. For documentation, it may be checks
of the links and content. End-to-end testing means following the real
operation far enough to establish the result; it does not always mean using a
browser.

For setup and automation work, make the first implementation slice exercise
the actual starting state, required hosted configuration, one successful
operation, and a repeat operation before expanding the implementation. For
example, database synchronization needs to handle the existing schema during
initial setup or recovery, then apply a later migration through the normal
workflow. Put repeatable checks in the consuming repository's normal test or
workflow commands. If activation awaits approval, track the exact remaining
action in the owning task and report the operational outcome as pending.

A hook-installation investigation made this concrete. Installing Git hooks from
a second worktree rewrote the first worktree's hook launcher scripts (the small
executable scripts Git runs to invoke a checkout's checks). Existing tests
mocked the installer, so they could not catch the interaction. A disposable
test with the real installer reproduced it; a prototype with checkout-owned
hook launcher scripts preserved both checkouts' checks. The test showed why the
checkouts needed separate launchers. An instruction to coordinate installation
would have left the shared-state problem in place.

I also keep the amount of testing proportionate to the change. The
installation problem justified a test using the real installer because a mock
had missed the failure. A small prose edit would not justify a new
model-evaluation harness. The check should establish the result and protect
the relevant limits without creating more work than the change needs.

Agents add tests faster than anyone reviews them, so I also keep the suite
small. Before adding a test, name the behavior change that would make it fail.
Skip it if the answer is nothing, a harmless refactor, or a break that another
test already catches. Prefer a complete-flow test for whether a feature works,
and unit or property tests for logic with many inputs. Mock what the
repository does not own, such as external services and time, rather than its
own modules. Browser tests are slower, so use them for flows people rely on
rather than for every variation.

### Enforce independent checks

Local feedback helps the agent correct its work. Required CI checks establish
whether the change meets the project's merge requirements independently of the
agent's report. Git hooks can be skipped, so the checks required before merge
also need to run in CI.

Make failures visible. Record the failing command, revision, and relevant
environment. An unresolved failure in a required check blocks handoff or
delivery. Repeated retries do not make a failing result successful. Give
repair work an owner, and obtain approval before expanding the task's scope.
Required human approvals remain separate from a passing test result.

### Deliver the verified work

The checks need to cover the version that will reach users. If the product has
separate releases, run all required release checks freshly before changing
production. If merging deploys the product, enforce those requirements before
merge. A PR that passes the checks selected for its change does not prove that
every flow in the product has been tested.

Each project decides which checks run locally, before merge, and before a
release. Record any checks deliberately left until later so people know what a
passing result establishes. Run browser tests and checks against changing
service or database state freshly. Reusing dependency downloads can save setup
time without replacing those executions.

### Learn from the run

I look back at recurring corrections, failed checks, and unnecessary
coordination to see what should change before the next run.
The [Sessions audit automation](automations/sessions-audit.md) uses `ce-retro` to
review recent AI sessions on each host alongside the repository's skills,
workflows, guidance, and configuration. It recommends changes to the coding
environment based on the session evidence.

Sometimes the useful change is to remove a rule or a redundant check.
Sometimes a check that appears repetitive protects a different requirement and
should stay. The session evidence helps distinguish those cases. I keep the
lesson on the lowest layer of the
[prevention pyramid](#where-safeguards-belong) that can hold it, so the next
run benefits from it.

## Review tests and CI on a schedule

Outside any single run of the six steps above, recurring audits review the test
suite and CI on a calendar schedule. The
[Test audit automation](automations/test-audit.md) starts with the costliest
tests and uses `ce-simplify-code` to find ones to delete, merge, or speed up.
Each deletion needs proof that another test catches the same break, or that
the test could not catch one. It then maps high-risk behaviors to the evidence
that protects them and reports gaps. [Optimize CI](automations/optimize-ci.md)
compares CI waits, runner minutes, and local verification times each week and
finds the jobs that set the wait. The
Captain can run a separate `ce-optimize` experiment for an approved finding.

These reviews help identify work to do. They do not establish that a particular
change passes its required checks; those checks still run against the version
being delivered. The [automation guide](automations/README.md) contains the
prompts, schedules, and setup instructions.

## Where safeguards belong

![The prevention pyramid: code design is the wide base, then permissions and sandbox, then checks, with instructions at the narrow top. Muninn flies in beside the checks layer carrying a learned check.](docs/assets/testing-safeguards.webp)

First fix the underlying cause. Then keep the mistake from coming back with
the prevention pyramid. Start at the bottom, and move up only when a layer
cannot hold what you need:

| Layer, from the bottom | What it does | Its limit |
| --- | --- | --- |
| Code design | Changes the code so the mistake cannot be written: one way to do a thing, a clearer API, types that rule out bad values. | Needs a product-code change and its owner, and covers only the mistakes the design rules out. |
| Permissions and sandbox | Limit what the agent can access or do, including agent hooks that can block an action before it runs. | Cannot tell whether permitted work is correct. |
| Checks | Types and lint rules read the code without running it; tests run it and check what it does. Git hooks and CI decide when checks run. | Catch only what they check. Local Git hooks can be skipped, so checks required before merge also run in CI. |
| Instructions | Tell the agent what to do. Path-scoped rules load when work touches a path, skills load for a matching task, and prose loads always or only when someone finds it. | The agent still has to read and follow them. |

The base is the widest layer because most prevention belongs there, and it is
the strongest. A bug you can reproduce usually becomes a test, and a
convention becomes a lint rule. Lessons that fit no lower layer become
instructions, which is often the right choice for something you cannot
automate yet.

Decision records and solution notes explain why a safeguard exists, but they
do not enforce it, so they are not layers. Keep each rule in the one place
that owns it, and say what that place checks and what it leaves to the agent
or the operator.

Evals are not a layer either. An eval asks a model what the agent does with an
instruction, so it helps you tune the top layer rather than enforce anything.
Tests never call a model; evals always do, and the repository gate never runs
them. Use one when a lesson has landed in instructions because no lower layer
could hold it, and you need to know whether the wording works.
[EVALS.md](EVALS.md) says when to run one and how to judge the results.

## Start small; optimize when needed

A useful starting setup is an explicit permission boundary, existing test
commands that agents can run, independent CI for required merge checks, and an
end-to-end check of the important real operation. Document the required
approvals and what must pass before delivery. These can be existing
mechanisms; they do not require a new coordinator or testing framework.

For a larger repository, affected-project selection can reduce unnecessary
work. Start with full suites for affected projects and their dependents, using
existing dependency metadata and runner discovery. Declare service or database
dependencies when the tools cannot discover them. Run broader checks when
ownership is unknown or dependencies are unclear. If discovery fails, report
the failure rather than success with no checks selected.

Selection decides what must run. Caching decides whether a repeatable
computation can reuse earlier evidence. Cache tasks that produce the same
result from the same inputs only after verifying which inputs they use and
which outputs they produce. Check that changed inputs invalidate the result
and that generated outputs are restored. Keep a fresh-run option, and never
let an old cache success override an unresolved failure. Add shared caches
only when their benefit justifies their trust and maintenance costs.
