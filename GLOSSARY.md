# Glossary

The shared vocabulary of this project: the entities, named processes, and
statuses that mean something specific here. Prefer an established industry
term or a plain description. Add a project term only when it names a precise
requirement used in more than one place, or stored data that has to stay
compatible. Capitalizing an ordinary workflow phrase does not make it a
concept. This is a glossary, not a specification.

## Personal workflows

### Next-Day Commitment

An intention for the next day, reviewed with the user, that ties together
three parts: current evidence or a premise the user stated (the basis), an
outcome the user chose, and how anyone could see it was done (the finish line).

It can be written as ordinary prose. If the user's own wording leaves out one
of the three parts, keep their wording and leave it marked incomplete. It
records an intention; tasks and the calendar still hold the actual plan.

_Avoid_: Meaningful Commitment

### Promise

Something one person said in a conversation that they would do for another,
in either direction: the user to someone else, or someone else to the user. It
names who owes whom, what, and by when if a date was stated. The user's own
intentions for a day are a **Next-Day Commitment**, not a promise.

_Avoid_: Action item, commitment, follow-up

### Someday/Maybe

An open task with no due date: work the user could pick up, not work that is
due.

_Avoid_: Backlog, icebox

### Daily review

The nightly conversation in which the chief of staff files the day's meetings
and **Promises**, helps the user write the day's journal, prepares the next day,
and raises a few things worth thinking about. It includes the weekly,
quarterly, or annual review when one is due.

_Avoid_: Evening session, nightly review

### Frontier Round

One numbered set of at most five questions put to the user at once, each with
a recommended answer, asked in plain chat and answered in one reply. A
question is included only when its answer could change the recommendation,
plan, or reading of the situation, and when every question it depends on is
already answered; the others wait for the next round. A round with no
questions is valid.

### Knowledge Frontier

The ideas just beyond what a learner's notes already cover: the ones they
could learn next because they build on what they know. A learning coach maps
it when the user asks what they don't yet know about a topic.

## Workflow processes

### Delivery Sequence

The five jobs that take work from idea to release: Research, Plan, Design,
Build, and Ship. Each job turns a named input into something the next job can
use. Design applies only to work with an interface, and it continues through
the later jobs rather than standing as a separate stop.

### Repository Learning Loop

The Maintain loop: it turns problems that keep recurring in the repository
into tests, rules, reusable procedures, decision records, or documentation. It
improves later work at every stage of the Delivery Sequence, not only after
Ship.

### Personal Learning Loop

The Learn loop: it turns the operator's experience into linked personal
knowledge, names the gap that is left, and hands a sharper question back to
Research. It differs from the Repository Learning Loop because it improves
the operator's understanding, not the repository's safeguards and
procedures.

### Leverage

The order in which to take work from a list of choices: the value to users
times our confidence it will deliver, divided by the product of verification
effort (how hard the result is to confirm) and undo cost (what a wrong change
could break and what it would take to reverse it).
[PRIORITIZATION.md](PRIORITIZATION.md) defines the scales.

## Choosing models

These terms describe how [ROUTING.md](ROUTING.md) recommends a model for each
role.

### Base

The measured starting point for model recommendations: benchmark suites from
different publishers that report quality and cost for the same model, effort,
and tasks, combined on one scale. It covers coding and general work, and it
gives an order of models and each model's best-value effort.

### Setting

One model at one effort level. Recommendations compare settings, so one model
is "better" than another when its listed setting scores higher, whatever
either could reach at another effort. A model's best score at any effort is
its ceiling.

### Order

How settings are listed. A setting that is at least as good for no more cost
comes first. Otherwise, a higher-scoring setting comes first only when it
costs at most 20% more for each point of quality it adds.

### Best-Value Effort

The effort level to stop at for one model: the last level before the next step
up costs too much for what it adds. A step's price is how much more it costs,
in percent, for each point of quality it adds. Levels that a cheaper level of
the same model beats are set aside first.

### Pareto Frontier

The settings that score higher than every cheaper setting. A listed
setting that is not on the frontier has a cheaper alternative that scores at
least as well. ROUTING.md calls it "the frontier".

### Practitioner View

What people who use the models report, gathered from recent public posts each
time the recommendations are refreshed. A report does not change a
recommendation on its own. It informs the maintainer's judgment, and an
adjustment that relies on one says so.

### Judgment

The maintainer's own call, made last. It can override the measurements when
the adjustment says so and names what would change it.

### Everyday Model

The model a vendor itself recommends for most day-to-day work. When the
vendor's own sources disagree, it is the model the vendor's coding tool runs
by default. It is the starting point for ROUTING.md's [Executor](#executor) row.

### Flagship

The model a vendor recommends for its hardest work. It is the starting point
for ROUTING.md's [Captain](#captain) row.

### Rationed

A model that a vendor's plan limits more tightly than its others, through a
cap, a faster draw on the plan's allowance, or billing to credits. A rationed
model never takes another model's place in the Executor or Captain row, even
when it scores higher for less.

### Role Input

A recorded fact that bears on a role the base does not measure: a vendor's
own guidance about its models, a related benchmark, or a preference ranking.
Each one names its source and the date it was read.

### Adjustment

A written departure from the base in a role's recommendation. It says what
changed from what, which role input justifies it, and what would reverse it.

## Fleet coordination

### Captain

The one persistent session per repository that builds from plans the
operator approved, dispatches [Executors](#executor) directly, and is the
only session that merges in that
repository. It acts only on the operator's recorded words and on live facts it
rereads at every wake (each timer tick, operator message, or restart), and it
never blocks on the operator. Do not call it the Coordinator or Team lead.

### Executor

A bounded worker session dispatched by a [Captain](#captain) or the
operator to implement a scoped task or
[Implementation Leaf](#implementation-leaf), verify the result, and deliver it
without merging. In [ROUTING.md](ROUTING.md), the Executor row recommends the
model for this role.

A planning Executor is the variant a [Captain](#captain) starts for work that
is not ready to build: it plans a bundle of related leaves with the operator
over Impeccable Loop, asks the operator to approve all their plans on one
card, stops once they do, and never implements them. A fresh Executor builds
each approved plan.

### Runway

The number of operator-approved leaves a [Captain](#captain) keeps waiting to
start, set by the operator as `Runway:` in the charter. Leaves being planned
or awaiting a batch approval card count toward it, so the Captain plans ahead
only for the shortfall and workers never wait on planning.

### Merge Approval

What the operator has approved a [Captain](#captain) to merge without asking
again. It is recorded in the Captain's charter for its repository's approved
rolling scope: the work the operator handed over in recorded words, plus any
leaves assigned to the operator that the Captain pulls forward
when approved scope runs dry (unless told to stop). It also includes any
per-issue held-change pre-authorization the operator recorded under a stated
bar, any class pre-authorization of a named kind of tooling change (never a
user-visible interface, migration, access, privacy, or money), and any change
the operator made to the scope, the merge bar, or the held changes. Only the operator's recorded approval creates or changes it. It covers
merging and nothing else.

### Held Changes

The changes that wait for the operator, however clean the pull request,
unless the operator pre-authorized them. Two tests decide: a list of sensitive
kinds, and a score line on verification effort and undo cost. The review
contract's [hold tests](skills/repo-captain/references/review-contract.md#hold-tests)
state both. A project's own guidance, or the operator's edit, can change the
list of sensitive kinds; only the operator's own edit moves the score line.

## Issue management

### Canonical Tracker

The one issue system allowed to own a repository's issues and to receive
changes to them. A request that starts from an issue in another tracker
reaches the canonical issue only through one exact link that the tracker
itself provides; otherwise Managing Issues asks for the canonical issue or
stops. An issue in another tracker is never a second place to write.

### Implementation Leaf

One issue whose deliverable and Verification (its section of observable
completion checks) fit one pull request that can be delivered and reviewed on
its own. A stacked series of pull requests is one leaf only when no pull
request in the stack delivers behavior anyone could observe on its own;
otherwise each such pull request is its own leaf. A change that fits one leaf
needs no parent issue. An issue whose deliverable is research, a decision, or
a person's action is not an implementation leaf and gets no estimate (the
tracker's score-derived effort field); one whose Verification allows shipping a
pull request is a leaf and gets one.

### Ready Frontier

The implementation leaves in a requested issue family that are ready to work
now: their readiness is `ready`, and their current blockers in the tracker
and their declared prerequisites are all met. It is worked out from a fresh
read of the canonical tracker before work is handed off, and listed in
[Leverage](#leverage) order, highest first. It is never stored as its own
record of work status.

## Shipping and verification

### Safeguard

Anything that keeps a corrected mistake from coming back. A **check** and an
**instruction** are both safeguards.

### Check

A safeguard that runs automatically and fails on its own: a type, a lint rule,
or a test. Git hooks and CI are where checks run, not checks themselves.

### Instruction

A safeguard the agent has to read and follow: a path-scoped rule, a skill, or
prose. Instructions differ in when they load, not in how they are enforced.

### Install Probe

A quick check, run once per agent tool, that an exact skill revision installs
the way the repository documents and loads on one test request. Passing it
shows the skill installs and loads in that tool, not that it behaves well.
The maintainer runs it after merge, against the published version. Agents
never install an unmerged version locally to probe it.

### Installation Parity

The maintainer installs from this repository exactly the way a visitor does.
Nothing in the [published catalog](skills/README.md) may depend on anything
that exists only on the maintainer's machine, such as absolute paths, private
names, or assumptions about their personal setup. The repository's text check
rejects local home-directory paths in tracked files, and review catches
private names and other personal assumptions. Because this repository is
public, the rule applies to every tracked file, not only to published skills.

### Release Snapshot

A semantic-version tag and GitHub Release that mark one validated state of the
published catalog and never move. It is a historical checkpoint with release
notes, not a version to install from: ordinary installs follow `main`, and a
correction gets a new release tag rather than moving an old one.

### Review Round

The pull requests, gathered across repositories, that the operator reviews in
one sitting: every one in a repository they can merge in, and every one that
asks for their review. Each is fixed at the head commit it was read at. The
operator answers a round with one set of [verdicts](#verdict).

### Recommendation call

The reader’s judgment about a pull request at its reviewed head, with one
reason: `Ready to merge`, `Not ready`, or `Your call`. The operator can choose
any of the four verdicts regardless of that recommendation.

### Verdict

The operator's decision on one pull request at the head commit reviewed,
given on its [verdict card](#verdict-card), in a GitHub comment, in the
Captain's chat, or in a [Review Round](#review-round): `merge`,
`request changes`, `defer`, or `not applicable` for a pull request that is not
theirs to decide. A merge verdict covers the change as it stood at that
commit. A later change to the pull request is judged by the review contract's
[after-verdict rule](skills/repo-captain/references/review-contract.md#after-a-verdict).
A merge verdict clears a hold on that pull request and never changes
[Merge Approval](#merge-approval).

### Verdict card

The Impeccable Loop card a [Captain](#captain) posts for each pull request it
holds, as soon as it holds it. It names the reviewed head, says what changed,
lists the findings, and gives the Captain's
[recommendation call](#recommendation-call); the operator answers Merge or
Request changes, and the Captain posts that answer as the
[verdict](#verdict) comment.

### PR Review Labels

Three GitHub labels that show where a pull request stands in review.
`review:held` marks one waiting for the operator's [verdict](#verdict).
`review:auto-merged` marks a routine or charter pre-authorized (per-issue or
class) one merged under [Merge Approval](#merge-approval).
`review:human-merged` marks a held pull request merged after a per-PR merge
[verdict](#verdict). Both post-merge labels replace `review:held` if it was
present, once GitHub confirms the merge. The labels are for visibility and
reporting only. A review reads every open pull request that is ready for review
and every one merged recently, so a missing or stale label never hides one, and
no label allows a merge.

## Evaluation

See [EVALS.md](EVALS.md) for evaluation methods and evidence.

### Product Eval

An evaluation of an application's AI feature across one or more turns.

### Skill Eval

An evaluation of an agent using a skill to carry out a task.

### Eval Case

One concrete request, with its context and what counts as success.

### Eval Label

A pass or fail for one output on one check, with the reason and who gave it,
a person or a model.

### Eval Record

The evidence from a run of Eval Cases, including their transcripts and labels.

### Baseline

The reference run against which another run is judged.

### Unmeasured

A result for which the available evidence supports neither a pass nor a fail.

## Research synthesis

### STORM Research

A deep, source-backed investigation. It establishes what is already known,
assigns independent research perspectives, preserves their disagreements, and
combines their findings. Its questions cover facts, assumptions, constraints,
mechanisms, system relationships, change over time, and knock-on effects. It
can inform a decision, but unlike `ce-pov` (which gives a short verdict
grounded in the project), its main result is a multi-perspective research
record.
