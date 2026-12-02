# Design system audit

Review every page against the design contract and recommend fixes for drift, missing primitives, and recurring usability problems.

- **Cadence:** Wednesday at 04:00.
- **Timezone:** America/Los_Angeles.
- **Requires:** [Impeccable](https://github.com/pbakaus/impeccable), a browser the agent can drive, a disposable local stack that supports fictional signed-in accounts, `managing-issues`, read access to the target's open issues, and [private run history](README.md#shared-run-state).

## Setup

Replace the angle-bracketed values, including the sign-in instructions and teardown command for this run's disposable environment. Use the Design/taste row in [ROUTING.md](../ROUTING.md) and validate the first run manually with the schedule paused.

## Prompt

```text
Load `impeccable` and `managing-issues`. If either cannot load, report it and stop.
Clone or update <your private automation-state repository> at `~/.local/state/automation-runs` and follow its README for storage. Read decisions and the three latest runs for `design-system-audit-<repository name>`, including any predecessor slug for this target.

Keep the target checkout and tracker read-only throughout this chat and use `managing-issues` to cite covering open issues and flag incomplete searches. Save a new UTC `runs/YYYY-MM-DD-HHMMSS-[host].md` report ranking supported findings by leverage, explaining each rejection in one line, and naming unassessed areas, then stop. On the owner's reply, append each exact decision once to `decisions.md`, write follow-up reports to fresh files, and hand only accepted work to the owning repository's Captain.

Audit <product> with Impeccable's observational checks. Keep builds, captures, tool state and seeded data outside the target checkout. Skip any tool mode that would write there, upload evidence, or apply a fix, and record the coverage gap.

1. Identify UI targets from the manifests. For each target, run `impeccable context`, `impeccable signals`, and `impeccable doctor --json` once, selecting the target where supported. Read its design contract in full. Locate its sidecar, declared Reference Standard, UI source, validators, and tests.
2. Start the disposable stack and use <signed-in setup docs> for the fictional account. Inspect one screenshot per public or signed-in browser context before capturing the batch. Capture an in-scope first-visit banner once, dismiss it with the fixture or UI, and verify the underlying page is visible. Capture every reachable page on desktop and mobile in each supported theme, with accessibility snapshots where available. Review unreachable and token-bound routes from source. If startup or sign-in fails, record which pages you could review only from code. On every exit, use <teardown command for this run's stack and volumes>.
3. Before consulting detector results, group pages by route family and shell. Apply the unanchored `critique` and `audit` rubrics to each family in its surface mode (Operate, Persuade, Read, or Experience). Check empty, loading, error, disabled, and overflow states. Note page-specific exceptions. Walk 3–5 core journeys across families and record where behavior, terminology, or navigation changes unexpectedly.
4. Run the read-only token, layout, and sidecar checks. Reuse static and rendered detector results when they match the revision, target, config, waivers, and capture conditions. For missing coverage, run `impeccable detect --json` from the applicable config root, or the repository root if none exists. Limit static detection to UI source paths because the detector ignores `.gitignore`. Exit code 2 means findings. Use `foundations` for readiness, the discovery and planning parts of `extract` for shared components or templates, and the assessment part of `distill` for redundant variants. Inspect competing primitives, permissive props, and missing restyling guards.

Write one recommendation row per cause. Classify it as accidental drift, an intentional change that the contract needs to reflect, a missing or duplicated primitive, or a design improvement supported by the declared Reference Standard. Cite the affected pages or journey, source line, rule, and proposed change. Include a proposed sidecar patch in the report only for a verified contract mismatch that needs one. Use the repository's design identity to judge proposed upgrades. If the Reference Standard is missing, flag it. The Captain can commission an interactive visual picker or implementation after approval.

Compare this run's counts with the last run's for rendered and source-only pages, validator and detector findings, duplicate clusters, consolidation candidates, and sidecar mismatches. For a finding seen in two or more earlier reports, recommend a deterministic check where possible or name the judgment it still needs. Give each recommendation's four leverage scores, tradeoffs, contrary evidence, and open questions. Retain screenshots only for impact-3 findings and proposed design upgrades, in this slug's private `evidence/[UTC run stamp]/` folder.
```
