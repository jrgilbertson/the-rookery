- Recorded macOS Promptfoo Skill Eval runs (`2026-11-28-promptfoo`) for
  `managing-issues`, `reviewing-prs`, and `repo-captain`, and updated the
  Promptfoo launchers (`prepare.sh`, `run.sh`, and `check-fixtures.mjs`) across
  `evals/_template/` and all four suites to preserve macOS Keychain
  subscription authentication via an isolated `Library/Keychains` symlink and
  canonicalize temporary run directories with `pwd -P`.
