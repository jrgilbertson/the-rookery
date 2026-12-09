<!-- markdownlint-disable-file MD041 -->

![A ropeway carries work through five stations, Research, Plan, Design, Build, and Ship, from left to right. Huginn clips a dispatch satchel onto the wire; Muninn winds the return reel. Separate Maintain and Learn lines return improvements and questions.](docs/assets/the-rookery-workflows-banner.webp)

# The workflows

My workflow has five main jobs: Research, Plan, Design, Build, and Ship. Maintain turns recurring problems into tests, rules, and documented lessons. Learn turns experience into linked notes and new research questions. Both feed back into the work.

Each section explains what I do, which tools I use, and when I'm ready to move on. The tools come from four main sources:

- **The Rookery** (installed from this repository): `storm-research`, `managing-issues`, `repo-captain`, `reviewing-prs`, `checking-skill-portability`, `active-learning`, `personal-chief-of-staff`, `managing-obsidian-tasks`, and the [scheduled automations](automations/README.md).
- **[Compound Engineering](https://github.com/EveryInc/compound-engineering-plugin)** (`ce-*` and `lfg`): `ce-ideate`, `ce-pov`, `ce-brainstorm`, `ce-plan`, `ce-debug`, `ce-work`, `lfg`, `ce-simplify-code`, `ce-code-review`, `ce-test-browser`, `ce-dogfood`, `ce-noslop`, `ce-commit-push-pr`, `ce-babysit-pr`, `ce-compound`, `ce-retro`, and `ce-optimize`.
- **[Impeccable](https://github.com/pbakaus/impeccable)** (`impeccable *`): design briefs, interface audits and critiques, component extraction, and `DESIGN.md` documentation.
- **[Orca](https://github.com/stablyai/orca)**: the agentic IDE that runs parallel worktrees, multi-harness agents, and scheduled automations.

Other skills named below (`grilling`, `writing-for-agents`, `last30days`, `humanize` / `ai-check`, `atomic-note`, and Modern Web Guidance) install separately from their own repositories; see [Machine setup](MACHINE-SETUP.md).

| Job | Goal | Key tools | Move on when |
|---|---|---|---|
| [Research](#research) | Gather enough information to plan | Deep research, `ce-ideate`, `storm-research`, `ce-pov` | The purpose is clear, findings are current and challenged, and useful information is gathered |
| [Plan](#plan) | State what to build and the limits it must respect | `ce-brainstorm`, `ce-plan`, `grilling` | The goal, completion checks, limits, inputs, tools, and final result are named |
| [Design](#design) | Write a design brief and shared design rules | `impeccable shape`, `impeccable audit` and `critique`, `DESIGN.md` | The brief exists and the visual choices are written down |
| [Build](#build) | Make and check one small part at a time | `ce-work`, `lfg`, `repo-captain`, Orca worktrees | Required CI checks pass, the work stays within its limits, and the design is followed |
| [Ship](#ship) | Review and verify the change, then merge it | `ce-simplify-code`, `ce-code-review`, `ce-commit-push-pr`, `ce-babysit-pr`, `reviewing-prs` | A human has read the work and its explanation makes sense |
| [Maintain](#maintain) | Keep the repo useful and prevent repeated mistakes | Orca automations, `ce-compound`, `impeccable extract` | The lesson is saved in the strongest form that can enforce it |
| [Learn](#learn) | Connect new knowledge to existing notes and name the gaps | `active-learning`, `atomic-note`, `personal-chief-of-staff` | Notes are linked and unanswered questions are named |

Before starting work, I choose the available tools, who owns the result, and which model and reasoning effort (how much thinking budget a model spends before answering, such as low, medium, or high) fit the task. [Model and effort guidance](ROUTING.md) covers leading, execution, design, and writing. The sections below explain where I start.

## Foundations

The workflows need three things:

- **A repository for the work.** I use repositories such as GitHub for code and knowledge. Branches let agents work in parallel, version control records changes, and backups help protect the work.
- **A lasting home for personal knowledge.** Obsidian, Notion, or plain Markdown files can hold knowledge outside an AI provider's memory. Point each agent at the same source so every tool can read it. Turning off an agent's built-in memory is a separate choice; it keeps knowledge from collecting somewhere only one provider can reach.
- **One shared set of agent instructions.** Every agent in every project on my machine reads the same file before the repository's own `AGENTS.md`. It contains habits that apply everywhere: put simplicity first, reproduce a bug before fixing it, and keep working until the result is verified. Each project adds its own rules. I change the shared file rarely and deliberately because it affects every run.

My shared instructions live at `~/.codex/AGENTS.md`. Each harness links to, imports, or syncs that canonical file so every tool follows the same rules; see [Global agent instructions](MACHINE-SETUP.md#global-agent-instructions) for the per-harness paths.

[GLOBAL-AGENTS.md](GLOBAL-AGENTS.md) is a published copy for reference. Agents in this repository do not load it. An agent that changes global guidance edits `~/.codex/AGENTS.md` and ships the synced copy as its own small PR right away, never inside other work. [`scripts/sync-global-agents.sh`](scripts/sync-global-agents.sh) documents how the copy is kept current.

[MACHINE-SETUP.md](MACHINE-SETUP.md) lists the global instructions paths, skills, plugins, and MCP servers I set up on every machine, with install commands and a drift check.

The skills work in VS Code, Claude Cowork, Cursor, Codex, Gemini CLI, and other compatible tools. I use [Orca](https://github.com/stablyai/orca) to run several agent tools side by side in one project.

## Research

**Goal:** Gather enough information to plan.

I start wide, looking at system design, current practices, industry trends, and how the pieces fit together. Then I narrow to the problem in front of me. I also ask the AI what I may have overlooked.

Once I understand the problem better, I look at what already exists. Lessons about a project live in its `docs/solutions/`. My personal knowledge vault holds notes and research that apply across projects. Each lesson has one home, so agents do not have to sort through duplicate copies.

I give the model the project background, the decision or work the research serves, current official documentation, and opposing views. Without that information, the answer can be generic or outdated.

The question determines which tool I use:

- Deep research. Ask a capable model directly to study a codebase, method, or topic. Use it when you need broad understanding without a specialized research process.
- `ce-ideate` from Compound Engineering. Develops ideas about what to build and checks them against evidence. Use it when research has not yet pointed to a clear product or improvement.
- [`last30days`](https://github.com/mvanhorn/last30days-skill). Finds recent discussion and reports of use about a topic or person. Use it when recent experience matters more than depth, such as when comparing the latest models.
- [`storm-research`](skills/storm-research/SKILL.md). Studies a hard question from independent practitioner, academic, skeptic, economist, and historian perspectives. It produces a source-backed briefing with the evidence, disagreements, and gaps. Use it when the research should become a lasting record of those different views.
- `ce-pov` from Compound Engineering. Gives a clear recommendation based on the project and checks outside facts when the answer depends on them. Use it for a focused decision that needs an answer rather than a research report to keep.

Before moving to Plan:

- **I know what the research is for.** The decision or work it supports is clear.
- **The findings have been checked.** They are current and hold up against official documentation and opposing views.
- **I have enough information to plan.** I can move forward without another round of research.

## Plan

**Goal:** Write what to build, how to check it, and the limits the work must respect.

I usually plan in the session that did the research. A one-time audit or early investigation stays with the issue, pull request, or research system. It does not become repository documentation by default.

First I settle the problem, what a good result looks like, and how I'll know it's solved. `ce-brainstorm` writes that down when the outcome is still open. `ce-plan` then records the decisions, parts of the work, files, tests, and risks. It leaves the implementation to the agent that builds it.

I read the first draft closely and spend more time on what we're building than on how the code will be written. A plan can sound reasonable and still produce something wrong or generic. I spend more time planning than I did before AI because changes are harder to make once execution is underway. AI also makes small experiments, research, and prototypes cheap enough to try ideas before and during planning.

Agents that were not in the planning session review the plan against the current system, recent research, and official documentation. An agent reviewing its own work shares the assumptions and blind spots that shaped it. That review can approve a convincing structure instead of checking the evidence.

[Compound Engineering](https://github.com/EveryInc/compound-engineering-plugin) drives this step. I choose the entry point based on what the research left unresolved:

- `ce-brainstorm`. Writes a plan of requirements and confirms what to build. Use it when important questions about the outcome remain open.
- `ce-plan`. Records decisions, parts of the work, files, tests, and risks in one plan. It does not implement the work. Use it when the outcome is clear enough to plan how to deliver it.
- `ce-debug`. Finds the cause of a bug before proposing a fix. Use it when the work starts with broken or unexpected behavior.
- `ce-pov`. Answers a focused planning question using the project's evidence. Use it when one decision blocks the plan and more research would add little.

Every agent follows the "Simplicity first" ladder in my [global agent guidance](GLOBAL-AGENTS.md#simplicity-first) while it plans and builds, and asks "can this be simpler?" in the same session. When I want an independent verdict on whether something can be simpler, I ask `ce-pov`.

Sometimes the remaining questions depend on one another. I consider a focused grilling session when a decision is costly to reverse, affects a large part of the system, determines later answers, or would otherwise leave the agent guessing how to judge completion. For example, who owns authentication may determine how long sessions last and who can access data. Settle that first. Unrelated open questions stay in `ce-brainstorm`; clear requirements and ordinary, reversible decisions go to `ce-plan`.

Install `grill-me` and `grilling` separately from [Matt Pocock's skills](https://github.com/mattpocock/skills). Each round asks the questions that can be answered independently, recommends an answer for each, and waits. Questions that depend on those answers come later. The tools look up facts in the repository or environment rather than asking you for them. The session settles decisions, and planning records them in the repository's documents.

Once I confirm that we understand the work the same way, it returns to the Compound Engineering planning session. For work an agent can finish on its own, I use this template:

```yaml
goal: Complete [objective] until [verifiable end state],
  respecting [constraints],
  using [inputs/tools],
  producing [artifact/handoff].
```

Before moving on:

- **The goal is clear.** We have named the work to finish.
- **Completion can be checked.** We agree on what proves it is done.
- **The limits are clear.** Scope, required approvals, excluded work, and quality expectations are stated.
- **The inputs and tools are known.** We know which sources, systems, and repositories the work needs.
- **The result is named.** The work will produce a merged PR, a findings document, or a decision someone can act on.

When a plan needs issues, [`managing-issues`](skills/managing-issues/SKILL.md) manages parent, sub-issue, and blocker relationships in GitHub or Linear. It reports which required open issues have no required sub-issues and are ready to start, listed by [leverage](PRIORITIZATION.md) with the highest first, which suggests what is best to pick up next. Build still decides how the work runs: the models, worktrees, and stacked branches.

### Do I save plans?

No. Plans, brainstorms, and early ideas can stay in the ignored paths named in `.gitignore` while the worktree exists. Keep their useful results in the place that will maintain them. [Working artifacts](AGENTS.md#working-artifacts) defines where temporary material and lasting results belong.

## Design

**Goal:** Write a design brief and shared design rules that agents can follow.

Design helps refine the research and plan. It continues while building, polishing, and maintaining the interface. Work without an interface skips this step.

AI often falls back on the same gradients, feature cards, and groups of three. I counter that with a written design system: a chosen style, reusable design values with rules for their use, and the components that use them. I follow the [DESIGN.md standard](https://github.com/google-labs-code/design.md).

When design needs to come first, I start with [Impeccable](https://github.com/pbakaus/impeccable). It chooses the right design workflow unless the exact command is already clear.

- `impeccable shape`. Writes a design brief from the audience, desired feel, and visual limits. Use it before planning or building an interface whose visual direction is still open.
- `impeccable audit` and `impeccable critique`. Audit checks technical quality; critique reviews the visual design. Use them during design and after implementation to find concrete problems.
- The design system. Records design values, components, reasons, and rules in `DESIGN.md`. It gives agents shared visual guidance as the interface changes.

Before moving to Build:

- **The interface has a design brief.** For work with a substantial interface, design discovery has shaped the research and plan.
- **The visual choices are written down.** The design system names the reusable values and what agents must avoid.

## Build

**Goal:** Build and verify one small part of the plan at a time.

Small parts make the work reviewable; they do not determine the final design.
A root-cause fix may span several parts. I accept that work when it produces
a clearer, more reliable result, and verify the complete change before calling
the problem solved.

Several worktrees can run in parallel. A worktree is a separate working copy of the repository. Each agent builds on its own branch without overwriting another agent's work.

A harness is the tool running the agent, such as Claude Code, Codex, Antigravity, Cursor, or Gemini CLI. In Orca, each worktree can use the one that suits its task.

I choose models based on how I'll judge the result. For work I can check objectively, I compare the expected cost of getting a passing result, not just the price of one attempt. For look and feel, I use the cheapest model whose result stays close enough to the best. Work that needs both must pass the objective checks first; preference then decides among the passing results.

`ce-work` from Compound Engineering handles one part of the plan at a time so I can inspect changes as they land. `lfg` runs from plan to pull request without check-ins. `/goal` in Claude Code and Codex keeps working toward one completion condition across turns. I use these autonomous modes only when the goal is clear and completion can be checked.

Compound Engineering handles planning, execution, review, and saving lessons inside each worktree. One session usually owns the work and makes sure it gets finished. I add Executors when parts of the work can be done separately, and I use orchestration tools to supervise them. I hand off the work when another session should take over. [Model and effort guidance](ROUTING.md) covers how to choose models.

For ongoing repository work, [`repo-captain`](skills/repo-captain/SKILL.md) runs one persistent [Captain](GLOSSARY.md#captain) per repository in Orca. The Captain has each piece of work planned with me and builds once I approve its plan, working whether I am at the keyboard or away, driven only by my recorded words in its charter and live facts it rereads from GitHub, the tracker, and Orca at every wake (when a read-only watcher, polling about every 3 minutes, sees a pull request state change outside live workers' own branches; every 30 minutes while workers are active; and in a full sweep every 2 hours; the [wake timer](skills/repo-captain/references/wake-timer.md) lists what the watcher misses). Before dispatching, it scouts the default branch, sends each approved plan to an Executor running `lfg <plan>` and each lone `ready` issue straight to `lfg`, starts a planning Executor that runs `ce-brainstorm` and `ce-plan` with me over Impeccable Loop for everything else, makes a leaf wait only on a hard overlap (it needs something the other adds, both change one database object, or both heavily rewrite one file) while light edits to a shared file run in parallel, allows at most one database migration to queue or merge at a time and renames a migration whose version fell behind without changing its SQL, merges only the repair while the default branch's CI is red, and keeps issues current through `managing-issues`. It starts every Executor itself, with no coordinating session in between, and merges or holds an Executor's pull request only after that Executor's `worker_done` says stock `lfg` reached DONE; otherwise it sends the work back to rerun `lfg`. On its one read of the raw diff it also holds each pull request to a quality bar, running no review pass of its own: one that is over-engineered, off-plan, sloppy, or weakly verified goes back once for another `lfg` run, and is held with the concern named if it still falls short. A leaf whose prerequisite only orders merging starts at once, and the Captain judges its pull request after that prerequisite merges. A rare large coupled initiative goes through one stacked `ce-plan`/`lfg` run, or through a one-off session that hands its pull requests to the Captain; that session opens them with the Captain's ownership line only after it has finished pushing, since the Captain merges what it owns. It keeps the runway I set in its charter: when fewer approved leaves wait to start, it starts planning Executors on the next related leaves, from approved scope first and then from leaves assigned to me, unless I told it to stop, and each planner asks me to approve its whole bundle of plans on one Loop card that it checks by sha256 before building. It never blocks on me: it makes reversible choices on its own (preferring a clean root-cause fix and asking me before a workaround that would weaken a repository guard, and queuing non-obvious judgment calls as Problem, Decision, and Tradeoffs, each sent to me at once as a non-blocking Impeccable Loop card when Loop can take it, and kept for catch-up until I keep or revise it), keeps irreversible choices and human-only actions pinned in open decisions until I answer or confirm them done, and interrupts with an alert only for a public-repository exposure or a Captain merge gone wrong. Decisions, human actions I can do now, alerts, and stall notices each reach me once through Impeccable Loop, or in the Captain's chat when Loop can't take them. CE and Orca retain execution and lifecycle mechanics.

Tests, linters, CI checks, and the design system help enforce quality before a change ships. Written instructions still depend on being read and followed. Maintain explains where to put each kind of rule.

[Testing with agents](TESTING.md) covers repositories with several languages and projects, as well as smaller ones. It explains which checks belong in local work, at merge, and at release. The project owns check selection and caching across agent tools.

During a build, I use:

- [Orca](https://github.com/stablyai/orca). Runs parallel worktrees, delegates across agent tools, and supports feedback on selected elements in the browser. Use it for independent parts of a plan or direct visual iteration on an interface.
- **Impeccable, mid-build.** Reviews and polishes visual work, checks technical quality, handles edge cases, and offers three versions of a selected element with the option to apply one. Use it to keep the interface aligned with the design brief and the project's limits.
- [Modern Web Guidance](https://github.com/GoogleChrome/modern-web-guidance). Supplies current browser API and CSS guidance for frontend work, alongside Impeccable's design direction and Vercel's React guidance. Compare native capabilities with existing components on the quality of the result; verify behavior and browser requirements when replacing a component. Its telemetry is on; [Machine setup](MACHINE-SETUP.md) explains why.
- `ce-test-browser` and `ce-dogfood`. Check the browser flows affected by a branch. Dogfood can also fix small problems, add regression tests, and commit its changes. Use `ce-test-browser` for a focused check or `ce-dogfood` for a repair pass that runs on its own.

Before moving to Ship:

- **The required checks pass.** Run the selected CI and local checks, including browser checks for interface changes when the project requires them. Tests exercise the code that will ship, not a stand-in.
- **Setup and automation work has operational evidence.** Follow the [complete-flow verification guidance](TESTING.md#verify-the-complete-flow); carry any pending activation action into the handoff.
- **The work stayed within its limits.** Each agent built its assigned part. Changes in scope went back through Plan.
- **The design was followed.** Interface work matches the design system and brief.

## Ship

**Goal:** Review and verify the change, then merge it.

Build ends when the agents believe the plan is complete. I check that belief and refine the work before shipping. Simplifying and reviewing before opening the PR lets reviewers focus on what changed.

The shipping steps run in this order:

1. `ce-simplify-code`. Makes the code easier to follow without changing its behavior.
2. `ce-code-review`. Reviews the change independently before a PR exists.
3. `ce-test-browser` or `ce-dogfood`. Checks browser behavior when the change affects the interface. Use a test run or let dogfood find, fix, and commit problems as it goes.
4. `ce-noslop` and [`humanize`](https://github.com/harshaneel/humanize) (`ai-check`) for prose people will read. `ce-noslop` removes AI writing habits while keeping the author's voice. `ai-check` flags writing that sounds like AI.
5. [`writing-for-agents`](https://github.com/mattpocock/skills/tree/main/skills/productivity/writing-for-agents) for documents written mainly for an AI agent.
6. `ce-commit-push-pr`. Commits, pushes, and opens the PR after the project's publishing requirements pass for the commit being sent.
7. `ce-babysit-pr`. Handles CI failures and review feedback until its chosen monitoring mode reaches its documented stopping point.

I can also ask the agent to explain the change or a concept it introduced. Compound Engineering handles publication and monitoring without a separate local readiness check. Interactive publication hands off to `ce-babysit-pr` automatically. In unattended pipeline runs, the caller starts `ce-babysit-pr` explicitly. Publishing a stacked PR series can hand off stack-aware monitoring, and the caller keeps that watcher rather than starting a second one.

A successful bounded pipeline run and an interactive report that the PR looks ready to merge describe only what they checked. Neither means the PR was merged. I merge ordinary PRs myself, unless a [`repo-captain`](skills/repo-captain/SKILL.md) Captain has my [merge approval](GLOSSARY.md#merge-approval). The Captain is the only session that merges in its repository. It judges each ready PR from its raw diff against the default branch under the shared [review contract](skills/repo-captain/references/review-contract.md), reading policy from the default branch only. It merges routine PRs within approved scope that meet its quality bar — and held PRs covered by a per-issue or class charter pre-authorization — once checks pass, review threads are resolved, and the PR body shows evidence beside each Verification item, pinning the merge to the judged head (`--match-head-commit`), posting a four-line `Fleet: auto-merge` receipt, and adding `review:auto-merged` (removing `review:held` if present) after GitHub confirms the merge. Anything else that meets either [held changes](GLOSSARY.md#held-changes) test (a sensitive kind, or V × U ≥ 3), anything Captain-authored, or anything with an unresolved `request changes` verdict gets `review:held`, a `Fleet: hold` receipt, and its own Impeccable Loop verdict card, and waits for my verdict. The card names the reviewed head, what changed, the findings, and the Captain's call; the Captain posts my Merge or Request changes answer as the verdict comment, and a verdict I post on GitHub or give in its chat still counts. On merge-queue repositories, the Captain enqueues instead of merging directly; it keeps each PR's worktree until GitHub confirms `MERGED` or `CLOSED` (unmerged). For a confirmed managed PR stack, explicit land approval lets `ce-babysit-pr` merge and sync each layer through the stack tool and confirm it landed. Pull requests add a changelog fragment under [`changelog.d/`](changelog.d/README.md) instead of editing [`CHANGELOG.md`](CHANGELOG.md) directly, and release prep rolls those fragments into `CHANGELOG.md` with [`scripts/changelog-rollup.py`](scripts/changelog-rollup.py).

[Held changes](GLOSSARY.md#held-changes) follow those two tests, and [PR review labels](GLOSSARY.md#pr-review-labels) (`review:held`, `review:auto-merged`, `review:human-merged`) report where a PR stands without gating a merge.

When PRs are waiting on me, [reviewing-prs](skills/reviewing-prs/SKILL.md) gathers open, non-draft PRs from repositories I can merge in, plus requests for my review elsewhere. It reads the raw diffs, including unlabeled PRs. Each decision card starts with what the change does and a simple explanation, then recommends a call and gives the reason. Blockers come first. In-flight rows flag changes that meet a hold test. The audit counts merges since each repository's last audit (seven days on first use) and lists gaps in merge authority.

I choose a [verdict](GLOSSARY.md#verdict), check the exact comments and review actions, and confirm before anything posts. The posted comment names the commit I reviewed. The Captain acts on it at its next wake or when I say verdicts are in. If the head moved after a merge verdict, the Captain checks the delta under the [after-verdict rule](skills/repo-captain/references/review-contract.md#after-a-verdict). A request for changes goes back to its owning session. I merge or hand off any PR nobody owns.

One GitHub login does all of this, mine and the agents', so GitHub can't tell my verdict from an agent's comment. [ADR 001](docs/adr/001-verdict-trust-by-convention.md) explains why I accept that for now and the triggered upgrade that replaces it: giving agents their own GitHub App identity with write access and no approval or bypass permission so GitHub branch protection can authenticate sign-off directly. [ADR 003](docs/adr/003-loop-verdict-cards.md) explains why the Captain may post my Loop card answer as that verdict comment. One other part stays simple until triggered: each Captain keeps its charter and state local on one host (move hosts by copying the state folder until multi-host state sync is needed).

CI blocks merge until the project's selected requirements pass. [Testing with agents](TESTING.md#deliver-the-verified-work) explains how to divide broader checks between local work and release. GitHub can enforce a PR for every change, resolved review comments before merge, and no direct pushes to main, including by administrators. Each of those protections must be turned on.

Before merge:

- **A human has read the finished work.** The written requirements were met, tests and QA passed, and a plain-language before-and-after walkthrough held up. `ce-babysit-pr` handles the mechanics; I read the review comments. A routine PR merged under my merge approval is the exception.
- **The explanation makes sense.** The agent explains what the issue fixed, with before and after examples.

## Maintain

**Goal:** Keep the repository useful and prevent repeated mistakes.

Repositories and systems need care over time. Maintenance runs throughout the work, not only after merge.

I schedule recurring reviews in Orca. [Sessions audit](automations/sessions-audit.md)
uses `ce-retro` to review the past 24 hours of AI sessions alongside The Rookery's
skills, workflows, guidance, and configuration. One job on my primary host
also reviews a paired host's sessions through a read-only worker and merges
both hosts' findings into one list. I review
and approve specific changes before applying them through the workflow that
owns the work.

Other [automations](automations/README.md) review tests, CI, codebase design,
and agent entropy. Their prompts and schedules live separately from skills:
a scheduled prompt can invoke an existing skill or describe a review directly.
I copy them into Orca and choose the target repository, agent, and schedule there.

Impeccable handles design maintenance. `impeccable extract` finds patterns used three or more times for the same purpose and turns them into shared design values and reusable building blocks. `impeccable document` rebuilds the design documentation from what shipped, so the tools can read the design rules rather than guess.

`ce-compound` saves lessons worth keeping when I solve a problem, often before opening the PR. It writes the symptoms, cause, failed attempts, fix, and prevention strategy to `docs/solutions/`. Planning and debugging use those documents later, so I spend less time solving the same problem again.

First address the cause in the design or implementation. Removing duplicated
state, for example, can eliminate a synchronization failure instead of leaving
every caller responsible for avoiding it. Then keep the lesson with the
[prevention pyramid](TESTING.md#where-safeguards-belong), starting at the
bottom: code design, then permissions and sandbox, then checks, then
instructions. The pyramid chooses a safeguard; it does not limit the scope of
a justified root-cause fix.

When a lesson belongs in a skill, Claude Code's `anthropic-skills:skill-creator` writes or revises the package, and [`checking-skill-portability`](skills/checking-skill-portability/SKILL.md) checks the package for anything tied to one harness or one machine before it ships. That check reads the package; when a skill must behave the same in several harnesses, run it once in each. Use a skill when a recurring gap needs a reusable procedure rather than a one-time instruction. [`SKILLS.md`](SKILLS.md) covers skill authoring and model changes. [`EVALS.md`](EVALS.md) covers Skill Evals and their evidence.

This matters with agents because they produce code quickly and do not reliably remember corrections between sessions. Lessons that depend on memory fade. A capable model planning in a repository can find the decision records and solutions without extra machinery for retrieving them.

Before moving to Learn:

- **The lesson is in the repository.** It has been saved on the lowest layer of the prevention pyramid that can hold it.

## Learn

**Goal:** Connect what I learned to existing notes and name what I don't understand yet.

Learn is about my knowledge rather than the system's. Some lessons come from a software change. Others come from reviews, meetings, relationships, and the rest of life and work.

I choose the tool based on what I need to do:

- [`active-learning`](skills/active-learning/SKILL.md) (its daily learning item also appears in the [daily review](automations/daily-review.md)). Talks each idea through with you, checks it against the source, and has `atomic-note` write the notes and cards you approve. Point it at an article you just read, a topic you want mapped or a frontier of what you don't know yet, one concept, a flashcard that keeps failing, or a digest of your recent notes, highlights, AI sessions, and flashcards.
- [`personal-chief-of-staff`](skills/personal-chief-of-staff/SKILL.md). Runs the nightly [daily review](automations/daily-review.md): files the day's meetings and promises, helps write the journal, prepares tomorrow, suggests people worth contacting, and adds the weekly, quarterly, or annual review when one is due. It also answers questions about my notes and people. Nothing is written until I approve the exact item.

I usually capture lessons from software work before opening the PR. When a change reveals a topic worth keeping, I use the [`atomic-note`](https://github.com/jrgilbertson/networked-thinking-skills) skill from Networked Thinking to write a note and link it to related topics. Questions the note leaves open become further reading, follow-up issues, or a new research question.

[Networked Thinking](https://networkedthinking.ai) is the system behind those notes. Each atomic note holds one idea and connects to related notes rather than being filed into folders. I wrote the book and the site, and the notes in this loop follow that method.

AI helps me move faster, but what I know determines how well I can use it. Broad knowledge lets me think beyond the code, propose an approach the model did not suggest, and connect the work to basic principles. It helps me question the result, tell good work from work that only looks good, and notice more of what I don't know.

For the loop to close:

- **The new knowledge is connected.** Useful topics became atomic notes linked to what I already knew.
- **The gaps are named.** What I still don't understand became reading, follow-up issues, or the question that starts the next Research pass.
