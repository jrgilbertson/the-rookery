#!/usr/bin/env bash
# Keep the published GLOBAL-AGENTS.md and each machine's own global guidance
# file in step, without Impeccable's machine-local instruction block.
#
# Impeccable's installer writes its own block, from the
# "<!-- impeccable start -->" line through the "<!-- impeccable end -->" line,
# into the local file on every machine and rewrites it often. The published
# copy carries one pointer line in its place, so Impeccable updates never
# change the copy or fail the freshness check.
#
# The local file must be a regular file outside this checkout (a symlink that
# leads into any worktree of this repository is refused). Opt in once per
# clone; the same key serves both directions:
#   git config rookery.globalAgentsSource ~/.codex/AGENTS.md
#
#   scripts/sync-global-agents.sh            publish: copy the local file, minus
#                                            the Impeccable block, into the repository
#   scripts/sync-global-agents.sh --check    fail when the copy on main, or on a
#                                            branch that edits it, differs from the
#                                            local file outside the Impeccable block
#   scripts/sync-global-agents.sh --install  pull: write main's copy into the local
#                                            file, keeping its own Impeccable block;
#                                            refuses local edits that were never
#                                            published. The lefthook post-merge hook
#                                            runs it after `git pull` once
#                                            `lefthook install` has been run.
#
# --check and --install do nothing when the key is unset (contributors and CI).
# When changing global guidance, edit the local file and ship the published
# copy as its own small PR right away, never inside other work.
set -euo pipefail

repo_root=$(git rev-parse --show-toplevel)
cd "$repo_root"
source_file=$(git config --path --get rookery.globalAgentsSource || true)

# -I keeps checkout files from shadowing standard modules.
sync_helper() {
  python3 -I - "$@" <<'PYTHON'
import difflib
import os
import stat
import subprocess
import sys
import tempfile

START = b"<!-- impeccable start -->"
END = b"<!-- impeccable end -->"
POINTER = (b"Each machine's Impeccable installer writes its own instruction block here; "
           b"see [MACHINE-SETUP.md](MACHINE-SETUP.md#impeccable).\n")
COPY = "GLOBAL-AGENTS.md"


def is_pointer(line):
    return line.rstrip(b"\r\n") == POINTER.rstrip(b"\n")


class Refusal(Exception):
    pass


def split(text, name):
    """Return (text with the block replaced by the pointer, the block or None)."""
    lines = text.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == START]
    ends = [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == END]
    if not starts and not ends:
        return text, None
    if len(starts) != 1 or len(ends) != 1 or ends[0] < starts[0]:
        raise Refusal(f"{name}: expected at most one '{START.decode()}' line followed by one "
                      f"'{END.decode()}' line; fix the Impeccable block markers first")
    first, last = starts[0], ends[0]
    if any(is_pointer(line) for line in lines[:first] + lines[last + 1:]):
        raise Refusal(f"{name} has the Impeccable pointer line and an Impeccable block; move the block, "
                      "from its start line through its end line, to where the pointer line is, replacing it")
    return b"".join(lines[:first]) + POINTER + b"".join(lines[last + 1:]), b"".join(lines[first:last + 1])


def git(*arguments, environment=None):
    return subprocess.run(["git", *arguments], capture_output=True, env=environment)


def published(ref):
    # A link or folder at the path would show its target or a listing, not guidance.
    entry = git("ls-tree", "--format=%(objectmode)", ref, "--", COPY)
    mode = entry.stdout.strip()
    if entry.returncode == 0 and mode and mode not in (b"100644", b"100755"):
        raise Refusal(f"{ref}:{COPY} is not a regular file, so nothing was compared or written")
    shown = git("show", f"{ref}:{COPY}")
    if shown.returncode != 0:
        raise Refusal(f"cannot read {ref}:{COPY}, so nothing was compared or written: "
                      f"{shown.stderr.decode(errors='replace').strip()}")
    return shown.stdout


def published_text(ref):
    return split(published(ref), f"{ref}:{COPY}")[0]


def published_before(ref, text):
    """Whether an older copy on ref, with any block replaced, equals text."""
    # First-parent history is what main published, merges that changed the copy included.
    listed = git("log", "--first-parent", "--format=%H", ref, "--", COPY)
    if listed.returncode != 0:
        raise Refusal(f"cannot list the published history of {COPY} on {ref}")
    commits = listed.stdout.decode().split()
    for commit in commits[1:]:
        try:
            if published_text(commit) == text:
                return True
        except Refusal:
            continue
    return False


def resolve_source(path):
    real = os.path.realpath(path)
    ours = git("rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()
    # Hooks export repository variables that would make Git answer for this
    # repository wherever it runs, so ask about the file's folder without them.
    local = git("rev-parse", "--local-env-vars").stdout.decode().split()
    environment = {key: value for key, value in os.environ.items() if key not in local}
    theirs = git("-C", os.path.dirname(real), "rev-parse", "--path-format=absolute", "--git-common-dir",
                 environment=environment)
    if theirs.returncode == 0 and os.path.realpath(theirs.stdout.strip()) == os.path.realpath(ours):
        raise Refusal(f"{path} resolves to {real}, inside this repository. The configured file must be a "
                      "regular file outside the checkout: Impeccable rewrites its block there, and writing "
                      "through a link would put that block into the tracked copy")
    return real


def read(path):
    with open(path, "rb") as handle:
        return handle.read()


def write_atomically(path, data, mode, expected=None):
    directory, name = os.path.split(path)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{name}.", dir=directory or ".")
    try:
        with os.fdopen(descriptor, "wb") as destination:
            destination.write(data)
            os.fchmod(destination.fileno(), mode)
        # A save that lands between this read and the rename is still replaced:
        # editors take no lock that this script could honor.
        if expected is not None and read(path) != expected:
            raise Refusal(f"{path} changed while it was being checked, so it was left unchanged; "
                          "run scripts/sync-global-agents.sh --install again")
        os.replace(temporary, path)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def unified(old, new, old_label, new_label):
    return "".join(difflib.unified_diff(
        old.decode("utf-8", "replace").splitlines(keepends=True),
        new.decode("utf-8", "replace").splitlines(keepends=True),
        fromfile=old_label, tofile=new_label))


def publish(source):
    filtered, _ = split(read(resolve_source(source)), source)
    try:
        if stat.S_ISDIR(os.lstat(COPY).st_mode):
            raise IsADirectoryError(f"{COPY} is a directory")
    except FileNotFoundError:
        pass
    write_atomically(COPY, filtered, 0o644)


def check(source, ref):
    local, _ = split(read(resolve_source(source)), source)
    copy = published_text(ref)
    if local == copy:
        return 0
    sys.stdout.write(unified(copy, local, f"{ref}:{COPY}", source))
    return 1


def install(source, ref):
    target = resolve_source(source)
    current = read(target)
    local, own_block = split(current, source)
    copy = published_text(ref)
    if local != copy and not published_before(ref, local):
        sys.stderr.write(unified(copy, local, f"{ref}:{COPY}", source))
        raise Refusal(f"{source} has text outside the Impeccable block that no published {COPY} "
                      f"contains, so it was left unchanged. Publish those edits (scripts/sync-global-agents.sh, "
                      "in their own PR) or remove them, then run scripts/sync-global-agents.sh --install")
    result = copy
    if own_block is not None:
        lines = copy.splitlines(keepends=True)
        places = [i for i, line in enumerate(lines) if is_pointer(line)]
        if len(places) != 1:
            raise Refusal(f"{ref}:{COPY} has no single Impeccable pointer line, so {source} keeps its "
                          "block and was left unchanged")
        if not own_block.endswith(b"\n"):
            own_block += b"\n"
        result = b"".join(lines[:places[0]]) + own_block + b"".join(lines[places[0] + 1:])
    if result == current:
        return
    write_atomically(target, result, stat.S_IMODE(os.stat(target).st_mode), expected=current)
    print(f"global-agents: installed {ref}:{COPY} into {source}")


mode, *arguments = sys.argv[1:]
try:
    status = {"publish": publish, "check": check, "install": install}[mode](*arguments)
except Refusal as refusal:
    print(f"global-agents: {refusal}", file=sys.stderr)
    sys.exit(2)
sys.exit(status or 0)
PYTHON
}

case "${1:-}" in
  --check)
    # Contributors and CI have not opted in, so there is nothing to compare.
    if [[ -z "$source_file" ]]; then
      exit 0
    fi
    if [[ ! -f "$source_file" ]]; then
      echo "global-agents: configured source not found: $source_file" >&2
      exit 1
    fi
    # A branch that edits the copy is judged by what its push sends. Any other
    # branch is judged by the default branch, so an old branch does not fail
    # because main refreshed the copy after it forked.
    published=HEAD
    if git rev-parse --verify --quiet origin/main >/dev/null; then
      edited=0
      git diff --quiet origin/main...HEAD -- GLOBAL-AGENTS.md 2>/dev/null || edited=$?
      case "$edited" in
        0) published=origin/main ;;
        1) ;;
        *)
          echo "global-agents: cannot find where this branch left origin/main; fetch the missing history (git fetch --unshallow)" >&2
          exit 1
          ;;
      esac
    fi
    status=0
    sync_helper check "$source_file" "$published" || status=$?
    case "$status" in
      0) ;;
      1)
        if [[ "$published" == "origin/main" ]]; then
          echo "global-agents: $published:GLOBAL-AGENTS.md is stale; do not copy global guidance into this branch. Ship the synced copy in its own small PR first." >&2
        else
          echo "global-agents: $published:GLOBAL-AGENTS.md is stale; run scripts/sync-global-agents.sh and commit" >&2
        fi
        exit 1
        ;;
      *) exit 1 ;;
    esac
    ;;
  --install)
    if [[ -z "$source_file" ]]; then
      exit 0
    fi
    if [[ ! -f "$source_file" ]]; then
      echo "global-agents: configured source not found: $source_file" >&2
      exit 1
    fi
    # Install what main publishes, so a pull on a branch never installs
    # unmerged guidance.
    # The full ref name, so a local branch called origin/main cannot stand in.
    if git rev-parse --verify --quiet refs/remotes/origin/main >/dev/null; then
      published=refs/remotes/origin/main
    elif [[ "$(git symbolic-ref --quiet --short HEAD || true)" == main ]]; then
      published=HEAD
    else
      echo "global-agents: origin/main not found, so nothing was installed; run scripts/sync-global-agents.sh --install on main" >&2
      exit 0
    fi
    sync_helper install "$source_file" "$published" || exit 1
    ;;
  '')
    if [[ -z "$source_file" ]]; then
      echo "global-agents: set the source first: git config rookery.globalAgentsSource ~/.codex/AGENTS.md" >&2
      exit 1
    fi
    if [[ ! -f "$source_file" ]]; then
      echo "global-agents: source not found: $source_file" >&2
      exit 1
    fi
    sync_helper publish "$source_file" || exit 1
    echo "global-agents: copied $source_file to GLOBAL-AGENTS.md without the Impeccable block"
    ;;
  *)
    echo "usage: scripts/sync-global-agents.sh [--check | --install]" >&2
    exit 2
    ;;
esac
