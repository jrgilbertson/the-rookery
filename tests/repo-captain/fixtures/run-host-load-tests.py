#!/usr/bin/env python3
"""Exercise repo-captain's shipped host-load.py offline.

A load reading cannot be stubbed through PATH, so most checks load the shipped
script with importlib, swap its `os` for a stand-in that serves fixed load and
CPU readings, and call its main(). One check runs the script for real on this
host and checks only the shape of its answer. Nothing reaches the network or a
model.
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
SCRIPT = REPO_ROOT / "skills" / "repo-captain" / "scripts" / "host-load.py"
FAILURES: list[str] = []
ABSENT = object()


def check(condition: bool, message: str) -> None:
    if not condition:
        FAILURES.append(message)


def load_script():
    spec = importlib.util.spec_from_file_location("host_load", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True  # keep the import from leaving a __pycache__ in the skill's scripts
    spec.loader.exec_module(module)
    return module


def stand_in(load: float | Exception = 10.0, process=ABSENT, affinity=ABSENT, total: int | None = 48) -> types.SimpleNamespace:
    """An `os` that reports these readings; ABSENT leaves that function out, as older Pythons and macOS do."""

    def getloadavg():
        if isinstance(load, Exception):
            raise load
        return (load, load * 10 + 1, load * 10 + 1)

    fake = types.SimpleNamespace(getloadavg=getloadavg, cpu_count=lambda: total)
    if process is not ABSENT:
        fake.process_cpu_count = lambda: process
    if affinity is not ABSENT:
        fake.sched_getaffinity = lambda _pid: set(range(affinity)) if isinstance(affinity, int) else affinity
    return fake


def gate(fake: types.SimpleNamespace) -> tuple[int, dict]:
    module = load_script()
    setattr(module, "os", fake)
    out = io.StringIO()
    saved = sys.argv
    sys.argv = [str(SCRIPT)]
    try:
        with contextlib.redirect_stdout(out):
            code = module.main()
    finally:
        sys.argv = saved
    try:
        return code, json.loads(out.getvalue())
    except ValueError:
        return code, {"unparsed": out.getvalue()}


def test_threshold() -> None:
    code, out = gate(stand_in(load=10.0, total=48))
    check(code == 0 and out == {"start": True, "reason": "ok", "load1": 10.0, "cpus": 48},
          f"load 10 on 48 CPUs should start: {code} {out}")
    code, out = gate(stand_in(load=48.0, total=48))
    check(code == 3 and out == {"start": False, "reason": "overloaded", "load1": 48.0, "cpus": 48},
          f"load exactly 48 on 48 CPUs should wait: {code} {out}")
    code, out = gate(stand_in(load=47.99, total=48))
    check(code == 0 and out.get("start") is True, f"load 47.99 on 48 CPUs should start: {code} {out}")
    code, out = gate(stand_in(load=97.0, total=32))
    check(code == 3 and out.get("reason") == "overloaded", f"load 97 on 32 CPUs should wait: {code} {out}")


def test_cpu_count() -> None:
    code, out = gate(stand_in(load=9.0, affinity=8, total=48))
    check(code == 3 and out.get("cpus") == 8, f"an 8-CPU affinity on a 48-CPU host should gate at 8: {code} {out}")
    code, out = gate(stand_in(load=9.0, process=8, affinity=48, total=48))
    check(code == 3 and out.get("cpus") == 8, f"process_cpu_count should come first: {code} {out}")
    code, out = gate(stand_in(load=9.0, total=12))
    check(code == 0 and out.get("cpus") == 12, f"without affinity calls the gate should use cpu_count: {code} {out}")


def test_unreadable() -> None:
    code, out = gate(stand_in(load=OSError("Load averages are unobtainable")))
    check(code == 0 and out.get("start") is True and out.get("reason") == "unreadable",
          f"an unreadable load should start: {code} {out}")
    check("unobtainable" in str(out.get("detail")), f"an unreadable load should say why: {out}")
    code, out = gate(stand_in(load=99.0, process=None, affinity=set(), total=None))
    check(code == 0 and out.get("reason") == "unreadable" and bool(out.get("detail")),
          f"no CPU count should start and say why: {code} {out}")


def test_usage() -> None:
    done = subprocess.run([sys.executable, str(SCRIPT), "now"], capture_output=True, text=True, timeout=30, check=False)
    check(done.returncode == 2, f"an argument should be a usage error: {done.returncode}")
    check(done.stdout == "", f"a usage error should print nothing on stdout: {done.stdout!r}")
    check("usage" in done.stderr.lower(), f"a usage error should print usage on stderr: {done.stderr!r}")


def test_real_host() -> None:
    done = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, timeout=30, check=False)
    check(done.returncode in (0, 3), f"a real run should exit 0 or 3: {done.returncode} {done.stderr}")
    lines = done.stdout.splitlines()
    try:
        out = json.loads(lines[0]) if len(lines) == 1 else None
    except ValueError:
        out = None
    check(isinstance(out, dict) and {"start", "reason"} <= out.keys(), f"a real run should print one JSON object: {done.stdout!r}")


def test_source() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    check(os.access(SCRIPT, os.X_OK), "host-load.py is not executable")
    check(source.startswith("#!/usr/bin/env python3\n"), "host-load.py lacks the python3 shebang")
    tree = ast.parse(source)
    imports = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    imports |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    allowed = {"__future__", "argparse", "json", "os", "sys"}
    check(imports <= allowed, f"host-load.py imports outside its read-only allowlist: {sorted(imports - allowed)}")
    opens = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", "")) == "open"]
    check(not opens, "host-load.py opens a file; it should only read the load and CPU count")


def main() -> int:
    if not SCRIPT.exists():
        print(f"host-load: missing {SCRIPT.relative_to(REPO_ROOT)}", file=sys.stderr)
        return 1
    test_threshold()
    test_cpu_count()
    test_unreadable()
    test_usage()
    test_real_host()
    test_source()
    for failure in FAILURES:
        print(f"FAIL: {failure}", file=sys.stderr)
    if FAILURES:
        return 1
    print("host-load: all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
