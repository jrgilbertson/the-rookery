#!/usr/bin/env bash
# Build one run directory for the personal-chief-of-staff Skill Eval: a
# workspace per case and arm, the skill staged into each with-skill workspace
# at a Git revision (default HEAD) together with any specialist skills the
# case lists in cases/<id>/staged-skills, and Promptfoo installed from
# package-lock.json via npm ci. Prints the directory.
set -euo pipefail
umask 077

skill_name='personal-chief-of-staff'

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
repo=$(git -C "$here" rev-parse --show-toplevel)
revision=$(git -C "$repo" rev-parse --verify "${1:-HEAD}^{commit}")

# Every skill any case stages, checked before anything is extracted.
skills=("$skill_name")
for list in "$here"/cases/*/staged-skills; do
  [[ -f "$list" ]] || continue
  while IFS= read -r name || [[ -n "$name" ]]; do
    [[ -n "$name" ]] || continue
    if [[ ! "$name" =~ ^[a-z0-9][a-z0-9-]*$ ]]; then
      echo "Invalid skill name in $list: $name" >&2
      exit 2
    fi
    skills+=("$name")
  done < "$list"
done
archive_paths=()
for name in $(printf '%s\n' "${skills[@]}" | sort -u); do
  archive_paths+=("skills/$name")
done

work=$(mktemp -d "${TMPDIR:-/tmp}/rookery-${skill_name}.XXXXXXXX")
work=$(cd -- "$work" && pwd -P)
mkdir -p "$work/skills" "$work/home" "$work/claude-home"
git -C "$repo" archive "$revision" "${archive_paths[@]}" |
  tar -x --strip-components=1 -C "$work/skills"
for case_path in "$here"/cases/*/; do
  case_id=$(basename -- "$case_path")
  for arm in claude-skill claude-baseline; do
    mkdir -p "$work/workspaces/$case_id/$arm"
  done
  target="$work/workspaces/$case_id/claude-skill/.claude/skills"
  mkdir -p "$target"
  cp -R "$work/skills/$skill_name" "$target/"
  if [[ -f "$case_path/staged-skills" ]]; then
    while IFS= read -r name || [[ -n "$name" ]]; do
      [[ -n "$name" ]] || continue
      cp -R "$work/skills/$name" "$target/"
    done < "$case_path/staged-skills"
  fi
done
cp -R "$here/cases" "$here/package.json" "$here/package-lock.json" \
  "$here/promptfooconfig.cjs" "$here/checks.mjs" "$work/"
printf '%s\n' "$revision" > "$work/skill-revision.txt"
PROMPTFOO_DISABLE_TELEMETRY=1 npm --prefix "$work" ci --no-audit --no-fund >&2
printf '%s\n' "$work"
