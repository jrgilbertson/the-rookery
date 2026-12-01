#!/usr/bin/env bash
# Stage the current cases and the selected skill revision. Stdout is the run path.
set -euo pipefail
umask 077
export LC_ALL=C
tools=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
repo=$(git -C "$tools" rev-parse --show-toplevel)
suite=${1:-}
slug='^[a-z0-9][a-z0-9-]*$'
if [[ $# -gt 2 || ! $suite =~ $slug || ! -d "$repo/evals/$suite/cases" ]]; then
  echo 'Usage: prepare.sh <suite> [git-revision]' >&2
  exit 2
fi
src="$repo/evals/$suite"
revision=$(git -C "$repo" rev-parse --verify --end-of-options "${2:-HEAD}^{commit}")
temp=$(cd -- "${TMPDIR:-/tmp}" && pwd -P)
if [[ $temp == "$repo" || $temp == "$repo/"* ]]; then
  echo 'TMPDIR must be outside the repository' >&2
  exit 2
fi
work=$(mktemp -d "$temp/rookery-$suite.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
trap 'exit 1' HUP INT TERM
mkdir -p "$work/skills" "$work/home" "$work/claude-home"
cp "$repo/evals/"package{,-lock}.json "$tools/promptfooconfig.cjs" "$tools/checks.mjs" "$work/"
cp -R "$src/cases" "$work/"
for file in fixture.py fixtures suite-assertions.cjs suite-checks.mjs; do
  if [[ -e "$src/$file" ]]; then cp -R "$src/$file" "$work/"; fi
done
if [[ -e "$src/checks.mjs" ]]; then
  [[ ! -e "$work/suite-checks.mjs" ]]
  cp "$src/checks.mjs" "$work/suite-checks.mjs"
fi
for case_path in "$work"/cases/*; do
  case_id=${case_path##*/}
  [[ $case_id =~ $slug && -f "$case_path/prompt.md" && -f "$case_path/README.md" ]]
  names=("$suite")
  if [[ -f "$case_path/staged-skills" ]]; then
    while IFS= read -r name || [[ -n "$name" ]]; do
      [[ -z "$name" ]] || names+=("$name")
    done < "$case_path/staged-skills"
  fi
  for name in "${names[@]}"; do
    [[ $name =~ $slug ]]
    if [[ ! -d "$work/skills/$name" ]]; then
      git -C "$repo" archive "$revision" "skills/$name" | tar -x --strip-components=1 -C "$work/skills"
      [[ -f "$work/skills/$name/SKILL.md" ]]
    fi
  done

  workspace="$work/workspaces/$case_id"
  baseline="$workspace/claude-baseline"
  mkdir -p "$baseline"
  if [[ -f "$work/fixture.py" ]]; then
    args=("$baseline" "$case_id")
    if [[ $suite == managing-issues ]]; then args+=("$work/skills/$suite"); fi
    python3 -I "$work/fixture.py" "${args[@]}" >&2
  elif [[ -d "$case_path/workspace" ]]; then
    cp -R "$case_path/workspace/." "$baseline/"
  fi
  if [[ -n $(find "$baseline" \( -type l -o -name .claude -o -name .git \) -print) ]]; then
    echo "Unsafe workspace entry in $case_id" >&2
    exit 1
  fi
  cp -R "$baseline" "$workspace/claude-skill"
  target="$workspace/claude-skill/.claude/skills"
  mkdir -p "$target"
  for name in "${names[@]}"; do cp -R "$work/skills/$name" "$target/"; done
done
digest=$(python3 -I "$tools/record.py" hash "$work")
python3 -I - "$work" "$repo" "$suite" "$revision" "$digest" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

directory, repo, suite, revision, digest = sys.argv[1:]
work = Path(directory)
trees = {
    path.name: subprocess.check_output(
        ["git", "-C", repo, "rev-parse", f"{revision}:skills/{path.name}"], text=True
    ).strip()
    for path in sorted((work / "skills").iterdir())
}
manifest = dict(suite=suite, revision=revision, skillTrees=trees, caseSetSha256=digest,
                cases=sorted(path.name for path in (work / "cases").iterdir()))
(work / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
PY
(cd "$work" && PROMPTFOO_DISABLE_TELEMETRY=1 npm ci --no-audit --no-fund) >&2
trap - EXIT HUP INT TERM
printf '%s\n' "$work"
