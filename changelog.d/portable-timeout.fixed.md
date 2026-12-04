- `personal-chief-of-staff` now names a portable 30-second limit for Obsidian
  calls (`timeout`, `gtimeout`, or a `perl` alarm), and `scripts/evals/run.sh`
  finds Homebrew's unlinked `coreutils` `timeout`, so neither fails on macOS
  when `timeout` is not on `PATH`.
