#!/usr/bin/env bash
set -euo pipefail

repo_root=$(git rev-parse --show-toplevel)
cd "$repo_root"

catalog_dirs=$(find skills -mindepth 1 -maxdepth 1 -type d -exec test -f '{}/SKILL.md' ';' -print | LC_ALL=C sort)
readme_links=$(sed -n 's|^- \[.*\](\(skills/[^/]*/SKILL\.md\)).*$|\1|p' README.md | sed 's|/SKILL\.md$||' | LC_ALL=C sort)

if [[ -z "$catalog_dirs" ]]; then
  echo "catalog: no skill packages found" >&2
  exit 1
fi

if ! command -v ruby >/dev/null 2>&1; then
  echo "catalog: required tool 'ruby' is not installed" >&2
  exit 1
fi

if ! diff -u <(printf '%s\n' "$catalog_dirs") <(printf '%s\n' "$readme_links"); then
  echo "catalog: README skill list does not match skills/" >&2
  exit 1
fi

while IFS= read -r skill_dir; do
  skill_path="$skill_dir/SKILL.md"
  if [[ -L "$skill_path" ]]; then
    echo "$skill_path: must not be a symlink" >&2
    exit 1
  fi

  ruby scripts/checks/skill_packages.rb "$skill_dir"

  if [[ -d "$skill_dir/scripts" && ! -L "$skill_dir/scripts" ]]; then
    non_exec_found=0
    while IFS= read -r -d '' script_path; do
      if [[ -x "$script_path" ]]; then
        continue
      fi
      first_two_bytes=$(LC_ALL=C od -An -tx1 -N2 -- "$script_path")
      first_two_bytes=${first_two_bytes//[[:space:]]/}
      if [[ "$first_two_bytes" == "2321" ]]; then
        echo "$script_path: shebang script must be executable" >&2
        non_exec_found=1
      fi
    done < <(find "$skill_dir/scripts" -type f -print0)
    if [[ "$non_exec_found" -ne 0 ]]; then
      exit 1
    fi
  fi
done <<< "$catalog_dirs"

echo "catalog: ${catalog_dirs//$'\n'/, }"
