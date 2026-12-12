#!/usr/bin/env python3
"""Report the recorded wake loop and deduplication candidates without changing state."""

import json
import os
import subprocess
import sys
from pathlib import Path


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None


def main(state, target):
    if not state or not target:
        raise ValueError("state and target must both be set")
    directory = Path(state)
    recorded = read(directory / "wake.pid")
    pid = int(recorded) if recorded and recorded.strip().isdecimal() else None
    # BSD ps uses -U to select a user. Include the calling shell and its parent
    # in the exclusion even if the launch command itself contains the prompt.
    selector = "-u" if sys.platform.startswith("linux") else "-U"
    table = subprocess.check_output(
        ["ps", "-ww", selector, str(os.getuid()), "-o", "pid=,ppid=,args="],
        text=True, errors="replace", timeout=5,
    )
    parent = os.getppid()
    excluded = {os.getpid(), parent}
    matching, other = [], []
    for line in table.splitlines():
        fields = line.split(None, 2)
        if len(fields) != 3:
            continue
        candidate, ppid, args = fields
        if int(candidate) == parent:
            excluded.add(int(ppid))
        command, sep, destination = args.rstrip().rpartition(f" wake {state} ")
        if not sep or not destination or len(destination.split()) != 1:
            continue
        if command.startswith("sh -c ") and "Wake: run the repo-captain wake routine." in command:
            (matching if destination == target else other).append(int(candidate))
    matching = [p for p in matching if p not in excluded]
    other = [p for p in other if p not in excluded]
    record = read(directory / "wake-exit")
    if pid in matching:
        status = "running"
    elif pid in other:
        status = "other-target"
    elif recorded is not None or record is not None:
        status = "dead"
    else:
        status = "unarmed"
    print(json.dumps(dict(status=status, pid=pid, matching=matching, other=other, exit=record)))
    return 0 if status == "running" else 1


if __name__ == "__main__":
    try:
        if len(sys.argv) != 3:
            raise ValueError("usage: wake-status.py STATE TARGET")
        sys.exit(main(*sys.argv[1:]))
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"wake-status: {error}", file=sys.stderr)
        sys.exit(2)
