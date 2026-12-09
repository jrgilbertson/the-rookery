#!/usr/bin/env bash
set -euo pipefail

repo_root=$(git rev-parse --show-toplevel)
cd "$repo_root"
export PYTHONDONTWRITEBYTECODE=1

# Git discovery is the roster; sorting fixes the order logs are replayed in.
discovered=()
while IFS= read -r -d '' task_runner; do
  # Git still lists unstaged deletions; retain symlinks for the safety check.
  if [[ -e "$task_runner" || -L "$task_runner" ]]; then
    discovered+=("$task_runner")
  fi
done < <(git ls-files --cached --others --exclude-standard -z -- \
  'tests/**/run-*.sh' 'tests/**/run-*.py' 'tests/**/check_*.py' | LC_ALL=C sort -zu)

# Bash before 4.4 treats "${discovered[@]}" as unbound when the array is empty.
if [[ ${#discovered[@]} -eq 0 ]]; then
  echo "fixtures: no runners discovered under tests/" >&2
  exit 1
fi

if ! python3 - "$repo_root" "${discovered[@]}" <<'PY'
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve(strict=True)
for raw_path in sys.argv[2:]:
    relative = Path(raw_path)
    candidate = root / relative
    if candidate.is_symlink():
        print(f"fixtures: symbolic-link runner is not allowed: {raw_path}", file=sys.stderr)
        raise SystemExit(1)
    if not candidate.exists():
        print(f"fixtures: missing runner {raw_path}", file=sys.stderr)
        raise SystemExit(1)
    try:
        candidate.relative_to(root)
    except ValueError:
        print(f"fixtures: runner path escapes the repository: {raw_path!r}", file=sys.stderr)
        raise SystemExit(1)
    current = root
    for component in relative.parts:
        current /= component
        if current.is_symlink():
            print(f"fixtures: symbolic-link runner is not allowed: {raw_path!r}", file=sys.stderr)
            raise SystemExit(1)
    try:
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(root)
    except (FileNotFoundError, OSError, ValueError):
        print(f"fixtures: runner resolves outside the repository or cannot be verified: {raw_path!r}", file=sys.stderr)
        raise SystemExit(1)
    if not resolved.is_file():
        print(f"fixtures: runner is not a regular file: {raw_path!r}", file=sys.stderr)
        raise SystemExit(1)
PY
then
  exit 1
fi

for runner in "${discovered[@]}"; do
  case "$runner" in
    *.sh | *.py) ;;
    *) echo "fixtures: unsupported runner $runner" >&2; exit 1 ;;
  esac
done

# Git exports repository-local variables to hooks. The fixture runners build
# disposable repositories, so let their Git commands resolve from each cwd.
while IFS= read -r variable; do
  unset "$variable"
done < <(git rev-parse --local-env-vars)

# Start every runner at once, each with its own log. If the gate is stopped
# early, stop the runners it started and remove their logs.
log_dir=$(mktemp -d "${TMPDIR:-/tmp}/rookery-fixtures.XXXXXX")
trap 'kill $(jobs -p) 2>/dev/null || true; rm -rf "$log_dir"' EXIT
pids=()
index=0
for runner in "${discovered[@]}"; do
  case "$runner" in
    *.sh) bash "$runner" >"$log_dir/$index.log" 2>&1 & ;;
    *.py) python3 "$runner" >"$log_dir/$index.log" 2>&1 & ;;
  esac
  pids+=("$!")
  index=$((index + 1))
done

# Wait in path order so output is the same however the runners finish. A
# counter, not an array, records failures so an all-pass run expands nothing.
failures=0
index=0
for runner in "${discovered[@]}"; do
  status=0
  wait "${pids[$index]}" || status=$?
  echo "fixtures: $runner"
  cat "$log_dir/$index.log"
  if [[ $status -ne 0 ]]; then
    echo "fixtures: $runner failed with exit status $status" >&2
    failures=$((failures + 1))
  fi
  index=$((index + 1))
done

if [[ $failures -ne 0 ]]; then
  echo "fixtures: $failures runner(s) failed" >&2
  exit 1
fi
