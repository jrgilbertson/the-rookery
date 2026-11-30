# Design system audit

Review every page of the interface against its design system, find drift and repeated patterns, and recommend fixes, shared components, and design-contract upgrades for approval.

- **Cadence:** Wednesday at 04:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** The [`impeccable`](https://github.com/pbakaus/impeccable) skill, a browser tool the agent can drive, and a local development stack that can start unattended with Docker and seed a fictional signed-in account. Each run also needs a clone of your private automation-state repository; see [Shared run state](README.md#shared-run-state).

## Setup

Use a repository-specific slug in the prompt (`design-system-audit-<repository name>`). Keep the automation paused while validating its first manual run. Choose the model and effort from the Design/taste row in [ROUTING.md](../ROUTING.md). Replace each `<placeholder>` with your own project's value; values in square brackets (`[...]`) are filled in by the agent at runtime. The prompt discovers design contracts, sidecars, Reference Standards, UI paths, and validators from the repository, leaving only project-specific names, state repo, sign-in docs, and teardown commands as placeholders.

## Prompt

```text
Before assessing, confirm the `impeccable` skill is available to the selected agent. If it is missing or cannot load, report it and stop. Do not install or update skills or plugins.

History: clone or update <your private automation-state repository> at `~/.local/state/automation-runs`. Read `design-system-audit-<repository name>` runs and owner decisions before assessing. Follow that history repository's README for storage instructions, using its helper when available or its documented Git steps otherwise. Revisit declined or deferred findings only with new evidence, such as the pattern reaching more pages or getting worse.

Audit <product>'s interface against its design system with the `impeccable` skill and recommend fixes, consolidations, and contract upgrades for approval. Start at the repository root. In a multi-package repository, identify each UI target from the manifests or the tool's target choices. Run `impeccable context` once per target and `impeccable signals` for the same target. Select it with `--target` where supported or run just that command from the target directory. Use their output, `impeccable doctor --json` (without `--fix`), and repository manifests and docs to discover the design contract, sidecar file, declared Reference Standard (for example `DESIGN.md`, `docs/brand/visual-identity.md`, or an equivalent brand doc), UI source paths, and repository token/layout/sidecar validators and tests. Read the design contract in full.

Review every page, public and signed-in, each run, running unanchored critique before static detection:

1. Capture & unanchored critique: start the local stack in the background and sign in as a throwaway fictional account following <signed-in setup docs>. Inspect one representative screenshot per browser context (such as public and signed-in). If a first-visit banner, consent notice, or interstitial appears, capture it once as its own state when in scope, then clear it with the repository's documented test fixture or dismiss it through the UI. Verify the underlying page is visible before starting the batch. Capture every reachable public and signed-in page across a viewport × theme matrix (desktop and mobile across supported themes), pairing screenshots with ARIA/accessibility snapshots where available. Review token-bound routes and unreachable pages from code and name them; if the stack or sign-in fails, review signed-in pages from code and carry on. Always finish with <teardown command that removes the database volumes>; a kept database blocks next week's run. Group pages into families sharing a route group and page shell, and run unanchored `impeccable critique` and the `audit` rubric on each family before running static detectors—matching each surface's mode (Operate, Persuade, Read, or Experience) and checking interactive state completeness (empty, loading, error, disabled, overflow). Add page notes only where a page departs from its family.
2. Cross-family end-to-end journeys: walk 3–5 core end-to-end user journeys spanning multiple page families to catch cross-surface experience, state, terminology, and chrome inconsistencies that single-family critiques miss.
3. Mechanical validation, detection & consolidation: after the unanchored critique, run the discovered repo token/layout validators and sidecar tests, `impeccable doctor --json` (without `--fix`), and `impeccable foundations` (read-only). For both static and rendered checks, run `impeccable detect --json` from the repository or target root that owns the applicable `.impeccable/config.json` so its rules and waivers apply. Use the repository root if there is no config. Limit static scans to the discovered UI source paths (`detect` ignores `.gitignore`, and exit code 2 means findings). Run `impeccable extract` through its planning steps (Steps 1–3) and `distill` (read-only) to identify near-duplicate components to consolidate and redundant variants to prune. Audit core UI primitives for agent-readiness: one clear canonical primitive per job with no decoy duplicates, strict union props, and `no-restyle` guardrails.

Before writing the report, judge each draft recommendation on its own against current evidence. Apply the same bar to recommendations to leave a confirmed finding unchanged, and check how recommendations interact. Put only the recommendations you support in the approval list, in leverage order, highest first, with each one's four scores, evidence, tradeoffs, and uncertainty. List each rejected recommendation in one line with its reason, outside the approval list.

Report, in this order:

- Approval list: only the recommendations you support, in leverage order, highest first, with each one's four scores, evidence, tradeoffs, and uncertainty.
- This run's counts beside the last run's: validator and detector findings, duplicate-pattern clusters, consolidation and extraction candidates, sidecar mismatches, and pages rendered versus reviewed from code.
- Drift detail, grouped by cause: classify each departure explicitly as (a) **Accidental drift** (fix code to match the contract), (b) **Intentional evolution / truth drift** (code intentionally moved ahead—update the contract or sidecar, informed by `doctor`), or (c) **Missing primitive / consolidation candidate** (merge near-duplicate components or prune variants via `extract`/`distill`, or tighten agent-readiness constraints). Include page or journey, file and line, the broken rule or heuristic, and a fix using existing components and tokens.
- Extractions & consolidation: shared components, page templates, and near-duplicate merges from `extract` planning steps (Steps 1–3), redundant variants to prune from read-only `distill`, and agent-readiness primitive fixes (removing decoy duplicates, strict union props, `no-restyle` guardrails).
- Exact sidecar patch.
- Premium bar: contract revisions that raise craft toward the repository's own declared Reference Standard (found during discovery) plus `impeccable` as the craft/tooling bar, kept apart from drift; the contract's own identity always wins over every reference brand. Never invent hardcoded reference brands if no Reference Standard is declared—instead flag the missing Reference Standard as a recommendation and offer to work with the user to create one using `impeccable` to guide an interactive HTML visual picker grouped by recommended aesthetic areas (with live snapshots and links to the sites), so the user can choose Primary anchors and Secondary calibration to record in the repository's own brand or design docs as a single source of truth.
- Recurring findings: for any finding that appeared in two or more earlier reports, recommend a fix for the underlying cause and promote deterministic catches to a prescriptive lint, AST, or validator rule; otherwise name the design judgment or review that remains.
- Questions impeccable would have asked, and what was not assessed.
- Rejected recommendations: one line per rejected draft recommendation with its reason.

Keep screenshots only for issues that score 3 on impact and Premium Bar proposals. This is a strict read-only assessment: `impeccable` stays in read-only modes (`context`, `signals`, `critique`, `audit`, `detect`, `doctor` without `--fix`, `foundations` read-only, `distill` read-only, and `extract` through planning Steps 1–3), and tracked files, issues, and PRs stay untouched.

Save the final report afterward, with its screenshots under that slug's `evidence/[UTC run stamp]/` folder.
```
