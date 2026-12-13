#!/usr/bin/env python3
"""Answer whether a pull request moved between two heads only by renaming a migration.

check --migrations DIR REVIEWED CURRENT [--default-branch REF]
    Run inside a clone, with Git 2.40 or newer. REVIEWED is the full commit SHA
    the standing verdict names and CURRENT the full SHA the pull request points
    at now. The default branch is the one origin/HEAD names; REF stands in only
    when origin/HEAD is not set.

    Git replays the reviewed change onto the current head's merge base with the
    default branch (git merge-tree, from the reviewed head's merge base). Any
    conflict refuses. The replayed tree and the current head's tree must then
    be identical except for:
    - a migration file the pull request added under DIR that moves to a new
      name in the same directory with identical content and mode, where the
      new name differs only in a later leading version token of the same
      length. The token must be zero-padded (0042 in 0042_add_tax_id.sql) or at
      least 8 digits (a date or timestamp such as 20261208123456), so it cannot
      be mistaken for an ordinary number;
    - in files outside DIR's migrations, the lines the replayed change added,
      where every whole-token old version must be replaced with the new one. A
      token is whole when no letter, digit, or underscore touches it, except
      that the renamed file's own name may follow it (0042_add_tax_id), so
      10042, v0042x, and count_0042 never change. No other line may change.

    A changed submodule pointer or file mode refuses, and so does a merge
    attribute the clone sets on a path the pull request changed. Git reads no
    system or global configuration and no attributes from the checkout, merges
    with its built-in text driver, and hides no submodule change, so clone
    settings cannot change the answer.

Exit 0: yes, with the renamed paths in the JSON line on stdout (an empty list
when nothing changed). Exit 3: no, with the reason and the path it names.
Exit 1: a head, the default branch, or a merge base could not be read; treat
it as no. Every value reaches git as its own argument, never through a shell.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import posixpath
import re
import subprocess
import sys

YES, UNREAD, NO = 0, 1, 3
VERSION = re.compile(r"([0-9]+)(?![0-9A-Za-z])")
TOKEN = "0-9A-Za-z_"
EMPTY_TREES = {40: "4b825dc642cb6eb9a060e54bf8d69288fbee4904", 64: "6ef19b41225c5369f1c104d45d8d85efa9b057b53b14b4b9b939dd74decc5321"}
# A clone's settings must not change the answer, so every git call pins them.
GIT = ["git", "-c", f"core.attributesFile={os.devnull}", "-c", "diff.ignoreSubmodules=none", "-c", "merge.default=text", "-c", "merge.renormalize=false", "-c", "merge.directoryRenames=conflict"]
ENV = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ATTR_NOSYSTEM": "1"}
FILES = ("100644", "100755")


class Unread(Exception):
    pass


class Refused(Exception):
    def __init__(self, path: str, reason: str) -> None:
        super().__init__(reason)
        self.path, self.reason = path, reason


def git(*args: str, ok: tuple = (0,)) -> tuple[int, str]:
    try:
        done = subprocess.run([*GIT, *args], capture_output=True, stdin=subprocess.DEVNULL, env=ENV, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Unread(f"git did not run: {error}") from error
    if done.returncode not in ok:
        raise Unread(done.stderr.decode("utf-8", "replace").strip()[:300] or f"git {args[0]} failed")
    return done.returncode, done.stdout.decode("utf-8", "surrogateescape")


def commit(ref: str, what: str) -> str:
    code, found = git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", ok=(0, 1, 128))
    if code:
        raise Unread(f"{what} {ref} is not a commit in this clone")
    return found.strip()


def default_branch(given: str | None) -> str:
    code, named = git("symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", ok=(0, 1, 128))
    ref = named.strip() if not code else given
    if not ref:
        raise Unread("origin/HEAD is not set and no --default-branch was given")
    return commit(ref, "default branch")


def merge_base(default: str, head: str) -> str:
    code, base = git("merge-base", default, head, ok=(0, 1))
    if code:
        raise Unread(f"head {head} has no merge base with the default branch")
    return base.strip()


def entries(old: str, new: str) -> dict:
    """path -> [old mode, new mode, old object id, new object id, status] between two trees."""
    raw = git("diff-tree", "-r", "-z", "--raw", "--no-abbrev", "--no-renames", "--ignore-submodules=none", old, new)[1].split("\0")
    return {path: meta.lstrip(":").split(" ") for meta, path in zip(raw[0::2], raw[1::2])}


def lines(tree: str, path: str) -> list | None:
    # Split where git counts lines, at newlines only: str.splitlines also breaks on form feeds and U+2028.
    code, blob = git("rev-parse", "--verify", "--quiet", f"{tree}:{path}", ok=(0, 1))
    return None if code else git("cat-file", "blob", blob.strip())[1].split("\n")


def split_name(path: str) -> tuple[str, str] | None:
    match = VERSION.match(posixpath.basename(path))
    return (match.group(1), posixpath.basename(path)[match.end():]) if match else None


def is_migration(path: str, directory: str) -> bool:
    return path.startswith(directory + "/") and split_name(path) is not None


def is_rename(old: str, new: str, directory: str) -> bool:
    if not (old.startswith(directory + "/") and new.startswith(directory + "/")) or posixpath.dirname(old) != posixpath.dirname(new):
        return False
    old_parts, new_parts = split_name(old), split_name(new)
    if old_parts is None or new_parts is None:
        return False
    (was, rest), (now, again) = old_parts, new_parts
    distinct = len(was) >= 8 or (len(was) >= 2 and was.startswith("0"))
    return rest == again and len(was) == len(now) and now > was and distinct


def swapper(renames: list):
    versions, rests = {}, {}
    for old, new in renames:
        old_parts, new_parts = split_name(old), split_name(new)
        if old_parts is None or new_parts is None:
            raise Refused(old, f"{old} -> {new} is not a versioned migration rename")
        (was, rest), (now, _) = old_parts, new_parts
        if versions.setdefault(was, now) != now:
            raise Refused(old, f"version {was} is renamed to more than one new version")
        stem = posixpath.splitext(rest)[0]
        rests.setdefault(was, set()).update({re.escape(stem)} if stem else set())
    if not versions:
        return lambda line: line
    choices = []
    for was in sorted(versions, key=len, reverse=True):
        follow = f"(?:{'|'.join(sorted(rests[was]))})?" if rests[was] else ""
        choices.append(f"{re.escape(was)}(?={follow}(?![{TOKEN}]))")
    pattern = re.compile(f"(?<![{TOKEN}])(?:{'|'.join(choices)})")
    return lambda line: pattern.sub(lambda match: versions[match.group(0)], line)


def swapped(base: list, replayed: list, swap) -> list:
    """The replayed lines, with the version swapped on each line the replayed change added to the base."""
    out = list(replayed)
    for tag, _, _, start, end in difflib.SequenceMatcher(None, base, replayed, autojunk=False).get_opcodes():
        if tag != "equal":
            out[start:end] = [swap(line) for line in replayed[start:end]]
    return out


def compare(default: str, reviewed: str, current: str, directory: str) -> list:
    reviewed_base, current_base = merge_base(default, reviewed), merge_base(default, current)
    own = entries(reviewed_base, reviewed)
    # Read no attributes from the checkout, and refuse a clone-local one: a merge=union attribute would hide a conflict.
    empty = f"--attr-source={EMPTY_TREES[len(reviewed)]}"
    found = git(empty, "check-attr", "-z", "merge", "--", *own)[1].split("\0") if own else []
    for path, value in zip(found[0::3], found[2::3]):
        if value != "unspecified":
            raise Refused(path, f"{path} has merge attribute {value} in the clone, so git might not replay it as reviewed")
    code, merged = git(empty, "merge-tree", "--write-tree", "-z", "--name-only", f"--merge-base={reviewed_base}", current_base, reviewed, ok=(0, 1))
    expected, *conflicts = merged.split("\0\0", 1)[0].split("\0")
    if code:
        path = min(conflicts, default="")
        raise Refused(path, f"content change in {path}: the reviewed change conflicts with the default branch, so git cannot replay it")
    moved = entries(expected, current)
    for path, (old_mode, new_mode, _, _, status) in sorted(moved.items()):
        if "160000" in (old_mode, new_mode):
            raise Refused(path, f"{path} is a submodule whose pointer changed")
        if status == "M" and old_mode != new_mode:
            raise Refused(path, f"content change in {path}: the file mode or type differs")
    gone = {path for path, entry in moved.items() if entry[4] == "D"}
    added = {path for path, entry in moved.items() if entry[4] == "A"}
    renames = []
    for old in sorted(gone):
        candidates = [new for new in added if is_rename(old, new, directory)]
        if len(candidates) != 1 or own.get(old, "")[4:] != ["A"]:
            continue
        new = candidates[0]
        if (moved[old][0], moved[old][2]) != (moved[new][1], moved[new][3]):
            raise Refused(new, f"content change: {new} is not identical to {old}: the content or file mode differs")
        renames.append((old, new))
        gone.discard(old)
        added.discard(new)
    unmatched = sorted(gone | added | {path for path, entry in moved.items() if entry[4] not in ("D", "A", "M")})
    if unmatched:
        raise Refused(unmatched[0], f"{unmatched[0]} changed beyond the reviewed change and a migration rename")
    modified = {path for path, entry in moved.items() if entry[4] == "M"}
    swap = swapper(renames)
    # With a rename, every path the pull request changed must take the swap, even where the current head left it alone.
    for path in sorted(modified | (set(own) if renames else set())):
        mode = moved[path][1] if path in modified else own[path][1]
        if is_migration(path, directory) or mode not in FILES:
            if path in modified:
                raise Refused(path, f"content change in {path}: only a companion file's version references may change")
            continue
        replayed = lines(expected, path)
        if replayed is None:
            continue
        want = swapped(lines(current_base, path) or [], replayed, swap)
        if want != (lines(current, path) if path in modified else replayed):
            raise Refused(path, f"content change in {path}: it is not the reviewed change with only the migration version swapped")
    return [{"old": old, "new": new} for old, new in renames]


def head_arg(value: str) -> str:
    if re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", value):
        return value.lower()
    raise argparse.ArgumentTypeError("give each head as a full commit SHA")


def ref_arg(value: str) -> str:
    if value and not value.startswith("-"):
        return value
    raise argparse.ArgumentTypeError("give the default branch as a ref, such as origin/main")


def directory_arg(value: str) -> str:
    directory = posixpath.normpath(value) if value else "."
    if directory in (".", "..") or directory.startswith(("/", "../")):
        raise argparse.ArgumentTypeError("give the migration directory as a subdirectory of the repository root")
    return directory


def main() -> int:
    parser = argparse.ArgumentParser(description="Is the change between two heads only a migration rename?")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="compare the pull request's own change at two heads")
    check.add_argument("--migrations", required=True, type=directory_arg, help="the migration directory")
    check.add_argument("--default-branch", type=ref_arg, help="used only when origin/HEAD is not set")
    check.add_argument("reviewed", type=head_arg)
    check.add_argument("current", type=head_arg)
    args = parser.parse_args()
    try:
        default = default_branch(args.default_branch)
        reviewed, current = commit(args.reviewed, "reviewed head"), commit(args.current, "current head")
        code, result = YES, {"renamed": compare(default, reviewed, current, args.migrations)}
    except Refused as refusal:
        code, result = NO, {"path": refusal.path, "reason": refusal.reason}
    except (Unread, ValueError) as error:
        code, result = UNREAD, {"reason": f"could not read the clone: {error}"}
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
