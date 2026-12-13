- `scripts/checks/catalog.sh` now fails if any regular `#!` script under
  `skills/<name>/scripts/` (including nested subdirectories) lacks its
  executable bit, while allowing executable `#!` scripts and non-executable
  non-shebang files.
