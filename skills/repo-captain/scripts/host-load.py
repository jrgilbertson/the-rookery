#!/usr/bin/env python3
"""Say whether the host has room to start another worker.

Run with no arguments immediately before starting or retrying any worker other
than a planning Executor. It compares the 1-minute load average with the number
of CPUs this process may run on, reading both fresh on every call, so a resized
host needs no edit. Load counts every process on the host, including other
Captains' fleets.

Exit 0: start. Exit 3: wait, because the 1-minute load is at or above the CPU
count. A load or CPU count that cannot be read exits 0 with reason
"unreadable": a missing reading is not evidence of overload.
Exit 2: usage error.
One JSON line on stdout gives start, reason, and the readings or the error.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

START, WAIT = 0, 3


def cpus() -> int | None:
    """CPUs this process may run on: its affinity where the platform reports one, else every CPU."""
    process_cpu_count = getattr(os, "process_cpu_count", None)
    count = process_cpu_count() if process_cpu_count else None
    if not count and hasattr(os, "sched_getaffinity"):
        count = len(os.sched_getaffinity(0))
    return count or os.cpu_count()


def readings() -> tuple[float, int]:
    load1, count = os.getloadavg()[0], cpus()
    if not count:
        raise OSError("no CPU count")
    return load1, count


def main() -> int:
    argparse.ArgumentParser(description="Is the 1-minute load below the CPU count?").parse_args()
    try:
        load1, count = readings()
    except OSError as error:
        code, result = START, {"start": True, "reason": "unreadable", "detail": str(error)}
    else:
        if load1 >= count:
            code, result = WAIT, {"start": False, "reason": "overloaded", "load1": load1, "cpus": count}
        else:
            code, result = START, {"start": True, "reason": "ok", "load1": load1, "cpus": count}
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
