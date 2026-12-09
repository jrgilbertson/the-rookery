# Repository tests

This directory holds deterministic tests of shipped skill helpers and the
repository checks. Report native host behavior separately from repository
checks.

Run the complete repository gate configured in [`lefthook.yml`](../lefthook.yml):

```bash
lefthook run pre-push --force
```

## Pre-push gate checks (`lefthook.yml`)

The `pre-push` group runs five checks in parallel (`no_auto_install: true`, so
running the gate grades the tree without installing Git hooks):

- **`catalog`** ([`scripts/checks/catalog.sh`](../scripts/checks/catalog.sh)):
  checks that every `skills/<name>/SKILL.md` directory matches the skill list
  in [`README.md`](../README.md), rejects symlinks on `SKILL.md`, and runs
  [`scripts/checks/skill_packages.rb`](../scripts/checks/skill_packages.rb) to
  validate frontmatter fields, kebab-case naming, length limits, and the
  500-line body cap. Each passing package prints its body line count, such as
  `skill-package: skills/<name> (<N>/500 body lines)`.
- **`repository-integrity`** ([`scripts/checks/lint.sh`](../scripts/checks/lint.sh)):
  validates path containment and rejects symlinks outside the allowed root
  `CONCEPTS.md -> GLOSSARY.md` compatibility symlink, runs
  [`scripts/checks/repository.py`](../scripts/checks/repository.py), and checks
  shell scripts (`shellcheck` and `bash -n`), Python scripts (`python3 -m
  py_compile`), Ruby files (`ruby -c`), YAML files, including Obsidian `.base`
  files (`ruby` `YAML.parse_file`), and GitHub Actions workflows (`actionlint`).
- **`current-tree-secrets`**: runs `gitleaks dir --redact --no-banner
  --no-color .` to scan the working tree for secrets.
- **`fixtures`** ([`scripts/checks/fixtures.sh`](../scripts/checks/fixtures.sh)):
  confirms its explicit runner roster matches every discovered
  `tests/**/run-*.sh`, `tests/**/run-*.py`, and `tests/**/check_*.py` regular
  file inside the repository (rejecting symlinks and escaping paths), unsets
  Git hook-local environment variables, and runs the offline runners
  listed below.
- **`global-agents-freshness`**
  ([`scripts/sync-global-agents.sh`](../scripts/sync-global-agents.sh)
  `--check`): when a maintainer opts in via `git config
  rookery.globalAgentsSource`, fails if `GLOBAL-AGENTS.md` (on `origin/main`,
  or `HEAD` on a branch that edits it) drifts from the local source file; exits
  `0` when unconfigured (contributors and CI).

## Repository text, JSON, and link checks (`scripts/checks/repository.py`)

Invoked by `repository-integrity`, [`scripts/checks/repository.py`](../scripts/checks/repository.py)
enforces:

- **No tracked transient artifacts:** rejects tracked files under `plans/`,
  `docs/plans/`, `docs/brainstorms/`, `docs/ideation/`,
  `docs/dogfood-reports/`, `docs/reports/`, `docs/pulse-reports/`, `outputs/`,
  and `tmp/`.
- **Mirrored rules and contracts:** requires the `## Rank by leverage` section
  in [`GLOBAL-AGENTS.md`](../GLOBAL-AGENTS.md) and
  [`skills/managing-issues/references/prioritization.md`](../skills/managing-issues/references/prioritization.md)
  to match [`PRIORITIZATION.md`](../PRIORITIZATION.md); requires
  [`skills/reviewing-prs/references/review-contract.md`](../skills/reviewing-prs/references/review-contract.md)
  and [`skills/repo-captain/references/review-contract.md`](../skills/repo-captain/references/review-contract.md)
  to stay byte-identical and keep the exact factor lines from
  `PRIORITIZATION.md`.
- **Safe paths and text hygiene:** enforces path containment and allows only
  the root `CONCEPTS.md -> GLOSSARY.md` symlink; verifies UTF-8 on text files,
  final newlines, and no trailing whitespace.
- **No local home-directory paths:** rejects concrete local home-directory
  paths while allowing exact, file-scoped portable setup examples listed in
  `HOME_PATH_EXAMPLES`, and fails closed if any `HOME_PATH_EXAMPLES` file key
  or example path goes stale. `HOME_PATH_DIRECTORY_EXAMPLES` allows exact
  paths in every Markdown file directly inside a directory, so any
  `automations/*.md` prompt may name the shared run-history path without a
  checker edit; each listed path must appear in at least one of those files
  (context-dependent privacy review is still necessary).
- **Strict JSON and relative Markdown links:** parses `.json` files rejecting
  non-standard JSON constants (`NaN`, `Infinity`), verifies relative Markdown
  links exist inside the repository, and enforces intra-skill link containment
  so links under `skills/<name>/` never leave that skill package.

## Fixture runners (`scripts/checks/fixtures.sh`)

- [`tests/changelog/fixtures/run-changelog-checks.py`](changelog/fixtures/run-changelog-checks.py):
  validates live [`changelog.d/`](../changelog.d/README.md) fragments and
  exercises [`scripts/changelog-rollup.py`](../scripts/changelog-rollup.py)
  against synthetic fragments in disposable directories.
- [`tests/evals/fixtures/run-eval-checks.py`](evals/fixtures/run-eval-checks.py)
  ([Skill Eval conformance checks](evals/README.md)): stages each suite through the
  shared harness, replays saved outputs, verifies scrubbed record export and
  tests mutations to the launcher, assertions and fixtures.
- [`tests/managing-issues/fixtures/run-config-checks.py`](managing-issues/fixtures/run-config-checks.py)
  ([Managing Issues checks](managing-issues/README.md)): runs the shipped
  configuration validator (`skills/managing-issues/scripts/config_check.py`)
  against fixture configs, starter templates, and this repository's own config,
  and checks the lookup tables in `references/prioritization.md`.
- [`tests/managing-obsidian-tasks/fixtures/run-asset-checks.py`](managing-obsidian-tasks/fixtures/run-asset-checks.py):
  checks the structure of the shipped `managing-obsidian-tasks` assets: the
  Base's views, the task template's properties, and the structure note. It
  then breaks temporary copies of the assets one way at a time and confirms
  each check reports the break.
- [`tests/repo-captain/fixtures/run-default-branch-tests.py`](repo-captain/fixtures/run-default-branch-tests.py):
  runs the shipped `skills/repo-captain/scripts/default-branch.py` with a
  read-only `gh` stub first on `PATH`. It covers the tip check and the red-main
  lock (a green or still-running tip, the repair, heads off the red tip, still
  failing, or not the judged head, and a check run and status sharing a name),
  closing evidence (merged into the default branch or a stack parent, open,
  unknown, an uppercase SHA), fail-closed reads, refused arguments, and the
  script's read-only source.
- [`tests/repo-captain/fixtures/run-migration-rename-tests.py`](repo-captain/fixtures/run-migration-rename-tests.py):
  runs the shipped `skills/repo-captain/scripts/migration-rename.py` against
  throwaway Git repositories with no global configuration. It covers a pure
  migration rename, companion lines that swap only the version, whole-token
  version matching, versions that read as ordinary numbers, clean rebases
  onto a newer default branch, appends that conflict with the default branch
  (also under a `merge=union` attribute), dropped default-branch edits, an
  added line moved to another place, a hand-resolved edit to a line the
  default branch also changed, committed conflict markers, a changed
  submodule pointer under ignoring configuration, renaming a default-branch
  migration, mode and binary changes, moves outside the migration
  directory, unreadable heads and default branches, shell text in paths kept
  as data, and the script's stdlib-only, shell-free source.
- [`tests/repo-captain/fixtures/run-pr-check-tests.py`](repo-captain/fixtures/run-pr-check-tests.py):
  runs the shipped `skills/repo-captain/scripts/pr-check.py` with a read-only
  `gh` stub first on `PATH`. It covers snapshot changes, ignored noise,
  untrusted text kept out of written files, and the fail-closed error wake. It
  also checks the script's source for a single read-only query and runs the
  wake-loop launch snippet from `references/wake-timer.md` with `orca`,
  `sleep`, and `date` stubs.
- [`tests/repository-integrity/check_catalog.py`](repository-integrity/check_catalog.py):
  verifies `catalog.sh` and `skill_packages.rb` reject malformed skill packages
  and catalog mismatches, report each passing package's body line count, and
  accept a 500-line body while rejecting 501 lines.
- [`tests/repository-integrity/check_machine_setup.py`](repository-integrity/check_machine_setup.py)
  runs `scripts/check-machine-setup.py` against offline Codex MCP configurations.
- [`tests/repository-integrity/check_repository.py`](repository-integrity/check_repository.py):
  exercises failure paths in `repository.py`, `lint.sh`, `fixtures.sh`, and
  `sync-global-agents.sh` (malformed content, tracked transient artifacts,
  unsafe paths, disallowed symlinks, skill-package link escapes, stale
  `HOME_PATH_EXAMPLES`, and directory-scoped home-path examples that reach
  outside their directory or go unused).
- [`tests/reviewing-prs/fixtures/run-script-checks.py`](reviewing-prs/fixtures/run-script-checks.py):
  exercises the [Review Round scripts](reviewing-prs/README.md) against synthetic
  GitHub responses, reviewed diffs, reader blocks and verdicts. Each run uses
  temporary audit state and records writes in a local stub.
- [`tests/reviewing-prs/fixtures/run-template-checks.py`](reviewing-prs/fixtures/run-template-checks.py)
  ([Reviewing PRs checks](reviewing-prs/README.md)): exercises the review page
  template, CSP/nonce checks, DOM rendering, and saved-verdict behavior in
  Node.js against synthetic round data.
- [`tests/routing/fixtures/run-routing-checks.py`](routing/fixtures/run-routing-checks.py):
  runs [`scripts/routing/evidence.py`](../scripts/routing/evidence.py) as a
  subprocess against synthetic benchmark data.

## Boundaries

This directory owns deterministic fixture checks. [EVALS.md](../EVALS.md)
covers behavioral evaluation and its records.

Each fixture runner creates disposable state and requires no model calls.
Retain synthetic fixture inputs that these tests consume. Add a runner to the
explicit roster in `scripts/checks/fixtures.sh` when adding a deterministic
helper test; discovery checks that the roster is complete. Fixtures in this
public repository must be synthetic and safe to publish. Keep real-use traces,
private session logs, and generated review pages outside the repository.
