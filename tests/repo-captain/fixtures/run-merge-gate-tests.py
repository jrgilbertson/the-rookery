#!/usr/bin/env python3
"""Exercise repo-captain's shipped merge-gate.py offline.

The script reads GitHub for itself, so these checks put a `gh` stand-in first
on PATH. The stand-in serves queued GraphQL replies in order, logs each call,
and refuses anything that is not a read-only `gh api graphql`. Nothing reaches
the network or a model, and every file lives in a temporary directory.
"""

from __future__ import annotations

import ast
import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
SCRIPTS = REPO_ROOT / "skills" / "repo-captain" / "scripts"
SCRIPT = SCRIPTS / "merge-gate.py"
DEFAULT_BRANCH = SCRIPTS / "default-branch.py"
REPO, OP = "octo/app", "octo-op"
TIP, HEAD, OLD = "a" * 40, "b" * 40, "c" * 40
EARLY, LATE = "2026-11-01T00:00:00Z", "2026-12-02T00:00:00Z"
OWNER_LINE = f"Owner: repo-captain · Author: ce-work · Operator: {OP}"
FAILURES: list[str] = []
CLOCK = itertools.count(1)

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


def run(args: list[str], replies: list[dict], script: Path = SCRIPT) -> tuple[int, dict, list]:
    stub = Path(tempfile.mkdtemp(prefix="merge-gate-"))
    try:
        gh = stub / "bin" / "gh"
        gh.parent.mkdir()
        gh.write_text(GH_STUB, encoding="utf-8")
        gh.chmod(0o755)
        (stub / "replies.json").write_text(json.dumps(replies), encoding="utf-8")
        env = {**os.environ, "GH_STUB_DIR": str(stub), "PATH": f"{gh.parent}{os.pathsep}{os.environ['PATH']}"}
        done = subprocess.run(
            [sys.executable, str(script), *args], capture_output=True, text=True, env=env, timeout=30, check=False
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


def gate(replies: list[dict], judged: str = HEAD) -> tuple[int, dict, list]:
    return run(["check", REPO, "7", judged, "--operator", OP], replies)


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


def conn(nodes: list, cursor: str | None = None) -> dict:
    return {"pageInfo": {"hasNextPage": cursor is not None, "endCursor": cursor}, "nodes": nodes}


def ruleset(*contexts: str) -> dict:
    return {"parameters": {"requiredStatusChecks": [{"context": c} for c in contexts]}}


def pull(**changes) -> dict:
    pr = {
        "state": "OPEN",
        "isCrossRepository": False,
        "author": {"login": OP},
        "body": f"Summary.\n\n{OWNER_LINE}\n",
        "headRefOid": HEAD,
        "mergeable": "MERGEABLE",
        "baseRef": {"refUpdateRule": None, "rules": {"pageInfo": {"hasNextPage": False}, "nodes": [ruleset("Tests Status")]}},
        "head_checks": [run_check("Tests Status")],
        "reviewThreads": conn([]),
        "comments": conn([]),
        "timelineItems": conn([]),
    }
    pr.update(changes)
    head_oid = pr.pop("head_oid", pr["headRefOid"])
    pr["commits"] = {"nodes": [{"commit": commit(head_oid, pr.pop("head_checks"), pr.pop("head_more", False))}]}
    return pr


def main_reply(pr: dict, tip_nodes: list | None = None) -> dict:
    target = commit(TIP, tip_nodes if tip_nodes is not None else [run_check("test")])
    return data({"defaultBranchRef": {"target": target}, "pullRequest": pr})


def page_reply(field: str, nodes: list, cursor: str | None = None, head: str = HEAD) -> dict:
    return data({"pullRequest": {"headRefOid": head, field: conn(nodes, cursor)}})


def compare_reply(status: str, tip: str = TIP) -> dict:
    return data({"defaultBranchRef": {"name": "main", "target": {"oid": tip}, "compare": {"status": status}}})


def comment(body: str, login: str = OP, at: str | None = None) -> dict:
    tick = next(CLOCK)
    stamp = at or f"2026-12-01T{tick // 3600:02d}:{tick // 60 % 60:02d}:{tick % 60:02d}Z"
    return {"url": f"https://github.com/{REPO}/pull/7#issuecomment-{tick}", "body": body, "createdAt": stamp,
            "author": {"login": login}}


def verdict(decision: str, head: str = HEAD, notes: str = "") -> str:
    return f'Verdict: {decision}\nHead: {head}\nNotes: "{notes}"'


def fleet(kind: str, head: str = HEAD[:7], v: str = "1", u: str = "1", detail: str = "routine") -> str:
    return f"Fleet: {kind}\nHead: {head}\nScores: V={v} U={u}\nDetail: {detail}"


def legacy(kind: str, head: str = HEAD[:7], v: str = "1", u: str = "1", detail: str = "routine") -> str:
    return f"Fleet: {kind} · Head: {head} · V={v} U={u} · {detail}"


def test_checks() -> None:
    code, out, calls = gate([main_reply(pull())])
    check(code == 0 and out.get("allow") is True and out.get("reasons") == [], f"a ready pull request should be allowed: {code} {out}")
    check(len(calls) == 1 and ["-F", "pr=7"] == calls[0][-2:], f"a green read needs one call with pr as an integer: {calls}")
    check(out.get("head") == HEAD, f"the head should be reported: {out}")

    bots = [run_check("Tests Status"), run_check("CodeRabbit", None, "QUEUED"), status_context("GitGuardian", "FAILURE")]
    code, out, _ = gate([main_reply(pull(head_checks=bots))])
    check(code == 0, f"optional checks failing or queued should not deny: {code} {out}")
    listed = out.get("checks", {})
    check(listed.get("optional_failed") == ["GitGuardian"] and listed.get("optional_running") == ["CodeRabbit"],
          f"optional checks that failed or are running should be listed: {out}")

    running = [run_check("Tests Status", None, "IN_PROGRESS")]
    code, out, _ = gate([main_reply(pull(head_checks=running))])
    check(code == 3 and any("Tests Status" in r and "running" in r for r in out.get("reasons", [])), f"a running required check denies: {code} {out}")
    code, out, _ = gate([main_reply(pull(head_checks=[run_check("lint")]))])
    check(code == 3 and any("Tests Status" in r and "not reported" in r for r in out.get("reasons", [])), f"a missing required check denies: {code} {out}")
    code, out, _ = gate([main_reply(pull(head_checks=[run_check("Tests Status", "FAILURE")]))])
    check(code == 3 and any("Tests Status" in r and "failed" in r for r in out.get("reasons", [])), f"a failed required check denies: {code} {out}")

    shared = [run_check("Tests Status"), status_context("Tests Status", "FAILURE")]
    code, out, _ = gate([main_reply(pull(head_checks=shared))])
    check(code == 3, f"a check run and a status sharing a required name must each pass: {code} {out}")
    shared = [run_check("Tests Status"), status_context("Tests Status", "PENDING")]
    code, out, _ = gate([main_reply(pull(head_checks=shared))])
    check(code == 3, f"a status still running beside a passed run of the same required name denies: {code} {out}")
    twins = [run_check("Tests Status"), run_check("Tests Status", None, "IN_PROGRESS")]
    code, out, _ = gate([main_reply(pull(head_checks=twins))])
    check(code == 3 and any("Tests Status" in r and "running" in r for r in out.get("reasons", [])), f"a run still running beside a passed run of the same required name denies: {code} {out}")
    code, out, _ = gate([main_reply(pull(head_checks=twins + [run_check("docs"), run_check("docs", None, "IN_PROGRESS")]))])
    check(out.get("checks", {}).get("optional_running") == ["docs"], f"an optional run still running beside a passed twin stays listed: {code} {out}")

    none = {"refUpdateRule": None, "rules": {"pageInfo": {"hasNextPage": False}, "nodes": []}}
    loose = [run_check("build", "FAILURE"), run_check("docs", None, "IN_PROGRESS")]
    code, out, _ = gate([main_reply(pull(baseRef=none, head_checks=loose))])
    check(code == 0 and out["checks"].get("optional_failed") == ["build"], f"with nothing required, failures are listed, not denied: {code} {out}")
    code, out, _ = gate([main_reply(pull(baseRef=none, head_checks=[]))])
    check(code == 3 and any("no checks" in r for r in out.get("reasons", [])), f"with nothing required, a head with no checks denies: {code} {out}")

    classic = {"refUpdateRule": {"requiredStatusCheckContexts": ["ci/build"]}, "rules": {"pageInfo": {"hasNextPage": False}, "nodes": []}}
    code, out, _ = gate([main_reply(pull(baseRef=classic))])
    check(code == 3 and any("ci/build" in r for r in out.get("reasons", [])), f"a classic required check that never reported denies: {code} {out}")
    check(out.get("checks", {}).get("required") == ["ci/build"], f"required checks should be reported: {out}")
    both = {"refUpdateRule": {"requiredStatusCheckContexts": ["ci/build"]}, "rules": {"pageInfo": {"hasNextPage": False}, "nodes": [ruleset("Tests Status")]}}
    code, out, _ = gate([main_reply(pull(baseRef=both, head_checks=[run_check("Tests Status"), status_context("ci/build", "SUCCESS")]))])
    check(code == 0 and out["checks"].get("required") == ["Tests Status", "ci/build"], f"classic and ruleset checks are joined: {code} {out}")

    code, out, _ = gate([main_reply(pull(mergeable="CONFLICTING"))])
    conflict = out.get("reasons", [])
    check(code == 3 and any("conflict" in r for r in conflict), f"a conflicting pull request denies: {code} {out}")
    code, out, _ = gate([main_reply(pull(mergeable="UNKNOWN"))])
    check(code == 3 and any("unknown" in r for r in out.get("reasons", [])) and out.get("reasons") != conflict,
          f"unknown mergeability denies with its own reason: {code} {out}")

    first = conn([{"isResolved": True}] * 100, "t1")
    code, out, calls = gate([main_reply(pull(reviewThreads=first)), page_reply("reviewThreads", [{"isResolved": False}])])
    check(code == 3 and any("thread" in r for r in out.get("reasons", [])), f"an unresolved thread on the second page denies: {code} {out}")
    check(len(calls) == 2 and "after=t1" in calls[1], f"the second page should be read from the cursor: {calls}")
    code, out, _ = gate([main_reply(pull(reviewThreads=first)), page_reply("reviewThreads", [{"isResolved": True}])])
    check(code == 0, f"resolved threads across pages allow: {code} {out}")

    code, out, _ = gate([main_reply(pull())], judged=OLD)
    check(code == 3 and any("judged head" in r for r in out.get("reasons", [])), f"a head that is not the judged head denies: {code} {out}")
    code, out, _ = gate([main_reply(pull())], judged=HEAD.upper())
    check(code == 0, f"an uppercase judged head should match: {code} {out}")

    code, out, _ = gate([main_reply(pull(reviewThreads=first, comments=conn([], "c1"))), page_reply("reviewThreads", []),
                         page_reply("comments", [], head=OLD)])
    check(code == 1, f"a head that moves between pages fails closed: {code} {out}")
    code, out, _ = gate([main_reply(pull(reviewThreads=first)), {"stderr": "HTTP 502\n", "exit": 1}])
    check(code == 1 and out.get("allow") is False, f"a failed second page fails closed: {code} {out}")
    code, out, _ = gate([main_reply(pull(head_oid=OLD))])
    check(code == 1, f"a head that moved while read fails closed: {code} {out}")
    code, out, _ = gate([main_reply(pull(head_more=True))])
    check(code == 1, f"a head with more than 100 checks fails closed: {code} {out}")
    code, out, _ = gate([main_reply(pull(baseRef={"refUpdateRule": None, "rules": {"pageInfo": {"hasNextPage": True}, "nodes": []}}))])
    check(code == 1, f"more base rules than one page fails closed: {code} {out}")
    refused = {"stdout": json.dumps({"data": None, "errors": [{"type": "FORBIDDEN", "message": "rules"}]}), "exit": 1}
    code, out, _ = gate([refused])
    check(code == 1 and out.get("allow") is False, f"a refused rules read fails closed: {code} {out}")
    code, out, _ = gate([main_reply(pull(baseRef=None))])
    check(code == 1, f"a base branch that cannot be read fails closed: {code} {out}")
    code, out, _ = gate([{"stderr": "HTTP 401: Bad credentials\n", "exit": 1}])
    check(code == 1 and "Bad credentials" in " ".join(out.get("reasons", [])), f"a failed read fails closed: {code} {out}")
    code, out, _ = gate([{"stdout": "not json", "exit": 0}])
    check(code == 1, f"an unreadable reply fails closed: {code} {out}")
    code, out, _ = gate([not_found("Could not resolve to a PullRequest with the number of 7.")])
    check(code == 3 and out.get("allow") is False, f"a missing pull request denies: {code} {out}")


def test_red_main() -> None:
    green = [run_check("test"), status_context("deploy", "SUCCESS")]
    code, out, calls = gate([main_reply(pull(), green)])
    check(code == 0 and out.get("red_main") == {"allow": True, "red": False, "tip": TIP}, f"a green tip lets the pull request merge: {code} {out}")
    check(len(calls) == 1, f"a green tip needs no compare read: {calls}")
    running = [run_check("test", None, "IN_PROGRESS"), status_context("deploy", "PENDING")]
    code, out, _ = gate([main_reply(pull(), running)])
    check(code == 0 and out["red_main"].get("red") is False, f"tip checks still running are not red: {code} {out}")

    red = [run_check("test", "FAILURE"), status_context("lint", "ERROR"), run_check("docs")]
    fixed = [run_check("Tests Status"), run_check("test"), status_context("lint", "SUCCESS")]
    code, out, calls = gate([main_reply(pull(head_checks=fixed), red), compare_reply("AHEAD")])
    check(code == 0 and out["red_main"].get("repair") is True, f"the repair merges on a red tip: {code} {out}")
    check(out["red_main"].get("failed") == ["lint", "test"], f"the tip's failed checks are listed: {out}")
    check(len(calls) == 2 and f"head={HEAD}" in calls[1], f"the repair compares the head with the tip: {calls}")

    code, out, _ = gate([main_reply(pull(head_checks=fixed), red), compare_reply("AHEAD", tip="d" * 40)])
    check(code == 1, f"a default branch that moved between reads fails closed: {code} {out}")
    for status in ("DIVERGED", "BEHIND"):
        code, out, _ = gate([main_reply(pull(head_checks=fixed), red), compare_reply(status)])
        check(code == 3 and "does not contain the red tip" in out["red_main"].get("reason", "")
              and out["red_main"].get("allow") is False, f"a head {status} the red tip is not the repair: {code} {out}")
        check(any("red main" in r for r in out.get("reasons", [])), f"a red-main refusal is a reason: {out}")

    half = [run_check("Tests Status"), run_check("test"), status_context("lint", "FAILURE")]
    code, out, _ = gate([main_reply(pull(head_checks=half), red), compare_reply("AHEAD")])
    check(code == 3 and out["red_main"].get("reason") == "head has not passed: lint", f"a head still failing a red check is locked: {code} {out}")
    code, out, _ = gate([main_reply(pull(head_checks=[run_check("Tests Status"), run_check("test")]), red), compare_reply("AHEAD")])
    check(code == 3 and "lint" in out["red_main"].get("reason", ""), f"a red check missing on the head is locked: {code} {out}")

    dup = [run_check("test"), run_check("test", "FAILURE")]
    code, out, _ = gate([main_reply(pull(head_checks=[run_check("Tests Status")]), dup), compare_reply("AHEAD")])
    check(code == 3 and out["red_main"].get("failed") == ["test"], f"a failure beside a same-named pass is still red: {code} {out}")
    mixed = [run_check("test", "FAILURE")]
    code, out, _ = gate([main_reply(pull(head_checks=[run_check("Tests Status"), status_context("test", "SUCCESS")]), mixed),
                         compare_reply("AHEAD")])
    check(code == 3 and out["red_main"].get("reason") == "head has not passed: test",
          f"a passing status must not clear a failed check run of the same name: {code} {out}")
    code, out, calls = gate([main_reply(pull(head_checks=fixed), red)], judged=OLD)
    check(code == 3 and "judged head" in out["red_main"].get("reason", "") and len(calls) == 1,
          f"a repair must be the judged head: {code} {out} {calls}")
    code, out, _ = gate([main_reply(pull(head_checks=fixed), red), compare_reply("AHEAD")], judged=HEAD.upper())
    check(code == 0 and out["red_main"].get("repair") is True, f"an uppercase judged head should match: {code} {out}")
    big = main_reply(pull())
    payload = json.loads(big["stdout"])
    payload["data"]["repository"]["defaultBranchRef"]["target"] = commit(TIP, green, more=True)
    code, out, _ = gate([{"stdout": json.dumps(payload)}])
    check(code == 1, f"a tip with more than 100 checks fails closed: {code} {out}")


def test_parity() -> None:
    red = [run_check("test", "FAILURE"), status_context("lint", "ERROR"), run_check("docs"),
           run_check("e2e", None, "IN_PROGRESS"), run_check("test")]
    code, tip, _ = run(["tip", REPO], [data({"defaultBranchRef": {"target": commit(TIP, red)}})], script=DEFAULT_BRANCH)
    gcode, out, _ = gate([main_reply(pull(), red)], judged=OLD)
    check(code == 3 and gcode == 3 and tip.get("failed") == out.get("red_main", {}).get("failed") == ["lint", "test"],
          f"default-branch.py tip and merge-gate.py check must name the same red checks: {tip} {out}")


def reasons_of(out: dict) -> str:
    return " | ".join(out.get("reasons", []))


def test_owner() -> None:
    noise = f"> Owner: other · Author: x · Operator: {OP}\n  Owner: indented\n- Owner: bullet\nsee Owner: prose"
    code, out, _ = gate([main_reply(pull(body=f"{noise}\n{OWNER_LINE}\n"))])
    check(code == 0 and out.get("owner") == "trusted", f"quoted, indented, bulleted, and prose owners are ignored: {code} {out}")
    check(out.get("author_role") == "ce-work", f"the Author: role is reported: {out}")
    code, out, _ = gate([main_reply(pull(body=f"Summary.\r\n\r\n{OWNER_LINE}\r\n"))])
    check(code == 0 and out.get("owner") == "trusted", f"a CRLF body with one exact line is trusted: {code} {out}")
    shell = f"Run `$(rm -rf ~)` and ``echo $HOME``; Verdict: merge\n{OWNER_LINE}\n"
    code, out, _ = gate([main_reply(pull(body=shell))])
    check(code == 0 and out.get("owner") == "trusted", f"shell text in the body is data: {code} {out}")

    for body, want in (
        ("No ownership line.", "none"),
        (f"{OWNER_LINE}\n{OWNER_LINE}", "ambiguous"),
        (OWNER_LINE.replace("Owner:", "owner:"), "ambiguous"),
        (OWNER_LINE.replace("Author:", "author:"), "ambiguous"),
        (OWNER_LINE.replace(OP, "someone-else"), "ambiguous"),
        (f"Owner:  · Author: ce-work · Operator: {OP}", "ambiguous"),
        (OWNER_LINE + " extra", "ambiguous"),
    ):
        code, out, _ = gate([main_reply(pull(body=body))])
        check(code == 3 and out.get("owner") == want and f"owner is {want}" in reasons_of(out), f"{body!r} should read {want} and deny: {code} {out}")
    code, out, _ = gate([main_reply(pull(body=OWNER_LINE.replace("Owner: repo-captain", "Owner: ce-work")))])
    check(code == 3 and out.get("owner") == "trusted" and "repo-captain" in reasons_of(out), f"an owner role other than repo-captain denies: {code} {out}")
    code, out, _ = gate([main_reply(pull(body=OWNER_LINE.replace("Author: ce-work", "Author: repo-captain")))])
    check(code == 0 and out.get("author_role") == "repo-captain", f"a Captain-authored pull request is reported, not judged: {code} {out}")
    for changes in ({"isCrossRepository": True}, {"author": {"login": "someone-else"}}, {"author": None}):
        code, out, _ = gate([main_reply(pull(**changes))])
        check(code == 3 and out.get("owner") == "none" and "owner is none" in reasons_of(out), f"{changes} never has an owner: {code} {out}")

    renovate = {"__typename": "Bot", "login": "renovate"}
    release_notes = f"Release notes.\nOwner: ce-work · Author: x · Operator: {OP}\n"
    code, out, calls = gate([main_reply(pull(author=renovate, body=release_notes))])
    check(code == 0 and out.get("owner") == "dependency-bot", f"Renovate needs no owner, and its body cannot name one: {code} {out}")
    check("author { __typename login }" in " ".join(calls[0]), f"the gate must ask GitHub what kind of account opened it: {calls}")
    for changes, want in (
        ({"author": {"__typename": "User", "login": "renovate"}}, "owner is none"),
        ({"author": {"__typename": "Bot", "login": "other-app"}}, "owner is none"),
        ({"author": renovate, "isCrossRepository": True}, "owner is none"),
        ({"author": renovate, "head_checks": [run_check("Tests Status", "FAILURE")]}, "Tests Status failed"),
        ({"author": renovate, "comments": conn([comment(verdict("request changes"))])}, "changes requested"),
    ):
        code, out, _ = gate([main_reply(pull(**changes))])
        check(code == 3 and want in reasons_of(out), f"{changes} should deny with {want!r}: {code} {out}")


def test_verdicts() -> None:
    def verdict_gate(*bodies: str | dict, events: list | None = None) -> tuple[int, dict]:
        comments = [b if isinstance(b, dict) else comment(b) for b in bodies]
        code, out, _ = gate([main_reply(pull(comments=conn(comments), timelineItems=conn(events or [])))])
        out.setdefault("verdict", {})
        return code, out

    code, out = verdict_gate()
    check(code == 0 and out.get("verdict", {}).get("state") == "none", f"no verdict is reported as none: {code} {out}")
    code, out = verdict_gate(verdict("merge"), verdict("request changes", OLD))
    check(code == 3 and "changes requested" in reasons_of(out) and out["verdict"].get("state") == "request-changes",
          f"a newest request changes at any head denies: {code} {out}")
    code, out = verdict_gate(verdict("request changes"), verdict("merge"))
    check(code == 0 and out["verdict"].get("state") == "merge-current", f"an older request changes does not decide: {code} {out}")
    code, out = verdict_gate(verdict("merge"), comment(verdict("request changes"), "someone-else"))
    check(code == 0 and out["verdict"].get("state") == "merge-current", f"another login's verdict is ignored: {code} {out}")
    code, out = verdict_gate(verdict("merge", OLD))
    check(code == 0 and out["verdict"].get("state") == "merge-earlier" and out["verdict"].get("head") == OLD,
          f"a merge verdict at an earlier head is reported: {code} {out}")

    malformed = (
        verdict("request changes") + "\nExtra: line",
        verdict("request changes", HEAD[:12]),
        verdict("request changes").replace("Verdict:", "verdict:"),
        "\n" + verdict("request changes"),
        "```\n" + verdict("request changes") + "\n```",
        verdict("request changes").replace("Verdict: request changes", "**Verdict: request changes**"),
        "I looked at this again.\n" + verdict("request changes"),
        "> " + verdict("request changes").replace("\n", "\n> "),
        "- " + verdict("request changes"),
        "## " + verdict("request changes"),
        "1. " + verdict("request changes"),
        verdict("request changes").replace("Verdict:", "**Verdict**:"),
        verdict("request changes").replace("Verdict:", "Verdict :"),
        "- [ ] " + verdict("request changes"),
        "- [x] " + verdict("request changes"),
        "| " + verdict("request changes"),
    )
    for body in malformed:
        code, out = verdict_gate(body)
        check(code == 3 and "malformed" in reasons_of(out) and len(out.get("malformed", [])) == 1,
              f"{body!r} is a malformed verdict and denies: {code} {out}")
        code, out = verdict_gate(verdict("merge"), body)
        check(code == 3 and "malformed" in reasons_of(out), f"{body!r} after a valid verdict denies: {code} {out}")
    code, out = verdict_gate(malformed[0], verdict("merge"))
    check(code == 0 and len(out.get("malformed", [])) == 1, f"a valid verdict after a malformed one clears it: {code} {out}")
    code, out = verdict_gate(verdict("merge"), "Fleet: hold\nHead: zz\nScores: V=1 U=1\nDetail: x")
    check(code == 0 and out["verdict"].get("spent") is False and out.get("malformed", [{}])[0].get("like") == "fleet",
          f"a malformed receipt never denies and spends nothing: {code} {out}")
    code, out = verdict_gate(verdict("merge"), "```\n" + fleet("hold") + "\n```")
    check(code == 0 and out["verdict"].get("spent") is False and out.get("malformed", [{}])[0].get("like") == "fleet",
          f"a fenced receipt is a malformed receipt: {code} {out}")
    code, out = verdict_gate(verdict("merge"), comment("Verdict: merge looks good", "someone-else"))
    check(code == 0 and not out.get("malformed"), f"another login's malformed text is ignored: {code} {out}")
    newer, older = comment(verdict("request changes"), at=LATE), comment(verdict("merge"), at=EARLY)
    code, out = verdict_gate(newer, older)
    check(code == 3 and out["verdict"].get("state") == "request-changes",
          f"the newest verdict by createdAt decides, whatever the API order: {code} {out}")

    code, out = verdict_gate(verdict("merge"), fleet("hold", detail="retargeted"))
    check(code == 0 and out["verdict"].get("spent") is True, f"a later four-line receipt spends the verdict: {code} {out}")
    code, out = verdict_gate(verdict("merge"), legacy("auto-merge"))
    check(code == 0 and out["verdict"].get("spent") is True, f"a later legacy receipt spends the verdict: {code} {out}")
    code, out = verdict_gate(fleet("hold"), verdict("merge"))
    check(code == 0 and out["verdict"].get("spent") is False, f"a receipt before the verdict spends nothing: {code} {out}")

    code, out = verdict_gate(verdict("merge"), events=[{"createdAt": LATE}])
    check(code == 0 and out["verdict"].get("base_changed_after_verdict") is True, f"a later base change is reported: {code} {out}")
    code, out = verdict_gate(verdict("merge"), events=[{"createdAt": EARLY}])
    check(code == 0 and out["verdict"].get("base_changed_after_verdict") is False, f"an earlier base change is not: {code} {out}")

    older = [comment(verdict("merge"))] + [comment(f"note {n}") for n in range(99)]
    newer = [comment(f"note {n}") for n in range(49)] + [comment(verdict("request changes"))]
    replies = [main_reply(pull(comments=conn(older, "c1"))), page_reply("comments", newer)]
    code, out, calls = gate(replies)
    check(code == 3 and out.get("verdict", {}).get("state") == "request-changes" and len(calls) == 2,
          f"the newest verdict on the second page of comments decides: {code} {out}")
    code, out, _ = gate([main_reply(pull(comments=conn(older, "c1"))), {"stderr": "HTTP 502\n", "exit": 1}])
    check(code == 1, f"a comment page that fails to load fails closed: {code} {out}")
    _, _, calls = gate([main_reply(pull())])
    check(bool(calls) and "reviews(" not in calls[0][4] and "latestReviews" not in calls[0][4], "verdicts are read only from top-level comments")


def authority(*bodies: str | dict, state: str = "MERGED", replies: list | None = None) -> tuple[int, dict]:
    comments = [b if isinstance(b, dict) else comment(b) for b in bodies]
    reply = data({"pullRequest": {"state": state, "headRefOid": HEAD, "comments": conn(comments)}})
    code, out, _ = run(["authority", REPO, "7", "--operator", OP], replies or [reply])
    return code, out


def test_authority() -> None:
    def passes(bodies: tuple, want: bool, message: str) -> dict:
        code, out = authority(*bodies)
        check(code == (0 if want else 3) and out.get("authority") is want, f"{message}: {code} {out}")
        return out

    passes((verdict("merge"), verdict("request changes", OLD)), False, "a newest request changes fails authority")
    passes((verdict("request changes"),), False, "a request changes at the merged head fails authority")
    passes((verdict("request changes", OLD), fleet("auto-merge")), False, "a receipt never clears a request changes")
    passes((verdict("request changes"), verdict("merge")), True, "an older request changes then a merge verdict passes")
    merge = comment(verdict("merge"))
    out = passes((merge,), True, "a merge verdict at the merged head passes")
    check(out.get("deciding") == merge["url"], f"the deciding comment is named: {out}")
    passes((verdict("merge"), fleet("hold")), False, "a newer hold supersedes a merge verdict at the merged head")
    passes((verdict("merge"), fleet("hold"), fleet("auto-merge")), True, "a matching auto-merge after the hold passes")
    passes((verdict("merge"), fleet("hold"), fleet("auto-merge", OLD[:7])), False, "a mismatched auto-merge after the hold fails")
    passes((verdict("merge"), fleet("hold"), fleet("auto-merge"), fleet("hold")), False, "a hold after that auto-merge fails")
    passes((verdict("merge"), fleet("hold"), fleet("verdict-delta")), False, "a verdict-delta never clears a hold on a merge verdict at the merged head")
    newer, older = comment(verdict("request changes"), at=LATE), comment(verdict("merge"), at=EARLY)
    passes((newer, older), False, "the newest verdict by createdAt decides authority, whatever the API order")

    passes((verdict("merge", OLD), fleet("verdict-delta", v="1", u="2")), True, "a routine verdict-delta after an earlier-head verdict passes")
    passes((verdict("merge", OLD), fleet("verdict-delta", HEAD, "1", "2")), True, "a full-head verdict-delta passes")
    passes((verdict("merge", OLD), fleet("verdict-delta", v="2", u="2")), False, "a verdict-delta with V x U of 4 fails")
    passes((verdict("merge", OLD), fleet("verdict-delta", v="?", u="1")), False, "a verdict-delta with an unread score fails")
    passes((verdict("merge", OLD), fleet("verdict-delta", HEAD[:6], "1", "1")), False, "a 6-character head prefix fails")
    passes((verdict("merge", OLD), fleet("verdict-delta", OLD[:7], "1", "1")), False, "a mismatched head prefix fails")
    passes((verdict("merge", OLD), fleet("auto-merge")), True, "an auto-merge after an earlier-head verdict passes")
    passes((verdict("merge", OLD), fleet("verdict-delta"), fleet("hold")), False, "a newer hold after the verdict-delta fails")
    passes((verdict("merge", OLD),), False, "an earlier-head verdict with no receipt fails")
    passes((fleet("verdict-delta"), verdict("merge", OLD)), False, "a receipt before the earlier-head verdict does not count")

    passes((fleet("auto-merge"),), True, "with no verdict, a matching auto-merge passes")
    passes((), False, "with no verdict and no receipt, authority fails")
    passes((fleet("auto-merge"), fleet("hold")), False, "with no verdict, a newer hold fails")
    passes((fleet("verdict-delta"),), False, "with no verdict, a verdict-delta is not enough")

    passes((legacy("auto-merge"),), True, "a legacy auto-merge receipt passes")
    passes((verdict("merge", OLD), legacy("verdict-delta", v="1", u="2")), True, "a legacy verdict-delta passes")
    passes((verdict("merge"), legacy("hold"), legacy("auto-merge")), True, "a legacy hold then auto-merge passes")
    passes((verdict("merge"), legacy("hold")), False, "a legacy hold supersedes the verdict")

    passes((comment(fleet("auto-merge"), "someone-else"),), False, "another login's receipt is ignored")
    passes((verdict("merge"), comment(verdict("request changes"), "someone-else")), True, "another login's verdict is ignored")
    passes((verdict("merge"), comment(fleet("hold"), "someone-else")), True, "another login's hold is ignored")

    for bad in ("Verdict: request changes", "Fleet: hold", "verdict: merge\nHead: abc"):
        before = passes((bad, verdict("merge")), True, f"a malformed {bad!r} before the deciding verdict changes nothing")
        after = passes((verdict("merge"), bad), True, f"a malformed {bad!r} after the deciding verdict changes nothing")
        check(len(before.get("malformed", [])) == 1 and len(after.get("malformed", [])) == 1, f"malformed comments are listed: {before} {after}")
        passes((fleet("auto-merge"), bad), True, f"a malformed {bad!r} with no verdict changes nothing")

    code, out = authority(verdict("merge"), state="OPEN")
    check(code == 3 and "not merged" in reasons_of(out), f"an open pull request fails authority: {code} {out}")
    first = [comment(verdict("merge", OLD))] + [comment(f"note {n}") for n in range(99)]
    page = data({"pullRequest": {"headRefOid": HEAD, "comments": conn([comment(fleet("auto-merge"))])}})
    head = data({"pullRequest": {"state": "MERGED", "headRefOid": HEAD, "comments": conn(first, "c1")}})
    code, out = authority(replies=[head, page])
    check(code == 0, f"a receipt on the second page of comments counts: {code} {out}")
    code, out = authority(replies=[head, {"stderr": "HTTP 502\n", "exit": 1}])
    check(code == 1 and out.get("authority") is False, f"a comment page that fails to load fails closed: {code} {out}")
    code, out = authority(replies=[not_found("Could not resolve to a PullRequest with the number of 7.")])
    check(code == 3 and out.get("authority") is False, f"a missing pull request fails authority: {code} {out}")


def test_every_reason() -> None:
    comments = conn([comment(verdict("request changes")), comment("verdict: merge")])
    pr = pull(author={"login": "someone-else"}, mergeable="CONFLICTING", reviewThreads=conn([{"isResolved": False}]),
              head_checks=[run_check("Tests Status", "FAILURE")], comments=comments)
    code, out, _ = gate([main_reply(pr, [run_check("test", "FAILURE")])], judged=OLD)
    want = ("judged head", "required check Tests Status failed", "conflicts", "unresolved review thread", "red main",
            "owner is none", "changes requested", "malformed verdict")
    missing = [w for w in want if w not in reasons_of(out)]
    check(code == 3 and not missing and len(out.get("reasons", [])) == len(want),
          f"a check that trips every denial lists each reason, missing {missing}: {code} {out}")


def test_operator_handles() -> None:
    """Any login GitHub hands back is matched verbatim, whatever GitHub's username rules."""
    long_emu = "a" * 35 + "_enterprise"
    for login in ("user_corp", long_emu, "app[bot]", "a--b", "first.last", "a", "User_Corp"):
        body = f"Summary.\n\nOwner: repo-captain · Author: ce-work · Operator: {login}\n"
        pr = pull(author={"login": login}, body=body, comments=conn([comment(verdict("merge"), login)]))
        code, out, _ = run(["check", REPO, "7", HEAD, "--operator", login], [main_reply(pr)])
        check(code == 0 and out.get("allow") is True and out.get("owner") == "trusted"
              and (out.get("verdict") or {}).get("state") == "merge-current",
              f"check should trust operator {login!r} and read its verdict: {code} {out}")
    for login, receipt in (("user_corp", verdict("merge")), (long_emu, verdict("merge")), ("app[bot]", fleet("auto-merge"))):
        reply = data({"pullRequest": {"state": "MERGED", "headRefOid": HEAD, "comments": conn([comment(receipt, login)])}})
        code, out, _ = run(["authority", REPO, "7", "--operator", login], [reply])
        check(code == 0 and out.get("authority") is True, f"authority should pass for operator {login!r}: {code} {out}")

    body = "Summary.\n\nOwner: repo-captain · Author: ce-work · Operator: user_corp\n"
    pr = pull(author={"login": "user_corp"}, body=body)
    code, out, _ = run(["check", REPO, "7", HEAD, "--operator", "User_Corp"], [main_reply(pr)])
    check(code == 3 and out.get("owner") == "none", f"the operator login keeps its exact case: {code} {out}")


def test_arguments() -> None:
    for bad in (
        ["check", REPO, "7", HEAD],
        ["check", REPO, "7", "abc1234", "--operator", OP],
        ["check", "octo", "7", HEAD, "--operator", OP],
        ["authority", REPO, "7"],
        ["authority", REPO, "x", "--operator", OP],
    ):
        code, _, calls = run(bad, [])
        check(code == 2 and not calls, f"{bad} should be refused before any read: {code} {calls}")

    unsafe = ("", "-bad", "_corp", "[bot]", ".bad", "octo op", " octo", "octo ", "octo\top", "octo\n", "\nocto",
              "$(id)", "`id`", "octo;id", "octo|id", "octoé", "octo\u00a0op")
    for command in (["check", REPO, "7", HEAD], ["authority", REPO, "7"]):
        # The --operator=VALUE form hands a leading `-` to the login check instead of argparse.
        for operator in (["--operator", "-bad"], *(["--operator=" + login] for login in unsafe)):
            code, _, calls = run([*command, *operator], [])
            check(code == 2 and not calls, f"{[*command, *operator]} should be refused before any read: {code} {calls}")


def test_source() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    check(os.access(SCRIPT, os.X_OK), "merge-gate.py is not executable")
    check(source.startswith("#!/usr/bin/env python3\n"), "merge-gate.py lacks the python3 shebang")
    check("mutation" not in source.lower(), "merge-gate.py mentions a GraphQL mutation")
    tree = ast.parse(source)
    imports = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    imports |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    allowed = {"__future__", "argparse", "json", "re", "subprocess", "sys"}
    check(imports <= allowed, f"merge-gate.py imports outside its stdlib allowlist: {sorted(imports - allowed)}")
    runs = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "run"]
    check(len(runs) == 1, f"merge-gate.py should call subprocess.run in one place, found {len(runs)}")
    docstring = tree.body[0].value if tree.body and isinstance(tree.body[0], ast.Expr) else None
    strings = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and n is not docstring]
    check(not any(word in s for s in strings for word in ("pr merge", "pr edit", "pr comment", "--method")),
          "merge-gate.py names a write command")


TESTS = [test_checks, test_red_main, test_parity, test_owner, test_verdicts, test_authority, test_every_reason,
         test_operator_handles, test_arguments, test_source]


def main() -> int:
    if not SCRIPT.exists():
        print(f"merge-gate: missing {SCRIPT.relative_to(REPO_ROOT)}", file=sys.stderr)
        return 1
    for test in TESTS:
        test()
    for failure in FAILURES:
        print(f"FAIL: {failure}", file=sys.stderr)
    if FAILURES:
        return 1
    print("merge-gate: all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
