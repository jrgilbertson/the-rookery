#!/usr/bin/env python3
"""Answer whether a pull request moved between two heads only by renaming a migration.

check --migrations DIR REVIEWED CURRENT [--default-branch REF]
    Run inside a clone. REVIEWED is the full commit SHA that was reviewed and
    CURRENT the full SHA the pull request points at now. The default branch is
    the one origin/HEAD names; REF stands in only when origin/HEAD is not set.

    Each head's change is the pull request's own: the paths it changes
    against its own merge base with the default branch. Each path the current
    head changes must hold exactly the reviewed change replayed onto the
    current merge base: a three-way merge of the current base, the reviewed
    base, and the reviewed head, with every changed line kept in its place.
    Where the default branch and the pull request only inserted lines at the
    same spot, the default branch's lines come first. Any other overlap, a
    default-branch edit the current head drops, or a pull request line that
    moved refuses, and so does any input line that looks like the merge's own
    conflict marker. A clean rebase onto newer default-branch commits therefore
    still matches, and default-branch commits never count as the change.

    The two changes must be identical except for:
    - a migration file under DIR that moves to a new name in the same
      directory with identical content, where the new name differs from the
      old only in its leading version token (0042 in 0042_add_tax_id.sql, or a
      timestamp such as 20261208123456);
    - the pull request's added lines outside other migration files under DIR,
      in which every whole-token old version is replaced with the new one. A
      token is whole when no letter, digit, or underscore touches it, except
      that the renamed file's own name may follow it (0042_add_tax_id), so
      10042, v0042x, and count_0042 never change.

Exit 0: yes, with the renamed paths in the JSON line on stdout (an empty list
when nothing changed). Exit 3: no, with the reason and the path it names.
Exit 1: a head, the default branch, or a merge base could not be read; treat
it as no. Every value reaches git as its own argument, never through a shell.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import subprocess
import sys
import tempfile

YES, UNREAD, NO = 0, 1, 3
VERSION = re.compile(r"([0-9]+)(?![0-9A-Za-z])")
TOKEN = "0-9A-Za-z_"
MARK = 40
MARKS = {"<" * MARK: "ours", "|" * MARK: "base", "=" * MARK: "theirs", ">" * MARK: "end"}
HUNK = re.compile(r"^@@ -[0-9]+(?:,[0-9]+)? \+([0-9]+)(?:,[0-9]+)? @@")


class Unread(Exception):
    pass


class Refused(Exception):
    def __init__(self, path: str, reason: str) -> None:
        super().__init__(reason)
        self.path, self.reason = path, reason


def git(*args: str, quiet: bool = False, ok: int = 0) -> str | None:
    # A return code up to ok counts as success: git merge-file returns its conflict count.
    try:
        done = subprocess.run(["git", *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Unread(f"git did not run: {error}") from error
    if not 0 <= done.returncode <= ok:
        if quiet:
            return None
        message = done.stderr.decode("utf-8", "replace").strip()[:300]
        raise Unread(message or f"git {args[0]} failed")
    return done.stdout.decode("utf-8", "surrogateescape")


def commit(ref: str, what: str) -> str:
    found = git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", quiet=True)
    if not found:
        raise Unread(f"{what} {ref} is not a commit in this clone")
    return found.strip()


def default_branch(given: str | None) -> str:
    named = git("symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", quiet=True)
    ref = named.strip() if named else given
    if not ref:
        raise Unread("origin/HEAD is not set and no --default-branch was given")
    return commit(ref, "default branch")


def change(default: str, head: str) -> tuple:
    """The head's merge base, its own change as path -> (status, mode change),
    and path -> (object id at the base, object id at the head), None where absent."""
    base = git("merge-base", default, head, quiet=True)
    if not base:
        raise Unread(f"head {head} has no merge base with the default branch")
    base = base.strip()
    raw = git("diff", "--raw", "-z", "--no-abbrev", "--no-renames", base, head).split("\0")
    found, ids = {}, {}
    for meta, path in zip(raw[0::2], raw[1::2]):
        old_mode, new_mode, old_id, new_id, status = meta.lstrip(":").split(" ")
        found[path] = (status, (old_mode, new_mode) if old_mode != new_mode else None)
        ids[path] = tuple(None if set(oid) == {"0"} else oid for oid in (old_id, new_id))
    return base, found, ids


def text(rev: str, path: str) -> str:
    return git("cat-file", "blob", f"{rev}:{path}")


def lines(content: str) -> list:
    # Split where git counts lines, at newlines only: str.splitlines also breaks on form feeds and U+2028.
    return content.split("\n")


def added_lines(base: str, head: str, path: str) -> set:
    patch = git(
        "--literal-pathspecs", "diff", "-U0", "--text", "--no-color", "--no-ext-diff", "--no-textconv",
        "--no-renames", base, head, "--", path,
    )
    # Count only "+" lines: diff.interHunkContext can put unchanged lines inside a -U0 hunk.
    numbers, number = set(), None
    for line in patch.split("\n"):
        hunk = HUNK.match(line)
        if hunk:
            number = int(hunk.group(1)) - 1
        elif number is not None and line.startswith("+"):
            numbers.add(number)
            number += 1
        elif number is not None and line.startswith(" "):
            number += 1
    return numbers


def swapped(base: str, head: str, path: str, swap) -> str:
    split = lines(text(head, path))
    for number in added_lines(base, head, path):
        split[number] = swap(split[number])
    return "\n".join(split)


def marker(line: str) -> str | None:
    return MARKS.get(line[:MARK]) if line[MARK:MARK + 1] in ("", " ", "\n", "\r") else None


def resolve(merged: str, path: str) -> str:
    out, sides, side = [], {}, None
    for line in lines(merged):
        mark = marker(line)
        if mark == "ours" and side is None:
            side, sides = "ours", {"ours": [], "base": [], "theirs": []}
        elif mark in ("base", "theirs") and side is not None:
            side = mark
        elif mark == "end" and side is not None:
            if sides["base"]:
                raise Refused(path, f"content change in {path}: the default branch and the pull request change the same lines")
            out += sides["ours"] + sides["theirs"]
            side = None
        elif side is not None:
            sides[side].append(line)
        else:
            out.append(line)
    if side is not None:
        raise Refused(path, f"content change in {path}: the replayed change could not be read")
    return "\n".join(out)


def replayed(reviewed_base: str, head: str, current_base: str, path: str, swap) -> str:
    sides = (text(current_base, path), text(reviewed_base, path), swapped(reviewed_base, head, path, swap))
    if any(marker(line) for side in sides for line in lines(side)):
        raise Refused(path, f"content change in {path}: it holds a line that looks like a merge marker")
    with tempfile.TemporaryDirectory(prefix="migration-rename-") as folder:
        names = []
        for name, content in zip(("ours", "base", "theirs"), sides):
            names.append(f"{folder}/{name}")
            with open(names[-1], "wb") as handle:
                handle.write(content.encode("utf-8", "surrogateescape"))
        merged = git("merge-file", "-p", "--diff3", f"--marker-size={MARK}", *names, quiet=True, ok=127)
    if merged is None:
        raise Refused(path, f"content change in {path}: the reviewed change cannot be replayed onto the default branch")
    return resolve(merged, path)


def difference(before: tuple, after: tuple) -> str:
    if before[0] != after[0]:
        return f"the change type differs ({before[0]} then {after[0]})"
    return "the file mode or type differs"


def split_name(path: str) -> tuple[str, str] | None:
    match = VERSION.match(posixpath.basename(path))
    return (match.group(1), posixpath.basename(path)[match.end():]) if match else None


def is_rename(old: str, new: str, directory: str) -> bool:
    inside = all(p.startswith(directory + "/") for p in (old, new))
    named = split_name(old), split_name(new)
    return (
        inside
        and posixpath.dirname(old) == posixpath.dirname(new)
        and None not in named
        and named[0][1] == named[1][1]
        and named[0][0] != named[1][0]
    )


def swapper(renames: list):
    versions, rests = {}, {}
    for old, new in renames:
        (was, rest), (now, _) = split_name(old), split_name(new)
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


def compare(reviewed: tuple, current: tuple, directory: str) -> list:
    """reviewed and current are (merge base, head, change, object ids) for each head."""
    (reviewed_base, reviewed_head, before, before_ids), (current_base, current_head, after, after_ids) = reviewed, current
    only_reviewed = sorted(set(before) - set(after))
    only_current = sorted(set(after) - set(before))
    renames = []
    for old in only_reviewed:
        candidates = [new for new in only_current if is_rename(old, new, directory)]
        if before[old][0] != "A" or len(candidates) != 1:
            raise Refused(old, f"{old} is in the reviewed change but has no single migration rename in the current one")
        new = candidates[0]
        if before[old] != after[new]:
            raise Refused(new, f"content change: {new} is not identical to {old}: {difference(before[old], after[new])}")
        if before_ids[old][1] != after_ids[new][1]:
            raise Refused(new, f"content change: {new} is not identical to {old}: the content differs")
        only_current.remove(new)
        renames.append((old, new))
    if only_current:
        path = only_current[0]
        raise Refused(path, f"{path} is in the current change but not the reviewed one")
    swap = swapper(renames)
    for path in sorted(set(before) & set(after)):
        if before[path] != after[path]:
            raise Refused(path, f"content change in {path}: {difference(before[path], after[path])}")
        status = before[path][0]
        # Another migration's SQL keeps every line as reviewed: only companions take the version swap.
        own = (lambda line: line) if path.startswith(directory + "/") and split_name(path) else swap
        if status == "A":
            expected = swapped(reviewed_base, reviewed_head, path, own)
        elif status == "M":
            expected = replayed(reviewed_base, reviewed_head, current_base, path, own)
        elif before_ids[path] == after_ids[path]:
            continue
        else:
            raise Refused(path, f"content change in {path}: a {status} change differs between the heads or meets a default-branch edit")
        if expected != text(current_head, path):
            raise Refused(path, f"content change in {path}: it is not the reviewed change replayed onto the default branch")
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
        heads = commit(args.reviewed, "reviewed head"), commit(args.current, "current head")
        reviewed, current = ((base, head, found, ids) for head in heads for base, found, ids in [change(default, head)])
        code, result = YES, {"renamed": compare(reviewed, current, args.migrations)}
    except Refused as refusal:
        code, result = NO, {"path": refusal.path, "reason": refusal.reason}
    except (Unread, ValueError) as error:
        code, result = UNREAD, {"reason": f"could not read the clone: {error}"}
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
