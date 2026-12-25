---
title: Keep repository issue configuration semantic at transport boundaries
date: 2026-08-17
last_updated: 2026-12-25
category: architecture-patterns
module: skills/managing-issues provider configuration
problem_type: architecture_pattern
component: development_workflow
severity: medium
applies_when:
  - A repository-level workflow supports more than one provider or client transport
  - Provider metadata has different runtime representations across transports
  - First-use setup must capture durable repository choices without freezing session mechanics
  - A request starts from a non-canonical tracker
tags:
  - agent-skills
  - issue-management
  - repository-configuration
  - provider-boundaries
  - linear
  - interactive-setup
  - canonical-routing
---

# Keep repository issue configuration semantic at transport boundaries

## Context

Issue-management configuration and provider access solve different problems.
Repository configuration should preserve the durable choices collaborators must
share: the canonical provider, its exact target, and the team's semantic
mappings. The active command path is an execution detail of one session.
Persisting it would make repository state depend on whichever client happened
to be available when setup ran.

Managing Issues applies that separation directly. Its validator accepts only
`version`, `provider`, `target`, five metadata mapping families, the GitHub
Project that holds statuses when a config maps them, and two optional team
choices: a default assignee and whether a project is required.
There is no transport or integration-posture field
(`skills/managing-issues/scripts/config_check.py`). The Linear starter
config records a workspace, team, canonical priority names, estimates, labels,
and status vocabulary without selecting MCP or Orca
(`skills/managing-issues/assets/config-template-linear.json`). The provider
reference selects a transport at runtime instead: an explicit operator choice
wins, otherwise authenticated Linear MCP is preferred and Orca is used when MCP
is unavailable (`skills/managing-issues/references/linear.md`, “Select one
session transport”).

## Guidance

### Persist meaning, not mechanics

Store the operator's canonical provider and exact target and the metadata
vocabulary issue authors choose from. Do not store an IDE, CLI binary, MCP
server, skill name, or transport preference. The validator normalizes version,
provider, target, mappings, the status Project, and the optional assignee and
project settings as the complete durable configuration
(`skills/managing-issues/scripts/config_check.py`).

### Choose one transport per session

Honor an explicit request for MCP or Orca. Without one, select available
authenticated MCP; use Orca only when MCP is unavailable. If selected MCP lacks
a required operation, stop instead of falling through to Orca. Once selected,
do not switch after a failed, indeterminate, or partially applied effect. A
transport change starts a new proposal with a fresh read, preview, and approval
(`skills/managing-issues/references/linear.md`, “Select one session transport”).

### Translate canonical values at the command boundary

Keep values such as `high` semantic in repository configuration. When a runtime
schema requires a provider-specific type, translate immediately before
constructing the call. The current Linear MCP mapping is `none` to `0`,
`urgent` to `1`, `high` to `2`, `medium` to `3`, and `low` to `4`; if the
active schema does not document the conversion, stop rather than guess
(`skills/managing-issues/references/linear.md`, “Authenticate, resolve, and
discover”). The validator reinforces this boundary by accepting canonical
Linear priority names and rejecting other representations
(`skills/managing-issues/scripts/config_check.py`).

### Gate setup on the first mutation

Missing or incompatible configuration does not block a read or draft. Before
the first tracker mutation, interactive setup resolves provider, exact target,
and metadata mappings, then resumes the pending request after
setup completes (`skills/managing-issues/SKILL.md`, "2. Resolve the tracker and
current facts"). Setup does not ask about or record any integration posture.

Show starter recommendations beside discovered provider alternatives. For each
mapping family (except Linear priority, which maps each priority name to
itself), let the operator accept the recommendations, map selected
existing values, or define custom representations. Existing tracker metadata
is evidence, not an automatic preference. General-label mappings may be empty.
Every other family keeps fixed names so issue state remains intelligible
across repositories: an issue's standing is either one of seven statuses or a
readiness of `needs-discovery`, `needs-planning`, or `ready`, priority and estimate have the names derivation looks up, and scores
have the four leverage factors
(`skills/managing-issues/references/setup.md`;
`skills/managing-issues/scripts/config_check.py`).

### Keep effect approvals separate

If chosen labels are missing, preview and approve their provider-side creation
as one metadata batch and verify them first. Preview the repository config as a
separate setup batch. Then reread current tracker state and request separate
approval for the original issue mutation
(`skills/managing-issues/references/setup.md`). Setup approval never doubles as
issue-write approval.

The configured provider stays canonical, and Managing Issues writes only that
canonical record. A request that starts from another tracker is resolvable only
through one exact provider-native link to the canonical issue; an absent or
ambiguous link requires the exact canonical issue or stops the operation. The
repository stores no sidecar identity map (`skills/managing-issues/SKILL.md`,
"2. Resolve the tracker and current facts").

For lifecycle changes, include every effect the canonical provider reports.
Unreported external effects are not observable and never block the operation.

## Why This Matters

Transport-neutral configuration is simpler and more portable. The same
repository configuration works when one collaborator uses connected Linear MCP
and another uses Orca, without config churn or disagreement about which client
is canonical. Command details remain governed by the active runtime schema or
installed version-matched guide, where they can stay current
(`skills/managing-issues/SKILL.md`, "2. Resolve the tracker and current facts").

Canonical semantic values also prevent provider representations from leaking
into issue analysis. A person can reason about `high`; the adapter can turn it
into numeric `2` only when the selected MCP schema requires that representation.
Mutation-gated setup removes unnecessary ceremony from read-only work while
still establishing durable shared conventions before repository or tracker
state changes.

## When to Apply

- A repository supports more than one authenticated client for the same
  tracker.
- Provider APIs encode a shared concept with different runtime types.
- Collaborators need durable target and metadata conventions, but not a
  mandated IDE or command surface.
- First-use setup may create provider metadata or repository files before the
  requested mutation.
- Cross-tracker requests need one exact native route to the canonical issue.

Do not add repository configuration for ephemeral client availability,
authentication state, retry state, or orchestration. Keep durable state in the
canonical tracker and the small repository config; exclude approval ledgers,
retry queues, graph files, and agent-only state.

## Examples

### Linear priority through MCP

The repository config says provider `linear`, identifies workspace and team,
and maps semantic priority `high` to `high`
(`skills/managing-issues/assets/config-template-linear.json`). The operator
does not select a transport, authenticated MCP exposes every required
operation, and its update schema requires an integer. Select MCP for this
session, preview numeric priority `2`, and send `2`; do not persist `mcp` or `2`
in the repository config
(`skills/managing-issues/references/linear.md`, “Select one session transport”
and “Authenticate, resolve, and discover”).

### Explicit Orca choice

The same repository configuration is present, but the operator explicitly asks
for Orca. Select Orca, load the installed version-matched `orca-linear` guide
before constructing commands, and use the priority representation documented
by that guide (`skills/managing-issues/references/linear.md`, "Resolve the Orca
commands"). Do not rewrite the config to record `orca`.

### First create in an unconfigured repository

Pause before the tracker mutation, ask the operator to choose provider, exact
target, and starter, existing, or custom metadata
mappings (`skills/managing-issues/references/setup.md`). If selected labels are missing, approve and read back their creation
first; next approve the exact config file; finally reread the tracker and preview
the issue create for its own approval. A read in that same repository skips setup
because it creates no durable shared choice.

### Cross-tracker request

The repository config selects Linear as canonical. A request begins from a
related GitHub issue. Resolve the Linear issue only through one exact native link
exposed by the provider, then preview and write the Linear issue alone. Linear's
[GitHub integration documentation](https://linear.app/docs/github) describes
the native link.
If the native link is absent or ambiguous, request the exact Linear issue
instead of searching by title or creating a repository mapping.

### Failed MCP create with Orca available

If an approved MCP create returns no confirmable identity while Orca is
installed, report the create as indeterminate and stop later effects. Do not
fall through to Orca. Using Orca requires a fresh canonical read, complete
preview, and new approval because transport selection is part of the executable
proposal (`skills/managing-issues/references/linear.md`, “Select one session
transport” and “Creates, surgical updates, and lifecycle”).

## Related

- [Keep issue bodies centered on Problem, Scope, and Verification](../best-practices/keep-issue-bodies-centered-on-problem-scope-and-verification.md)
- [Linear GitHub integration](https://linear.app/docs/github)
- [GitHub issue #66](https://github.com/jrgilbertson/the-rookery/issues/66)
