#!/usr/bin/env bash
set -euo pipefail

repo_root=$(git rev-parse --show-toplevel)
cd "$repo_root"
export PYTHONDONTWRITEBYTECODE=1

# Sorting fixes the order logs are replayed in, and deduplicating runs a
# runner with merge-conflict stages once. Python sorts because macOS sort has no -z.
discovered=()
while IFS= read -r -d '' task_runner; do
  # Git still lists unstaged deletions; retain symlinks for the safety check.
  if [[ -e "$task_runner" || -L "$task_runner" ]]; then
    discovered+=("$task_runner")
  fi
done < <(git ls-files --cached --others --exclude-standard -z -- \
  'tests/**/run-*.sh' 'tests/**/run-*.py' 'tests/**/check_*.py' |
  python3 -c 'import sys; sys.stdout.buffer.write(b"".join(p + b"\0" for p in sorted(set(sys.stdin.buffer.read().split(b"\0")) - {b""})))')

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

# macOS sets TMPDIR with a trailing slash.
temporary_root=${TMPDIR:-/tmp}
log_dir=$(mktemp -d "${temporary_root%/}/rookery-fixtures.XXXXXX")
# Non-interactive Bash starts background jobs with SIGINT ignored, so an
# interrupted or failed gate stops the runners it started. Each runner leads its
# own process group, so the signal also reaches the processes the runner started.
clean_up() {
  local pid
  for pid in $(jobs -p); do
    kill -TERM -- "-$pid" "$pid" 2>/dev/null || true
  done
  rm -rf "$log_dir"
}
trap clean_up EXIT
pids=()
for index in "${!discovered[@]}"; do
  runner=${discovered[$index]}
  case "$runner" in
    *.sh) interpreter=bash ;;
    *) interpreter=python3 ;;
  esac
  python3 -c 'import os, sys; os.setpgid(0, 0); os.execvp(sys.argv[1], sys.argv[1:])' \
    "$interpreter" "$runner" >"$log_dir/$index.log" 2>&1 &
  pids+=("$!")
done

# A counter, not an array, records failures so an all-pass run expands nothing.
failures=0
for index in "${!discovered[@]}"; do
  runner=${discovered[$index]}
  status=0
  wait "${pids[$index]}" || status=$?
  echo "fixtures: $runner"
  cat "$log_dir/$index.log"
  if [[ $status -ne 0 ]]; then
    echo "fixtures: $runner failed with exit status $status" >&2
    failures=$((failures + 1))
  fi
done

if [[ $failures -ne 0 ]]; then
  echo "fixtures: $failures runner(s) failed" >&2
  exit 1
fi
