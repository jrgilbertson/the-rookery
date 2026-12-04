#!/usr/bin/env bash
# Run one Eval Case on one arm with the existing Claude Code subscription login.
# This calls a paid model: get the skill owner's approval first.
set -euo pipefail
umask 077

work=$(cd -- "${1:?Pass the directory printed by prepare.sh}" && pwd -P)
case "${2:?Pass an arm}" in
  claude-skill) arms='^Claude with skill$' ;;
  claude-baseline) arms='^Claude baseline$' ;;
  *) echo 'Choose claude-skill or claude-baseline.' >&2; exit 2 ;;
esac
case_id=${3:?Pass an Eval Case ID}
if [[ $# != 3 || ! $case_id =~ ^[a-z0-9][a-z0-9-]*$ || ! -f "$work/cases/$case_id/prompt.md" ]]; then
  echo "Unknown Eval Case: $case_id" >&2
  exit 2
fi

tools=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
digest=$(python3 -I "$tools/record.py" hash "$work")
suite=$(node -e '
  const manifest = require(process.argv[1]);
  if (manifest.caseSetSha256 !== process.argv[3]) {
    console.error("Staged inputs differ from the prepared case-set digest. Prepare a new run.");
    process.exit(2);
  }
  if (!manifest.cases.includes(process.argv[2]) || !/^[a-z0-9][a-z0-9-]*$/.test(manifest.suite)) process.exit(2);
  process.stdout.write(manifest.suite);
' "$work/manifest.json" "$case_id" "$digest")
run_home="$work/home"
claude_home="$work/claude-home"
mkdir -p "$run_home" "$claude_home"

# Keep Promptfoo and Claude Code state out of the operator's real home while
# preserving signed-in Claude Code subscription auth on macOS and Linux:
# - File-backed credentials (Linux or custom CLAUDE_CONFIG_DIR): link only
#   .credentials.json into the temporary CLAUDE_CONFIG_DIR.
# - macOS Keychain: link only $HOME/Library/Keychains into the temporary HOME
#   and pin CLAUDE_SECURESTORAGE_CONFIG_DIR to the operator's original
#   CLAUDE_CONFIG_DIR (empty string when unset) so Keychain lookup resolves the
#   signed-in account without exposing the rest of $HOME.
real_claude_dir="${CLAUDE_CONFIG_DIR:-${HOME:+$HOME/.claude}}"
if [[ -n "$real_claude_dir" && "$real_claude_dir" != "$claude_home" && -r "$real_claude_dir/.credentials.json" ]]; then
  ln -sf "$real_claude_dir/.credentials.json" "$claude_home/.credentials.json"
fi
if [[ "$(uname -s)" == "Darwin" && -n "${HOME:-}" && "$HOME" != "$run_home" && -d "$HOME/Library/Keychains" ]]; then
  mkdir -p "$run_home/Library"
  if [[ -L "$run_home/Library/Keychains" ]]; then
    rm -f "$run_home/Library/Keychains"
  fi
  if [[ ! -e "$run_home/Library/Keychains" ]]; then
    ln -s "$HOME/Library/Keychains" "$run_home/Library/Keychains"
  fi
fi
secure_storage_dir="${CLAUDE_SECURESTORAGE_CONFIG_DIR-${CLAUDE_CONFIG_DIR:-}}"

node_dir=$(dirname -- "$(command -v node)")
cmd=(./node_modules/.bin/promptfoo eval -c promptfooconfig.cjs
  --no-cache --no-share --max-concurrency 1 --no-table
  --filter-providers "$arms"
  --output "$work/results-$case_id-$2.json")
timeout_bin=$(command -v timeout || command -v gtimeout) || {
  # Homebrew can install coreutils without linking it onto PATH.
  timeout_bin=
  for candidate in /opt/homebrew/opt/coreutils/libexec/gnubin/timeout \
    /usr/local/opt/coreutils/libexec/gnubin/timeout; do
    if [[ -x "$candidate" ]]; then
      timeout_bin=$candidate
      break
    fi
  done
  [[ -n "$timeout_bin" ]] || {
    echo 'Install timeout (GNU coreutils) before running a case.' >&2
    exit 2
  }
}
cmd=("$timeout_bin" 360 "${cmd[@]}")

cd "$work"
env -i PATH="$node_dir:/usr/bin:/bin" HOME="$run_home" USER="${USER:-}" \
  TMPDIR="${TMPDIR:-/tmp}" \
  CLAUDE_CONFIG_DIR="$claude_home" \
  CLAUDE_SECURESTORAGE_CONFIG_DIR="$secure_storage_dir" \
  ROOKERY_EVAL_SUITE="$suite" \
  ROOKERY_EVAL_CASE="$case_id" \
  PROMPTFOO_DISABLE_TELEMETRY=1 \
  PROMPTFOO_EVAL_TIMEOUT_MS=300000 \
  CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 \
  CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 \
  "${cmd[@]}"
