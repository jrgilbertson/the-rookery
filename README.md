<!-- markdownlint-disable-file MD041 -->

![The Rookery: A field guide to how I build with AI. Huginn comes home to a treetop rookery with a sealed field note.](docs/assets/the-rookery-readme-banner.webp)

# The Rookery

A field guide to how I build with AI. It connects a practical workflow for research, planning, design, implementation, shipping, maintenance, and learning with the skills and scheduled automations I use to run it.

A rookery is where corvids gather to nest. This one is named for Odin's ravens, Huginn and Muninn. Huginn is thought, Muninn is memory. Each morning they fly out to see the world, and each evening they return with what they've learned.

![Huginn waits with one more field note while Muninn pulls open a drawer in an overstuffed card cabinet to make room. Huginn is thought; Muninn is memory.](docs/assets/huginn-and-muninn.webp)

## Where to start

Three terms appear throughout this repository:

- **Skill.** A self-contained folder of instructions (and optional helper scripts) that teaches an AI coding agent a repeatable workflow in the [Agent Skills](https://agentskills.io) format.
- **Automation.** A recurring review prompt and schedule run in [Orca](https://github.com/stablyai/orca) (an agentic IDE for running several AI coding tools side by side) to inspect a repository or your recent work on a cadence.
- **Harness.** The AI coding tool that runs the agent and loads your skills, such as Claude Code, Codex, Cursor, Antigravity, or Gemini CLI.

Pick the document that fits what you want to do:

- **Follow the end-to-end process:** [WORKFLOWS.md](WORKFLOWS.md) walks through the five delivery jobs (Research through Ship) and the two feedback loops (Maintain and Learn).
- **Choose a model and effort level:** [ROUTING.md](ROUTING.md) compares current models by role across coding, design, and writing.
- **Set up agent safeguards and tests:** [TESTING.md](TESTING.md) explains how permissions, end-to-end tests, and independent checks protect work while giving agents room to run.
- **Rank findings, ideas, and tasks:** [PRIORITIZATION.md](PRIORITIZATION.md) explains the leverage formula used to order work.
- **Look up project terms:** [GLOSSARY.md](GLOSSARY.md) defines the repository's shared vocabulary.
- **Read the shared agent habits:** [GLOBAL-AGENTS.md](GLOBAL-AGENTS.md) is the canonical source of the global instructions my agents load before each repository's own `AGENTS.md`.
- **Understand the project's scope and visual system:** [PRODUCT.md](PRODUCT.md) covers the audience and product principles; [DESIGN.md](DESIGN.md) records the visual design system.

## Guiding principles

1. **Works across tools.** Skills should not depend on one agent or harness.
2. **Add skills sparingly.** Create one only when existing tools leave a repeated gap.
3. **Improve from use.** Turn recurring failures into tests, rules, or clearer instructions.

## Install

Start with a single harness and only the Rookery skills you want. You do not need multiple harnesses or the ~80 skills in my personal setup.

```bash
# 1. See available skills in The Rookery
npx skills add jrgilbertson/the-rookery --list

# 2. Install just the Rookery skills you want globally (example: issues + research)
npx skills add jrgilbertson/the-rookery -g --skill managing-issues storm-research

# Or install a single skill per project, or take all Rookery skills
npx skills add jrgilbertson/the-rookery --skill <name>
npx skills add jrgilbertson/the-rookery --all
```

Optional companion tools if you want to run the full workflow from [WORKFLOWS.md](WORKFLOWS.md) in one harness:

```bash
# Compound Engineering plugin (pick your harness: Claude Code or Codex)
claude plugin marketplace add EveryInc/compound-engineering-plugin
claude plugin install compound-engineering@compound-engineering-plugin
# Or for Codex:
codex plugin marketplace add EveryInc/compound-engineering-plugin
codex plugin add compound-engineering@compound-engineering-plugin

# Impeccable (optional, for UI design work)
npx impeccable install --global
```

Installation and runtime behavior remain harness-specific across tools that
support the [Agent Skills](https://agentskills.io) format. Add `-g` to install
once for your whole machine instead of per project. Run `npx skills update` to
get the latest changes to your installed skills.

`main` is the rolling catalog and the normal install source. Semantic-version
[Release Snapshots](GLOSSARY.md#release-snapshot) are immutable historical
checkpoints with release notes; they are not install pins.

[Machine setup](MACHINE-SETUP.md) is my new-machine manifest for Claude Code,
Codex, and Antigravity: global instructions, ~80 skills, plugins, MCP servers,
and host tools. Treat it as a reference, not a prerequisite.

## The workflows

Everything here fits into five core jobs, Research through Ship, plus two feedback loops: Maintain and Learn. The walkthroughs in [WORKFLOWS.md](WORKFLOWS.md) show how I run that system, and the skills in this catalog plug into it across compatible editors and harnesses.

- [**Research**](WORKFLOWS.md#research). Gather current evidence, test it against opposing views, and collect what you need to plan.
- [**Plan**](WORKFLOWS.md#plan). Write what to build, the limits execution must respect, and how you will check that it is done.
- [**Design**](WORKFLOWS.md#design). Write a visual design brief and shared design rules for interface work.
- [**Build**](WORKFLOWS.md#build). Implement and verify the plan one reviewable change at a time.
- [**Ship**](WORKFLOWS.md#ship). Simplify, review, and verify the finished change before merging and documenting it.
- [**Maintain**](WORKFLOWS.md#maintain). Turn recurring mistakes into tests, lint rules, skills, or written guidance.
- [**Learn**](WORKFLOWS.md#learn). Connect new knowledge to existing notes and turn unanswered questions into the next Research pass.

## The skills

### Personal & learning

- [active-learning](skills/active-learning/SKILL.md). Talk ideas through against primary sources and turn what you approve into notes and flashcards (using `atomic-note` when installed). Point it at recent activity, an article you just read, a topic, one concept, or a flashcard that keeps failing.
- [managing-obsidian-tasks](skills/managing-obsidian-tasks/SKILL.md). Manage personal tasks as Obsidian notes and Base views, from capture to close. Use it when you want personal todos tracked in your vault rather than in a GitHub or Linear issue tracker.
- [personal-chief-of-staff](skills/personal-chief-of-staff/SKILL.md). Run your personal system in Obsidian, covering daily and periodic reviews, meetings and promises, vault questions, and inbox triage. Use it to close out the day, prep for people, or work across your personal notes and sources.

### Research

- [storm-research](skills/storm-research/SKILL.md). Research a hard question through independent perspectives and produce a source-backed briefing that preserves disagreements and blind spots. Reach for it when a decision, investment, or long-form deliverable needs evidence from more than one angle.

### Engineering & review

- [captain](skills/captain/SKILL.md). Run one Captain per repository in Herdr, across every machine connected to `hc`, to start workers on issues, keep overlapping work in order, and merge routine pull requests while holding sensitive ones for your sign-off in Impeccable Loop. It needs helper commands and role templates that aren't published yet, listed in its `compatibility` field. If you use Orca, use `repo-captain` instead.
- [checking-skill-portability](skills/checking-skill-portability/SKILL.md). Check that a skill package works the same in any harness and with any agent that supports the [Agent Skills](https://agentskills.io) specification. Use it before sharing a skill written with Claude Code's or Codex's own `skill-creator`, or when moving a skill between agents.
- [managing-issues](skills/managing-issues/SKILL.md). Manage GitHub or Linear issues and their native parent and blocker relationships through the repository's canonical tracker. Use it to read, draft, create, or update a single issue or multi-issue graph, and to assess readiness, dependencies, or completion.
- [repo-captain](skills/repo-captain/SKILL.md). Run one persistent Orca agent per repository to coordinate concurrent workers, keep overlapping work and issues in order, and merge routine pull requests while holding the rest for your review, each held pull request coming to you as its own Loop card as soon as it is ready. Use it when a repository has several issues or epics moving in parallel rather than a single pull request.

See [SKILLS.md](SKILLS.md) for package validation rules and [EVALS.md](EVALS.md) for when to run Skill Evals and how to judge the results.

## The automations

I run recurring reviews in Orca to find improvements in my development work and
to run my personal daily review. Codebase audits hand approved findings to the
owning repository's Captain.
The [automation catalog](automations/README.md) contains copyable prompts,
schedules, prerequisites, and setup instructions. Configure these jobs in Orca
separately from installing skills.

- [Sessions audit](automations/sessions-audit.md). Use `ce-retro` to review recent AI sessions on a primary host and an optional paired host for improvements to the coding environment, check both hosts for operational drift, and get one combined list.
- [Product pulse](automations/product-pulse.md). See what external users did and where they got stuck in a daily report.
- [Daily review](automations/daily-review.md). Run the `personal-chief-of-staff` daily review each night in the vault to file the day's meetings and promises, help write the journal, prepare tomorrow, and include weekly, quarterly, and annual reviews when due.
- [Analytics gap audit](automations/analytics-gap-audit.md). Find shipped user actions without analytics and tracked events that never arrive, and recommend fixes or removals.
- [Design system audit](automations/design-system-audit.md). Review every page against the design contract and recommend cross-page visual consistency, component cleanup, and contract or usability fixes.
- [State-machine correctness audit](automations/state-machine-audit.md). Assess application lifecycles under retries and concurrency, and recommend fixes.
- [Test audit](automations/test-audit.md). Find tests to delete, merge, or speed up without losing protection, and find gaps in what the rest protect.
- [Optimize CI](automations/optimize-ci.md). Measure hosted CI waits, runner minutes, and local verification times to spot serial checks, weak caching, and duplicate work, and recommend fixes.
- [Weekly codebase design](automations/weekly-codebase-design.md). Find complexity the codebase no longer needs, such as facts with two owners, guards that outlived their reason, and shallow modules, and recommend at most three simplifications.
- [Agent entropy audit](automations/agent-entropy-audit.md). Find duplicated truth, dead code, stale guidance, and weakened guardrails, and recommend cleanups, mechanical checks, and standards updates.

## My other projects

- [Networked Thinking](https://networkedthinking.ai). My system for turning what I learn into durable, linked notes, explained through a book and website. Use it when something you learn should become knowledge you can connect and reuse.
- [Networked Thinking Skills](https://github.com/jrgilbertson/networked-thinking-skills). Skills for Networked Thinking notes in Obsidian. Use it when you want an agent to create or audit atomic notes.

## Standing on

This system builds on work by people who share theirs. Use their tools directly.

- [Compound Engineering](https://github.com/EveryInc/compound-engineering-plugin) by Trevin Chow ([@trevin](https://x.com/trevin)) and Kieran Klaassen ([@kieranklaassen](https://x.com/kieranklaassen)). Plans, implements, reviews, and documents the development work.
- [Matt Pocock's skills](https://github.com/mattpocock/skills) by Matt Pocock. The targeted grilling and issue-planning patterns that shaped `managing-issues`, plus [`writing-for-agents`](https://github.com/mattpocock/skills/tree/main/skills/productivity/writing-for-agents) for documents that an agent consumes.
- [humanize](https://github.com/harshaneel/humanize) by Harshaneel Gokhale. Its `ai-check` skill flags AI-sounding writing.
- [Impeccable](https://github.com/pbakaus/impeccable) by Paul Bakaus ([@pbakaus](https://x.com/pbakaus)). Shapes design direction, critiques interfaces, and keeps design systems coherent.
- [last30days](https://github.com/mvanhorn/last30days-skill) by Matt Van Horn ([@mvanhorn](https://x.com/mvanhorn)). Recent-signal research across Reddit, X, YouTube, HN, and the web.
- [Orca](https://github.com/stablyai/orca) by Jinjing Liang ([@JinjingLiang](https://x.com/JinjingLiang)). The agentic IDE I use to run this workflow across several harnesses. The skills also work directly in Claude Code, Codex, Cursor, Antigravity, Gemini CLI, and other compatible tools.

## Contributing

Fixes and portability PRs are welcome. New skills start as an issue. See [CONTRIBUTING](CONTRIBUTING.md) for how this repo stays healthy.

This is a solo-maintained project with no support SLA. Please report security
issues privately through the process in [SECURITY.md](SECURITY.md), and use the
[Code of Conduct](CODE_OF_CONDUCT.md) for community participation.

## License

[MIT](LICENSE).
