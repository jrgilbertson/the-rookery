# Repository tests

This directory holds deterministic tests of shipped skill helpers and the
repository checks. Report native host behavior separately from repository
checks.

Run the complete repository gate configured in [`lefthook.yml`](../lefthook.yml):

```bash
lefthook run pre-push --force
```

## Pre-push gate checks (`lefthook.yml`)

The `pre-push` group runs four checks in parallel (`no_auto_install: true`, so
running the gate grades the tree without installing Git hooks):

- **`catalog`** ([`scripts/checks/catalog.sh`](../scripts/checks/catalog.sh)):
  checks that every `skills/<name>/SKILL.md` directory matches the skill list
  in [`README.md`](../README.md), rejects symlinks on `SKILL.md`, runs
  [`scripts/checks/skill_packages.rb`](../scripts/checks/skill_packages.rb) to
  validate frontmatter fields, kebab-case naming, length limits, and the
  500-line body cap, and requires every regular `#!` script under
  `skills/<name>/scripts/` (including nested directories) to have its
  executable bit set. Each passing package prints its body line count, such as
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
  discovers every tracked or untracked, non-ignored `tests/**/run-*.sh`,
  `tests/**/run-*.py`, and `tests/**/check_*.py` file and runs it; there is
  no roster to update. Before any runner starts, it fails if it finds no
  runners or any runner that is a symlink, sits under a symlinked directory,
  escapes the repository, or is not a regular file. It then unsets Git
  hook-local environment variables, starts the offline runners listed below
  in parallel, and prints each runner's `fixtures: <path>` header and log in
  sorted path order. It names every failed runner and exits 1 if any failed.

`lefthook.yml` also defines a `post-merge` command that runs
[`scripts/sync-global-agents.sh`](../scripts/sync-global-agents.sh) `--install`
on clones that ran `lefthook install` whenever a pull merges or fast-forwards
the current branch. It installs the canonical `GLOBAL-AGENTS.md` into the
machine's own guidance file, and does nothing unless
`rookery.globalAgentsSource` is set. A pull that only fetches does not run it,
so run `--install` by hand then.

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
  [`skills/repo-captain/references/review-contract.md`](../skills/repo-captain/references/review-contract.md)
  to keep the exact factor lines from `PRIORITIZATION.md`.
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
  links exist inside the repository, validates cross-file and same-file
  relative Markdown `#fragment` anchors against GitHub-style ATX heading slugs
  (including duplicate suffixes) and explicit HTML `id`/`name` anchors outside
  YAML frontmatter and fenced code blocks (while skipping frozen
  `ARCHIVED_EVAL_RECORDS` snapshots matched by path and SHA-256), and enforces
  intra-skill link containment so links under `skills/<name>/` never leave
  that skill package.

## Fixture runners (`scripts/checks/fixtures.sh`)

- [`tests/automations/fixtures/run-automation-prompt-checks.py`](automations/fixtures/run-automation-prompt-checks.py):
  the Captain handoff in `automations/README.md` and every scheduled audit
  prompt except the daily review answer waiting replies, then withdraw and
  repost an earlier run's still-open Loop cards, including on the early
  stops in the product pulse and the analytics gap audit.
- [`tests/changelog/fixtures/run-changelog-checks.py`](changelog/fixtures/run-changelog-checks.py):
  validates live [`changelog.d/`](../changelog.d/README.md) fragments and
  exercises [`scripts/changelog-rollup.py`](../scripts/changelog-rollup.py)
  against synthetic fragments in disposable directories.
- [`tests/evals/fixtures/run-eval-checks.py`](evals/fixtures/run-eval-checks.py)
  ([Skill Eval conformance checks](evals/README.md)): stages each suite through the
  shared harness, replays saved outputs, verifies scrubbed record export and
  tests mutations to the launcher, assertions and fixtures.
- [`tests/global-agents/fixtures/run-sync-tests.py`](global-agents/fixtures/run-sync-tests.py):
  runs the real `scripts/sync-global-agents.sh` in throwaway Git repositories
  with no global configuration and a temporary `HOME`. It covers:
  - the usage error when no mode is given
  - the tracked `GLOBAL-AGENTS.md` keeping the pointer line installs need
  - malformed block markers, and a pointer line (LF or CRLF) beside a block
  - `--check` changing nothing, comparing with `origin/main`'s copy on any
    branch, ignoring edits inside the block but not outside it, and failing when
    nothing is configured or published
  - `--install` restoring the local block, keeping the file's mode, accepting
    older copies main published, and installing `origin/main`'s copy from a
    feature branch
  - `--install` refusing unpublished local text, a save made while it runs, and
    a published copy that is missing or not a regular file
  - `--install` doing nothing when the key is unset or a branch has no
    `origin/main`
  - both modes refusing a file linked into any worktree of the repository
  - the real `post-merge` hook after `git pull`, and a real `git push` of a
    guidance edit from a machine whose local file is older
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
  read-only `gh` stub first on `PATH`. It covers the tip check (green, still
  running, red, and a failure beside a same-named pass), closing evidence
  (merged into the default branch or a stack parent, open, unknown, an
  uppercase SHA), fail-closed reads, refused arguments including the retired
  red-main subcommand, and the script's read-only source.
- [`tests/repo-captain/fixtures/run-host-load-tests.py`](repo-captain/fixtures/run-host-load-tests.py):
  loads the shipped `skills/repo-captain/scripts/host-load.py` with importlib
  and swaps its `os` for fixed load and CPU readings. It covers the gate's
  boundary (load at, just below, and well above the CPU count), the CPU count
  this process may use ahead of the whole host's, the fallback where the
  platform reports no affinity, unreadable load and CPU count starting
  anyway, refused arguments, and the script's read-only source. One case runs
  the script on the real host and checks only the shape of its answer.
- [`tests/repo-captain/fixtures/run-merge-gate-tests.py`](repo-captain/fixtures/run-merge-gate-tests.py):
  runs the shipped `skills/repo-captain/scripts/merge-gate.py` with a
  read-only `gh` stub first on `PATH`. For `check` it covers checks the base
  branch requires by ruleset or classic protection (passed, failed, still
  running, never reported, and a check run and status sharing a name),
  optional checks listed rather than denied, a base that requires nothing,
  conflicts and unknown mergeability, unresolved threads on a later page, a
  head that is not the judged head, the red-main lock and its repair, the
  column-0 ownership rule (quoted, indented, and bulleted lines, CRLF, forks,
  other authors, ambiguous lines, and shell text kept as data), verdict state,
  malformed verdict comments, and spent and base-change reporting. For
  `authority` it covers each branch of the review contract's merge-authority
  test with four-line and legacy receipts, other logins, and malformed
  comments. It also covers paged and fail-closed reads, a head that moves
  between pages, refused arguments, parity with `default-branch.py tip` on a
  red tip, and the script's read-only source.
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
  also checks the script's source for a single read-only query, and it runs
  the shipped `scripts/wake-loop.py` with `orca`, `sleep`, and `date` stubs:
  its wake target, status, start deduplication, stop and stand-down, the
  launched loop's wakes, signals and exit records. Paired `systemd-run` and
  `systemctl` stubs cover environment filtering, relative paths, asynchronous
  startup, timeout cleanup and fallback. They check whether the original loop
  survives or exits during a service probe or replacement. On Linux, it
  checks that start and stop find legacy relative paths with a missing or
  stale PID file and leave loops for other state directories alone.
  With working Linux transient systemd user services, it checks migration
  from a legacy `.scope` and proves the loop survives a
  `PR_SET_CHILD_SUBREAPER` teardown that kills a control orphan. After
  each test it stops any wake loop still running for the test's state folders
  and fails that test.
- [`tests/repository-integrity/check_catalog.py`](repository-integrity/check_catalog.py):
  verifies `catalog.sh` and `skill_packages.rb` reject malformed skill packages
  and catalog mismatches, report each passing package's body line count,
  accept a 500-line body while rejecting 501 lines, and reject non-executable
  regular `#!` scripts under `skills/<name>/scripts/` (top-level, nested, and
  multiple violations) while accepting executable `#!` scripts and
  non-executable non-shebang files.
- [`tests/repository-integrity/check_repository.py`](repository-integrity/check_repository.py):
  exercises failure paths in `repository.py`, `lint.sh`, and `fixtures.sh`
  (malformed content, tracked transient artifacts,
  unsafe paths, disallowed symlinks, broken relative Markdown `#fragment`
  anchors and frozen `ARCHIVED_EVAL_RECORDS` exemptions, skill-package link
  escapes, stale `HOME_PATH_EXAMPLES`, and directory-scoped home-path examples
  that reach outside their directory or go unused).
- [`tests/routing/fixtures/run-routing-checks.py`](routing/fixtures/run-routing-checks.py):
  runs [`scripts/routing/evidence.py`](../scripts/routing/evidence.py) as a
  subprocess against synthetic benchmark data, and checks that
  `skills/repo-captain/assets/recommendations.csv` matches
  `docs/routing/recommendations.csv` byte for byte.
- [`tests/sessions-audit/fixtures/run-sessions-audit-checks.py`](sessions-audit/fixtures/run-sessions-audit-checks.py):
  runs [`scripts/sessions-audit/audit_prep.py`](../scripts/sessions-audit/audit_prep.py)
  against synthetic run history and multi-harness transcript stores. It covers
  structured prior report host-window, drift-check, and unclipped unread
  summaries, one-line decision records, indented sub-bullet and non-bold
  decision parsing with unclipped search and dedicated reopen guards, batch
  Loop card UUID and keyword queries, multi-harness UTC window slicing, Linux
  and macOS Orca store discovery and journal cross-checks, in-place read-only
  SQLite access across WAL states, read-only directories, and locked
  databases, desktop Antigravity,
  Grok chat history with summary metadata, paired-host audit worker exclusion,
  Antigravity unread deduplication across stores, schema-safe inherited unread
  pre-window preservation, prepare truncation flags, symlinked directory
  traversal with cycle and dangling-link guards, parent/child friction parity,
  230-character friction clipping and dynamic backtick fences, closing
  messages of error-free sessions and their children, Loop answers read in each
  harness or only posted, listed, mentioned, replied to, or reopened, other
  tools' results that quote an answer, reasons a Loop card check is incomplete
  (including calls whose result is missing), Codex archives with no active
  sessions folder, when each card was last seen read or open, saved results read
  only from the session's own folder, unreadable links beside
  readable sessions, exclusion of the launcher's two opening texts,
  `drift` subcommand absence, harness-neutral, primary-only, trust-boundary,
  fallback, scratch-lifecycle, paired-host setup, run ID, Loop card, and disk
  space prompt checks on
  [`automations/sessions-audit.md`](../automations/sessions-audit.md),
  descriptor-confined owner-only `--out` writes, and static AST plus read-only
  directory runtime verification.

## Boundaries

This directory owns deterministic fixture checks. [EVALS.md](../EVALS.md)
covers behavioral evaluation and its records.

Each fixture runner creates disposable state and requires no model calls.
Retain synthetic fixture inputs that these tests consume. A new deterministic
helper test named to match `scripts/checks/fixtures.sh` discovery runs without
further registration. Runners run concurrently, so each must keep its state in
its own temporary directory. Fixtures in this
public repository must be synthetic and safe to publish. Keep real-use traces,
private session logs, and generated review pages outside the repository.
