- `GLOBAL-AGENTS.md` is now the canonical source of global agent guidance, edited
  by pull request and installed on each machine by
  `scripts/sync-global-agents.sh --install`. Running the script without a mode no
  longer copies a machine's local file into the repository; it prints usage. The
  pre-push `global-agents-freshness` check is gone, so an older local file no
  longer blocks a branch that edits the guidance. `--check` now compares the
  local file with `origin/main` on every branch and fails when
  `rookery.globalAgentsSource` is not set.
