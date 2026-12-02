# Changelog

All notable changes to The Rookery are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
at the repository level. One version describes the whole collection.

Because installs pull from `main`, this file is the "what changed since you last
looked" surface. GitHub Releases mirror its entries. Pull requests add fragments
under [`changelog.d/`](changelog.d/README.md) instead of editing this file
directly; [`scripts/changelog-rollup.py`](scripts/changelog-rollup.py) rolls
them up here before a release.

## [Unreleased]

## [1.0.0] - 2026-12-01

This Release Snapshot records the catalog at one validated state. Ordinary
installs continue to follow rolling `main`.

`1.0.0` turns the catalog into a fleet workflow on stock Orca: `repo-captain`
runs one persistent Captain per repository, and `reviewing-prs` brings
everything it holds to the operator in one Review Round. The catalog ships eight
skills: `active-learning`, `checking-skill-portability`, `managing-issues`,
`managing-obsidian-tasks`, `personal-chief-of-staff`, `repo-captain`,
`reviewing-prs`, and `storm-research`.

### Added

- `repo-captain` runs one persistent Captain per repository in Orca. It plans
  with the operator, dispatches Executors directly or through optional Domain
  and Design Leads, and asks at every wake which disjoint approved work can
  start now. A leaf that waits only on merge order starts at once as a parked
  build and opens its pull request after its prerequisite merges. The Captain
  serializes overlapping files and database migrations, pipelines ready pull
  requests in merge-queue repositories, and keeps tracker issues current through
  `managing-issues`. It is the only session that merges in its repository. Two
  hold tests decide what it merges and what it holds for the operator: whether
  the change is a sensitive kind, and whether verification effort × undo cost
  reaches 3. It carries out each verdict, acts only on the operator's recorded
  words and on live facts it rereads at every wake, and so runs the same routine
  after a restart as on any wake.
- `reviewing-prs` runs one Review Round across every repository the operator can
  merge in, plus every pull request that asks for their review. It reads each
  pull request from its raw diff at a pinned head commit, scores verification
  effort and undo cost from what the diff shows, and builds a local review page:
  a risk overview split at the hold line, then a plain-language summary and a
  before-and-after view for each pull request. A bundled script builds the page,
  escapes pull request text, sets a strict Content Security Policy, and rejects
  any head commit not read from GitHub. A round with nothing to decide ends as a
  short text summary. It posts each verdict as a comment naming the reviewed
  commit, and never merges or changes a label: the session that owns the pull
  request acts on it.
- A review contract shared by `repo-captain` and `reviewing-prs`
  (`references/review-contract.md`, shipped as an identical copy in each, with a
  repository check that fails when the copies differ). It defines receipts,
  trust rules, scores, the hold tests, and the PR review labels `review:held`,
  `review:auto-merged`, and `review:human-merged`.
  `docs/adr/001-verdict-trust-by-convention.md` records why a verdict comment
  and a pull request's `Owner:` line are trusted by convention while every agent
  shares the operator's GitHub login, and what would replace them.
- `active-learning` coaches the user through ideas into approved notes and Anki
  cards. It talks each idea through against a primary source and has
  `atomic-note` write what the user approves. It starts from recent activity, a
  source, a topic at the edge of what the user knows, a single concept, or a
  failing flashcard, and supplies one learning item to the daily review.
- `managing-obsidian-tasks` joins the catalog. It manages personal tasks as
  Obsidian notes and Base views from capture to close, defers to the official
  Obsidian skills, and applies an item `personal-chief-of-staff` already
  previewed to the user, reporting whether it applied, changed since approval,
  or failed.
- `checking-skill-portability` checks, read-only, that a skill package works the
  same in any harness that supports the Agent Skills specification. It runs the
  specification's pinned reference validator, then looks for single-harness tool
  names, required harness-only files, undeclared dependencies, and anything tied
  to the author's machine.
- An automation catalog in `automations/` of ten Orca jobs, each with its
  prompt, schedule, prerequisites, and setup: Sessions audit, Daily review,
  Analytics gap audit, Design system audit, Improve audit, State-machine
  correctness audit, Test audit, Optimize CI, Weekly codebase design, and Agent
  entropy audit. Runs on different hosts share earlier findings and the owner's
  decisions through one private Git repository, and `automations/README.md`
  carries that run contract as a template. Sessions audit covers every
  configured harness and checks each host for operational drift, including
  failed automations, reverted `review:auto-merged` changes, and stalled
  orchestrator sessions.
- `EVALS.md` explains when a Skill Eval earns its cost, ten principles for
  judging the results, and how to keep a reproducible Eval Record. Suites live
  in `evals/<skill>/` and share one pinned Promptfoo harness
  (`evals/package.json` and `scripts/evals/`) whose fixtures are checked offline
  on every push. Suites ship for `active-learning`, `managing-issues`,
  `managing-obsidian-tasks`, `personal-chief-of-staff`, `repo-captain`, and
  `reviewing-prs`.
- `GLOSSARY.md` is the shared vocabulary, formerly `CONCEPTS.md`, which stays at
  the root as a compatibility symlink. It defines the fleet roles (Captain,
  Domain Lead, Executor), Review Round, verdict, Held Changes, the PR review
  labels, and the eval vocabulary (Product Eval, Skill Eval, Eval Case, Eval
  Label, Eval Record, Baseline).
- `PRIORITIZATION.md` explains ranking work by leverage: impact × confidence
  over verification effort × undo cost, each scored 1 to 3 on facts an agent can
  check. Its "Rank by leverage" rule is copied into `GLOBAL-AGENTS.md`,
  `managing-issues`, and the review contract, and a repository check fails when
  a copy differs.
- `MACHINE-SETUP.md` is the maintainer's machine manifest for Claude Code,
  Codex, and Antigravity: skills, plugins, MCP servers, language servers, and
  global agent instructions. `scripts/check-machine-setup.py` reports where a
  machine has drifted from it.
- `TESTING.md` places every safeguard on one four-layer prevention pyramid. From
  the bottom: code design, permissions and sandbox, checks (types, lint rules,
  and tests run by Git hooks and CI), and instructions.
- `docs/adr/002-personal-rules-live-in-the-vault.md` records that the
  personal-system skills hold only procedure and read every personal rule from
  the user's vault.
- Pull requests add `changelog.d/` fragments, and `scripts/changelog-rollup.py`
  folds them into this file at release, so concurrent branches no longer collide
  on `CHANGELOG.md`.

### Changed

- `personal-chief-of-staff` is rebuilt as the single entry point to the user's
  personal system in Obsidian. The nightly daily review files each meeting with
  its notes, records promises, keeps the journal in the user's words, prepares
  tomorrow, names people worth contacting with a reason, and includes the
  weekly, quarterly, and annual reviews when due. It also answers vault
  questions, sets up sources, and triages the inbox. Every personal rule comes
  from the vault's agent guide, glossary, and `playbook`-tagged notes. Nothing
  is written until the user approves the exact numbered item, and it stores no
  run state. Meeting filing and relationship work from the retired
  `reviewing-meetings` and `managing-personal-crm` now run here, with a
  read-only macOS Contacts lookup and a 30-second limit on every Obsidian CLI
  call.
- `managing-issues` scores every issue it drafts or updates on impact,
  confidence, verification effort, and undo cost, shows the scores below each
  issue title in previews, and stores them in the tracker: Number fields on
  GitHub and label groups on Linear. Priority and estimates derive from the
  scores, and the Ready Frontier is listed in leverage order. A Captain's
  standing instruction can update readiness labels and tighten Scope and
  Verification. A change users will see asks for before-and-after screenshots in
  Verification. `.agents/managing-issues.json` moves to version 3 with optional
  `assignee.default` and `project.required` keys. A version 2 config still reads
  and drafts, and the first write asks setup to replace it.
- `storm-research` withholds reader-facing output until its fidelity review
  finishes, keeps the confidence mapping in `SKILL.md`, and uses one placement
  rule for research limitations.
- `ROUTING.md` recommends models for the Captain, Executor, Design/taste, and
  Writing roles by a written method. Its evidence lives in `docs/routing/`: an
  append-only results table, per-role inputs, and the picks, which repository
  checks keep in sync with the charts. It covers Anthropic, OpenAI, Google, and
  xAI, lists each model at its best-value effort, and was last refreshed on
  2026-11-30.
- `WORKFLOWS.md` Build and Ship describe the Captain and Review Round workflow,
  and now hold the delegation and handoff guidance that was in `ROUTING.md`.
- `GLOBAL-AGENTS.md` matches the maintainer's current global guidance, including
  the "Simplicity first" ladder, keeping a fixed bug's lesson in its strongest
  form, ranking by leverage, the 3P update, merging when the user asked for the
  merge, and judging a check by its own exit status.
- `SKILLS.md` covers creating a skill with each harness's `skill-creator`,
  checking portability, re-running Skill Evals when a model changes, and
  retiring a skill, including uninstalling it from each host.
- Repository checks run as one Lefthook `pre-push` group and in CI. They now
  reject concrete home-directory paths, tracked files under `outputs/` and
  `tmp/`, symbolic links other than `CONCEPTS.md`, and relative links that leave
  a skill package, and the Python checks are `pyright`-clean.
- The README and `TESTING.md` plates ship as lossless WebP renders.

### Fixed

- The opt-in `GLOBAL-AGENTS.md` freshness check compares the configured source
  with the copy on `origin/main`, so branches started before a refresh no longer
  fail.
- `managing-issues` reads back a new Linear issue's relationships and stops
  before the next write when Linear added one nobody approved.
- Repository verification bounds malformed inline-link scanning, treats YAML
  filenames as data, and replaces destination symlinks safely when syncing
  guidance.

### Removed

- `reviewing-meetings` and `managing-personal-crm`, now part of
  `personal-chief-of-staff`. The old source map (`sources.json`), the Source
  Access Audit, the Daily CRM Scan, and the Administrative Sweep are gone with
  them.
- `repo-gardener`. Recurring repository reviews run as Orca automations, and
  approved changes use the Compound Engineering workflow.
- `reviewing-ai-sessions`. The Sessions audit automation supplies the review
  prompt directly.
- `creating-portable-skills`, its signal scanner, and its custom evaluation
  harness. Each harness's own `skill-creator` writes skills,
  `checking-skill-portability` keeps the cross-harness check, and `EVALS.md`
  owns evaluation.
- `checking-simplicity`. In blind tests it added nothing over the global
  "Simplicity first" guidance, and every use started an extra subagent. `ce-pov`
  gives an independent verdict when one is wanted.
- `coordinating-work`, introduced and retired between snapshots, superseded by
  `repo-captain` and `reviewing-prs`.
- For each retired skill, update any saved automation job that lists it as
  required, then uninstall it on every host with `npx skills remove <name> -g`.
  Interactive `npx skills update` also offers to remove tracked installs.
- The YAML automation definitions for `personal-chief-of-staff` and
  `reviewing-meetings`, replaced by the Markdown automation catalog.
- `docs/model-evaluations.md`; `ROUTING.md` carries the short version.
- Repository-specific GitHub issue forms and the pull request template, so
  issues and pull requests use freeform bodies.
- The global guidance rule requiring an independent cross-model review for
  sensitive changes. Projects that need it carry it in their own guidance.
- A dead `.gitleaksignore` whose only entry named a commit from before the
  public history rewrite.

### Security

- `evals/package.json` overrides `cross-spawn` to `^7.1.0`, so the eval harness
  resolves 7.1.2 instead of 7.0.6, clearing the critical Windows
  command-injection advisory GHSA-ghv9-86vm-4v8m.
- `evals/package.json` overrides `ws` to `^8.23.0`, so every `ws` in the eval
  harness resolves to 8.23.1, clearing the high-severity advisory
  GHSA-37g9-w4hg-h9qr.

## [0.3.0] - 2026-10-15

This Release Snapshot records the catalog at one validated state. Ordinary
installs continue to follow rolling `main`. Before `1.0.0`, skill interfaces
and workflows may change between releases.

### Added

- `checking-simplicity` assesses safe ways to simplify a design, plan, codebase,
  or in-progress approach through one independent, read-only reviewer. It also
  handles explicit mid-build simplicity checks and proposed durable machinery
  that is not justified by the current need.
- `reviewing-ai-sessions` reviews session history for recurring friction and
  proposes evidence-backed changes to skills, rules, and enforcement. Maintain
  includes the review; applying specific proposals requires approval.
- `GLOBAL-AGENTS.md` publishes the maintainer's global guidance. The one-way
  sync script and opt-in pre-push freshness check keep it aligned with the
  configured local source.
- `SKILLS.md` defines repository package conventions and the evaluation workflow.
  A bounded `creating-portable-skills` suite uses stock Promptfoo providers for
  activation and a read-only portability audit in Claude and Codex. Subjective
  judgments remain provisional; strict capture and human calibration remain
  Unmeasured, and other packages await revalidation.
- `TESTING.md` explains project-owned verification, agent permissions,
  end-to-end checks, independent review, cache boundaries, and durable safeguards.
  New README and workflow illustrations introduce Huginn and Muninn and show
  delivery, maintenance, and learning.

### Changed

- `managing-issues` uses one canonical GitHub or Linear tracker for issue
  updates, parent and blocker relationships, readiness, and completion.
  First-use setup recommends an exclusive Linear readiness group and GitHub
  prefixed labels; existing configurations are not migrated. Explicit prior
  approval can cover routine reversible bookkeeping and predictable provider
  automation, while complete previews, readback, and approval for expanded
  scope remain required.
- `personal-chief-of-staff` provides guided source setup and a fictional starter
  map through host file tools. Version 3 maps roles to sources with optional
  harness access overrides; existing version 1 and 2 restrictions remain until
  an approved upgrade. Source examples distinguish templates, completed reviews,
  meeting evidence, approved notes, contact lookup, and durable records.
- Chief-of-staff wind-down separates approved corrections from tomorrow's
  planning and journal drafting. Daily and weekly reviews reconcile overdue,
  waiting, carried-over, and conflicting commitments; upcoming work feeds the
  plan. Coaching uses bounded Frontier Rounds, and Source Access Audits give
  concise coverage and claim limits.
- `creating-portable-skills` follows the Agent Skills format and delegates
  evaluation and corpus retuning to pinned upstream `build-eval` and `ce-retune`
  guides. Repository conventions remain in `SKILLS.md`. The review checklist
  and bundled signal scan support portable guidance without importing host
  procedure; required independent judgments cannot be supplied by the author.
- Repo Gardener uses a short policy with `protected_paths`, `max_pull_requests`,
  `scans`, `verify`, and optional `report_issue`. It senses one repository and
  dispatches bounded Executors through Compound Engineering publication and
  babysit; humans merge. Missing policy yields sense-only operation and an
  interactive setup proposal, with a later approval required before writing.
- Public X reads in CRM and chief-of-staff prefer Grok CLI when it provides the
  required capability and accept user-confirmed handles. A configured read-only
  API remains an alternative within the caller's limits.
- `ROUTING.md` is a human-facing role playbook; `WORKFLOWS.md` owns the workflow
  walkthroughs and `docs/model-evaluations.md` owns model-evaluation procedure.
  Ranked rows offer at most one model per provider. Gemini 4 Argon is provisional
  for Planner and Design/taste; Executor retains Opus 5.5 and Sol 6.1 without a
  tertiary. Evaluated effort and the maintainer's usual usage stay distinct.
- Working plans, brainstorms, raw dogfood notes, and point-in-time reports stay
  ignored. Durable outcomes belong in code, canonical docs, issues, ADRs, or
  maintained solutions. CI tool bootstrapping runs from a script to avoid an
  actionlint/ShellCheck pipe-buffer deadlock.

### Fixed

- Chief-of-staff reviews keep supplied results unverified, explain excluded
  source calls, and finish relationship judgment, task and inbox reconciliation,
  action dispositions, and calendar decisions before claiming completion.
- CRM uses bounded supported contact lookup after an empty unsupported phone
  search without weakening identity binding. Public X sandbox recovery requires
  fresh host approval and unchanged public query scope; turn exhaustion remains
  final, and unavailable reads retain Partial coverage.
- The portable-skill signal scan detects attached pressure markers, preserves
  whole-word text matching, and counts each matching line once. Unreadable
  inputs or reference traversal failures return errors instead of incomplete
  successful scans. The checklist keeps factual domain sentences even when
  they contain change words.

### Removed

- `checking-pr-readiness` and `checking-merge-readiness`, their helpers, and
  dedicated tests. Use Compound Engineering publication and babysit directly;
  Repo Gardener preserves verification, allowed-file boundaries, and human merge.
- `route-work`, introduced and retired between snapshots, and its bundled routing
  contract. Use `ROUTING.md` and invoke the chosen workflow or orchestration tools
  directly. For these three retired skills, interactive `npx skills update`
  detects upstream removals and offers to remove tracked local installations.
  Manually installed copies require separate removal.
- Repo Gardener's managed-run protocol, tracker records, scripts, and separate
  Executor contract. Existing `.agents/repo-gardener.yaml` files need the new
  policy keys; `maximum_workers` becomes `max_pull_requests`.
- Legacy behavioral suites, trigger lists, benchmarks, custom eval runners,
  schema checks, review server, cost tools, and simulators. Historical evidence
  remains in Git, but does not validate the replacement suite. Deterministic
  shipped-helper checks and safe synthetic fixtures remain.

## [0.2.0] - 2026-08-14

### Added

- Added the public OSS foundation: documentation, an MIT license, community
  templates, private security reporting, and a maintainer release checklist.
- Added a shared Lefthook `pre-push` check group and a read-only GitHub Actions
  workflow with the required check name `Tests Status`.
- Added repository and workflow banners with optimized GitHub display assets.
- Added `managing-issues` for GitHub and Linear issue relationships, readiness,
  approved updates, and evidence-based completion checks.
- Added `repo-gardener` for scheduled repository-health reviews that may carry
  one bounded improvement to an unmerged pull request.
- Added `storm-research` for source-backed research through independent
  practitioner, academic, skeptic, economist, and historian perspectives.
- Added `checking-merge-readiness` for a read-only whole-change review and a
  merge, debug, or do-not-merge recommendation.
- Added `checking-pr-readiness` for comparing a finished branch with its plan,
  checking the evidence, and surfacing unresolved risks before a pull request.
- Added `creating-portable-skills` for creating, revising, testing, and
  verifying the installation of skills across supported agent tools.
- Added `personal-chief-of-staff` for daily wind-down, weekly, and quarterly
  reviews with source checks and approval before changes are written.
- Added `managing-personal-crm` for relationship context, conversation prep,
  follow-ups, and staged note cleanup without a separate CRM database.
- Added `reviewing-meetings` for turning completed meetings into grounded notes
  and independently approved follow-up actions.

### Changed

- Expanded `WORKFLOWS.md` into the seven-job playbook and made the README the
  single public catalog for individually installable skills.
- Standardized skill tests around trigger contracts, runnable behavioral cases,
  concise run logs, matched comparisons, and per-tool installation checks.
- Defined `main` as the rolling install source and semantic-version Release
  Snapshots as immutable historical checkpoints rather than install pins.

## [0.1.0] - 2026-07-10

### Added

- Repository scaffolding: community files, issue and pull-request templates,
  the skills catalog layout, and the seven-job workflow map.
- The first repository rules for a curated catalog, rolling `main`, and
  installation parity.
