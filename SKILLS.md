# Skills

This guide covers skill authoring, package conventions and portability. It
follows the [Agent Skills standard](https://agentskills.io) and names the
repository's choice where vendor guidance differs. [EVALS.md](EVALS.md)
covers behavioral evaluation and evidence.

## Tools

| Tool | What it does | When |
| --- | --- | --- |
| `anthropic-skills:skill-creator` (Claude Code) | Drafts a package, runs test requests with and without it, compares two versions blind, and tunes the description | Creating or substantially revising a skill |
| [`checking-skill-portability`](skills/checking-skill-portability/SKILL.md) | Validates the package against the standard and finds anything tied to one harness or one machine | Every change, before it ships |
| `/doctor prompt-audit` (Claude Code) | Reads instruction files, skills, and agents for patterns written for older models, dead references, and contradictions | When a model changes |
| `/skill-doctor` (Claude Code) | Reports each skill's listing cost and use | When a model changes, or when pruning |

`/skill-doctor` needs Claude Code's feature flags, which
`DISABLE_TELEMETRY=1` turns off. Its use counts include skills that were only
loaded, and they miss skills run through a CLI, so read "never used" as a lead
to check. The `/claude-api` commands `build-eval`, `hillclimb`, and
`cost-optimize` target apps that call the Claude API, not skill packages.

## Creating a skill

First check whether an installed skill, a plugin or the model already does the
job. Use the [authoring comparison](EVALS.md#from-authoring-requests-and-real-use-traces-to-cases)
to identify the gap. Draft the smallest `SKILL.md` that closes it.

- **Claude Code:** `anthropic-skills:skill-creator`, which claude.ai syncs and
  keeps current. The copy in `anthropics/skills` on GitHub is older, so do not
  install it with `npx skills add`.
- **Codex (if used instead):** the built-in `skill-creator`, which updates with
  `codex-cli`. Its starter adds `agents/openai.yaml`; keep that file out of the
  canonical package as the package format below requires.

Tune the description with requests that should trigger the skill and near
misses that should not. Run the [portability check](skills/checking-skill-portability/SKILL.md#run-the-specification-validator),
including its pinned `skills-ref` validator, and include one realistic request
for each supported harness in the approved comparison.

## Package format

A skill is a directory that holds a `SKILL.md` file and, optionally,
`scripts/`, `references/`, and `assets/`. `SKILL.md` starts with YAML
frontmatter and continues with a Markdown body.

| Field | Required | Rule |
| --- | --- | --- |
| `name` | Yes | 1–64 lowercase letters, digits, and hyphens; no leading, trailing, or doubled hyphen; equals the directory name |
| `description` | Yes | 1–1024 characters; see the [description field](https://agentskills.io/specification#description-field) |
| `license` | No | Text |
| `compatibility` | No | At most 500 characters; real environment requirements only |
| `metadata` | No | Map of string keys to string values |
| `allowed-tools` | No | Experimental; support varies by harness. This repository rejects it: `CANONICAL_FIELDS` in `scripts/checks/skill_packages.rb` omits it |

Keep the body at or under 500 lines, with about 5,000 tokens as a target.
Keep file references one level deep from `SKILL.md`, and make every
referenced file resolve inside the skill directory. Harness files such as
Codex's `agents/openai.yaml` stay out of the canonical package unless the
skill needs a capability only that harness provides. A host repository may
allow fewer fields than this table.

**Conflict: `compatibility`.** The standard and Anthropic's skill-creator
validator accept the field. Claude Code accepts it but does not act on it. The
Codex system skill-creator validator rejects it. The standard wins, so expect
Codex's validator to flag the field.

## Descriptions and triggering

When a request loads the wrong skill, check the revised description against
that request and a near miss.

## Improving from real use

Follow the [trace-to-case workflow](EVALS.md#from-authoring-requests-and-real-use-traces-to-cases).

### Evidence integrity

Use the [Eval Record contract](EVALS.md#eval-records-labels-and-recapture).

## Skill Evals

See [EVALS.md](EVALS.md) for when to run a Skill Eval and how to judge it.

## When a model changes

When a new model becomes the default in any supported harness (Claude Code,
Codex, or Antigravity):

1. Read the vendor's guide for the model, such as Anthropic's
   [migration guide](https://platform.claude.com/docs/en/about-claude/models/migration-guide)
   or OpenAI's [latest-model guide](https://developers.openai.com/api/docs/guides/latest-model).
2. Before editing a skill, select affected cases using the
   [recapture rule](EVALS.md#8-recapture-for-changed-inputs). Use the
   previous model's run as the baseline for the new model.
3. Run `/doctor prompt-audit` in Claude Code. Codex and Antigravity have no
   equivalent, so review the corpus against that vendor's guide by hand.
4. Run `/skill-doctor` to see what the always-loaded skill listing costs.
5. Fix one kind of problem at a time and check the affected behavior.
   Tuning specific to one model or vendor belongs in that harness's global
   instructions, not in a portable skill.
6. Run `checking-skill-portability` on each changed skill, and record what
   changed in the changelog.

If skills stall, halt early, or skip steps after an upgrade and the cause is
unclear, Compound Engineering's `ce-retune` runs a measured retune. It needs a
run archive and many paid runs, so it needs approval like any batch run.

## Repository checks

Run `lefthook run pre-push --force` before shipping. The `pre-push` gate in
[`lefthook.yml`](lefthook.yml) runs five parallel checks:

- `catalog` (`scripts/checks/catalog.sh`): validates package structure,
  frontmatter rules, and `README.md` catalog membership.
- `repository-integrity` (`scripts/checks/lint.sh`): checks path safety,
  repository text/JSON/links (`scripts/checks/repository.py`), shell/Python/Ruby/YAML
  syntax, and GitHub Actions workflows (`actionlint`).
- `current-tree-secrets`: scans the working tree with `gitleaks`.
- `fixtures` (`scripts/checks/fixtures.sh`): verifies the explicit runner roster
  and executes the deterministic offline runners:
  - `tests/changelog/fixtures/run-changelog-checks.py`
  - `tests/evals/fixtures/run-eval-checks.py`
  - `tests/managing-issues/fixtures/run-config-checks.py`
  - `tests/managing-obsidian-tasks/fixtures/run-asset-checks.py`
  - `tests/repository-integrity/check_catalog.py`
  - `tests/repository-integrity/check_machine_setup.py`
  - `tests/repository-integrity/check_repository.py`
  - `tests/reviewing-prs/fixtures/run-template-checks.py`
  - `tests/routing/fixtures/run-routing-checks.py`
- `global-agents-freshness` (`scripts/sync-global-agents.sh --check`): confirms
  `GLOBAL-AGENTS.md` matches the maintainer's local global guidance when
  `rookery.globalAgentsSource` is configured (no-op when unset).

See [TESTING.md](TESTING.md) and [tests/README.md](tests/README.md) for full
check details and fixture boundaries.

## Retiring a skill

Retire a skill in one pull request. Remove its package, its dedicated tests,
and its Skill Eval in `evals/<skill>/`, record the removal in the changelog,
and mark each `docs/solutions/` learning about it as historical, naming what
replaced it. In the same change, close or
re-scope its open issues so the tracker offers no work against a skill that no
longer exists. Afterward, uninstall the skill from each host where it was
installed, such as with `npx skills remove <name>`, so no agent keeps loading a
retired copy.
