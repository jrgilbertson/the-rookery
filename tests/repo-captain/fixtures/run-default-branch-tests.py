#!/usr/bin/env python3
"""Exercise repo-captain's shipped default-branch.py offline.

The script reads GitHub for itself, so these checks put a `gh` stand-in first
on PATH. The stand-in serves queued GraphQL replies in order, logs each call,
and refuses anything that is not a read-only `gh api graphql`. Nothing reaches
the network or a model, and every file lives in a temporary directory.
"""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
SCRIPT = REPO_ROOT / "skills" / "repo-captain" / "scripts" / "default-branch.py"
REPO = "octo/app"
TIP = "a" * 40
FAILURES: list[str] = []

GH_STUB = r'''#!/usr/bin/env python3
import json, os, sys
stub = os.environ["GH_STUB_DIR"]
args = sys.argv[1:]
with open(os.path.join(stub, "calls.jsonl"), "a", encoding="utf-8") as log:
    log.write(json.dumps(args) + "\n")
if args[:2] != ["api", "graphql"] or any("mutation" in a for a in args) or any(
    a in ("-X", "--method", "--input") for a in args
):
    sys.stderr.write("gh stub: only read-only `gh api graphql` is allowed\n")
    sys.exit(3)
path = os.path.join(stub, "replies.json")
with open(path, encoding="utf-8") as handle:
    replies = json.load(handle)
if not replies:
    sys.stderr.write("gh stub: no reply queued\n")
    sys.exit(4)
reply = replies.pop(0)
with open(path, "w", encoding="utf-8") as handle:
    json.dump(replies, handle)
sys.stdout.write(reply.get("stdout", ""))
sys.stderr.write(reply.get("stderr", ""))
sys.exit(reply.get("exit", 0))
'''


def check(condition: bool, message: str) -> None:
    if not condition:
        FAILURES.append(message)


def run(args: list[str], replies: list[dict]) -> tuple[int, dict, list]:
    stub = Path(tempfile.mkdtemp(prefix="default-branch-"))
    try:
        gh = stub / "bin" / "gh"
        gh.parent.mkdir()
        gh.write_text(GH_STUB, encoding="utf-8")
        gh.chmod(0o755)
        (stub / "replies.json").write_text(json.dumps(replies), encoding="utf-8")
        env = {**os.environ, "GH_STUB_DIR": str(stub), "PATH": f"{gh.parent}{os.pathsep}{os.environ['PATH']}"}
        done = subprocess.run(
            [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=env, timeout=30, check=False
        )
        calls_file = stub / "calls.jsonl"
        calls = [json.loads(line) for line in calls_file.read_text().splitlines()] if calls_file.exists() else []
        try:
            out = json.loads(done.stdout) if done.stdout.strip() else {}
        except ValueError:
            out = {"unparsed": done.stdout}
        return done.returncode, out, calls
    finally:
        shutil.rmtree(stub, ignore_errors=True)


def data(repository: dict) -> dict:
    return {"stdout": json.dumps({"data": {"repository": repository}})}


def not_found(message: str) -> dict:
    body = {"data": {"repository": None}, "errors": [{"type": "NOT_FOUND", "message": message}]}
    return {"stdout": json.dumps(body), "stderr": f"gh: {message}\n", "exit": 1}


def run_check(name: str, conclusion: str | None = "SUCCESS", status: str = "COMPLETED") -> dict:
    return {"__typename": "CheckRun", "name": name, "status": status, "conclusion": conclusion}


def status_context(name: str, state: str) -> dict:
    return {"__typename": "StatusContext", "context": name, "state": state}


def commit(oid: str, nodes: list, more: bool = False) -> dict:
    return {"oid": oid, "statusCheckRollup": {"contexts": {"pageInfo": {"hasNextPage": more}, "nodes": nodes}}}


def tip_reply(nodes: list, more: bool = False) -> dict:
    return data({"defaultBranchRef": {"target": commit(TIP, nodes, more)}})


def compare_reply(status: str, tip: str = TIP) -> dict:
    return data({"defaultBranchRef": {"name": "main", "target": {"oid": tip}, "compare": {"status": status}}})


def merged_reply(state: str, base: str) -> dict:
    return data({"defaultBranchRef": {"name": "main"}, "pullRequest": {"state": state, "baseRefName": base}})


def test_tip() -> None:
    green = [run_check("test"), status_context("deploy", "SUCCESS")]
    running = [run_check("test", None, "IN_PROGRESS"), status_context("deploy", "PENDING")]
    red = [run_check("test", "FAILURE"), status_context("lint", "ERROR"), run_check("docs")]
    code, out, calls = run(["tip", REPO], [tip_reply(green)])
    check(code == 0 and out == {"red": False, "tip": TIP}, f"a green tip should exit 0: {code} {out}")
    check(len(calls) == 1 and "pr=" not in " ".join(calls[0]), f"tip should read only the default branch: {calls}")
    code, out, _ = run(["tip", REPO], [tip_reply(red)])
    check(code == 3 and out.get("failed") == ["lint", "test"], f"a red tip should exit 3 and list its failures: {code} {out}")
    dup = [run_check("test"), run_check("test", "FAILURE")]
    code, out, _ = run(["tip", REPO], [tip_reply(dup)])
    check(code == 3 and out.get("failed") == ["test"], f"a failure beside a same-named pass is still red: {code} {out}")
    code, out, _ = run(["tip", REPO], [tip_reply(running)])
    check(code == 0, f"a tip still running is not red: {code} {out}")
    code, out, _ = run(["tip", REPO], [tip_reply(green, more=True)])
    check(code == 1, f"tip with more than 100 checks must fail closed: {code} {out}")
    code, out, _ = run(["tip", REPO], [{"stderr": "HTTP 401: Bad credentials\n", "exit": 1}])
    check(code == 1 and "Bad credentials" in out.get("reason", ""), f"a failed read must fail closed: {code} {out}")
    code, out, _ = run(["tip", REPO], [{"stdout": "not json", "exit": 0}])
    check(code == 1, f"an unreadable reply must fail closed: {code} {out}")
    for bad in (["tip", "octo"], ["gate", REPO, "7", "b" * 40]):
        code, _, calls = run(bad, [])
        check(code == 2 and not calls, f"{bad} should be refused before any read: {code} {calls}")


def test_landed() -> None:
    code, out, calls = run(["landed", REPO, "#498"], [merged_reply("MERGED", "main")])
    check(code == 0 and out.get("landed") is True, f"a pull request merged into main has landed: {code} {out}")
    check(bool(calls) and ["-F", "pr=498"] == calls[0][-2:], f"#N should pass as an integer field: {calls}")
    code, out, _ = run(["landed", REPO, "#498"], [merged_reply("MERGED", "stack/parent")])
    check(code == 3 and "stack/parent" in out.get("reason", ""), f"a merge into a stack parent has not landed: {code} {out}")
    code, out, _ = run(["landed", REPO, "#498"], [merged_reply("OPEN", "main")])
    check(code == 3 and out.get("reason") == "pull request is open", f"an open pull request has not landed: {code} {out}")
    code, out, _ = run(["landed", REPO, "#9"], [not_found("Could not resolve to a PullRequest with the number of 9.")])
    check(code == 3 and out.get("reason", "").startswith("not found"), f"a missing pull request has not landed: {code} {out}")

    for status, want in (("BEHIND", 0), ("IDENTICAL", 0), ("AHEAD", 3), ("DIVERGED", 3)):
        code, out, calls = run(["landed", REPO, "abc1234"], [compare_reply(status)])
        check(code == want, f"commit compared {status} should exit {want}: {code} {out}")
    check(bool(calls) and "head=abc1234" in calls[0], f"the commit should be compared against main: {calls}")
    code, out, calls = run(["landed", REPO, "ABC1234"], [compare_reply("BEHIND")])
    check(code == 0 and bool(calls) and "head=abc1234" in calls[0], f"an uppercase commit should be accepted and lowercased: {code} {calls}")
    code, out, _ = run(["landed", REPO, "abc1234"], [not_found("Could not resolve head ref 'abc1234'.")])
    check(code == 3, f"an unknown commit has not landed: {code} {out}")
    partly = {"stdout": json.dumps({"data": None, "errors": [{"type": "RATE_LIMITED", "message": "slow down"}]}), "exit": 1}
    code, out, _ = run(["landed", REPO, "abc1234"], [partly])
    check(code == 1, f"a rate-limited read must fail closed: {code} {out}")

    for bad in (["landed", REPO, "12"], ["landed", REPO, "#0"], ["landed", REPO, "$(rm -rf /)"], ["landed", "octo", "#1"]):
        code, _, calls = run(bad, [])
        check(code == 2 and not calls, f"{bad} should be refused before any read: {code} {calls}")


def test_source() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    check(os.access(SCRIPT, os.X_OK), "default-branch.py is not executable")
    check(source.startswith("#!/usr/bin/env python3\n"), "default-branch.py lacks the python3 shebang")
    check("mutation" not in source.lower(), "default-branch.py mentions a GraphQL mutation")
    tree = ast.parse(source)
    imports = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    imports |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    allowed = {"__future__", "argparse", "json", "re", "subprocess", "sys"}
    check(imports <= allowed, f"default-branch.py imports outside its stdlib allowlist: {sorted(imports - allowed)}")
    runs = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "run"]
    check(len(runs) == 1, f"default-branch.py should call subprocess.run in one place, found {len(runs)}")


def main() -> int:
    if not SCRIPT.exists():
        print(f"default-branch: missing {SCRIPT.relative_to(REPO_ROOT)}", file=sys.stderr)
        return 1
    test_tip()
    test_landed()
    test_source()
    for failure in FAILURES:
        print(f"FAIL: {failure}", file=sys.stderr)
    if FAILURES:
        return 1
    print("default-branch: all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
