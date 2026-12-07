#!/usr/bin/env python3
"""Answer read-only questions about a repository's default branch.

tip OWNER/REPO
    Is the default branch's tip free of failed checks? Checks still running
    count as not failed.
gate OWNER/REPO PR HEAD
    The red-main lock: may the Captain merge or enqueue pull request PR at
    HEAD, the full head SHA it judged? Yes while the tip has no failed check.
    While it has one, yes only for the repair: a judged head that contains the
    red tip and passes every check that failed there, whoever broke it.
landed OWNER/REPO REF
    Closing evidence: did commit REF (7 to 40 hex digits), or pull request #N,
    land on the default branch? A pull request merged into any other branch,
    such as a stack parent, has not.

Exit 0: yes. Exit 3: no, with the reason in the JSON line on stdout.
Exit 1: GitHub could not be read; treat it as no.
Adapted from the main_reasons and evidence_reasons checks in Compound
Engineering's afg skill.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys

YES, UNREAD, NO = 0, 1, 3
PASSED = {"SUCCESS", "NEUTRAL", "SKIPPED"}
WAITING = {"PENDING", "EXPECTED"}
CONTEXTS = """contexts(first: 100) { pageInfo { hasNextPage } nodes { __typename
  ... on CheckRun { name status conclusion } ... on StatusContext { context state } } }"""
TIP = f"""
query($owner: String!, $name: String!) {{
  repository(owner: $owner, name: $name) {{
    defaultBranchRef {{ target {{ ... on Commit {{ oid statusCheckRollup {{ {CONTEXTS} }} }} }} }}
  }}
}}
"""
GATE = f"""
query($owner: String!, $name: String!, $pr: Int!) {{
  repository(owner: $owner, name: $name) {{
    defaultBranchRef {{ target {{ ... on Commit {{ oid statusCheckRollup {{ {CONTEXTS} }} }} }} }}
    pullRequest(number: $pr) {{
      headRefOid commits(last: 1) {{ nodes {{ commit {{ oid statusCheckRollup {{ {CONTEXTS} }} }} }} }}
    }}
  }}
}}
"""
COMPARE = """
query($owner: String!, $name: String!, $head: String!) {
  repository(owner: $owner, name: $name) {
    defaultBranchRef { name target { oid } compare(headRef: $head) { status } }
  }
}
"""
MERGED = """
query($owner: String!, $name: String!, $pr: Int!) {
  repository(owner: $owner, name: $name) {
    defaultBranchRef { name } pullRequest(number: $pr) { state baseRefName }
  }
}
"""


class Unread(Exception):
    """GitHub did not answer, or answered only in part."""


class Missing(Exception):
    """GitHub answered that the commit or pull request does not exist."""


def graphql(query: str, **fields) -> dict:
    args = ["gh", "api", "graphql", "-f", f"query={query}"]
    for key, value in fields.items():
        args += ["-F" if isinstance(value, int) else "-f", f"{key}={value}"]
    try:
        done = subprocess.run(args, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Unread(f"gh did not run: {error}") from error
    try:
        reply = json.loads(done.stdout or "null")
    except ValueError:
        reply = None
    errors = reply.get("errors") if isinstance(reply, dict) else None
    if errors and all(e.get("type") == "NOT_FOUND" for e in errors):
        raise Missing(errors[0].get("message", "not found"))
    if done.returncode or errors or not isinstance(reply, dict) or not reply.get("data"):
        raise Unread((done.stderr or done.stdout).strip()[:300] or "gh api graphql failed")
    return reply["data"]["repository"]


def checks(commit: dict) -> tuple[set, set]:
    """The commit's failed and passed checks as (type, name) pairs; a check still running is neither.

    A check run and a commit status may share a name, and each must pass on its own.
    """
    contexts = ((commit or {}).get("statusCheckRollup") or {}).get("contexts") or {}
    if (contexts.get("pageInfo") or {}).get("hasNextPage"):
        raise Unread("the commit has more than 100 checks")
    failed, passed = set(), set()
    for node in contexts.get("nodes") or []:
        if node.get("__typename") == "CheckRun":
            if node.get("status") == "COMPLETED":
                (passed if node.get("conclusion") in PASSED else failed).add(("CheckRun", node["name"]))
        elif node.get("state") not in WAITING:
            (passed if node.get("state") == "SUCCESS" else failed).add(("StatusContext", node["context"]))
    return failed, passed - failed


def names(found: set) -> list[str]:
    return sorted({name for _, name in found})


def red(target: dict) -> tuple[set, dict]:
    failed, _ = checks(target)
    if not failed:
        return failed, {"tip": target["oid"], "red": False}
    return failed, {"tip": target["oid"], "red": True, "failed": names(failed)}


def tip(owner: str, name: str) -> tuple[int, dict]:
    failed, found = red(graphql(TIP, owner=owner, name=name)["defaultBranchRef"]["target"])
    return (NO if failed else YES), found


def gate(owner: str, name: str, pr: int, judged: str) -> tuple[int, dict]:
    repo = graphql(GATE, owner=owner, name=name, pr=pr)
    target = repo["defaultBranchRef"]["target"]
    failed, found = red(target)
    if not failed:
        return YES, found
    head = (repo.get("pullRequest") or {}).get("headRefOid")
    if not head:
        return NO, {**found, "reason": f"pull request #{pr} was not found"}
    if head != judged:
        return NO, {**found, "reason": f"pull request #{pr} head {head} is not the judged head {judged}"}
    commits = repo["pullRequest"]["commits"]["nodes"]
    if not commits or commits[0]["commit"]["oid"] != head:
        raise Unread(f"pull request #{pr} head moved while it was read")
    _, passed = checks(commits[0]["commit"])
    branch = graphql(COMPARE, owner=owner, name=name, head=head)["defaultBranchRef"]
    if branch["target"]["oid"] != target["oid"]:
        raise Unread("the default branch moved while it was read")
    status = branch["compare"]["status"]
    if status not in ("AHEAD", "IDENTICAL"):
        return NO, {**found, "reason": f"head {head} does not contain the red tip"}
    unfixed = failed - passed
    if unfixed:
        return NO, {**found, "reason": "head has not passed: " + ", ".join(names(unfixed))}
    return YES, {**found, "repair": True}


def landed(owner: str, name: str, ref: str) -> tuple[int, dict]:
    if ref.startswith("#"):
        repo = graphql(MERGED, owner=owner, name=name, pr=int(ref[1:]))
        default, pull = repo["defaultBranchRef"]["name"], repo.get("pullRequest") or {}
        if pull.get("state") == "MERGED" and pull.get("baseRefName") == default:
            return YES, {"ref": ref, "landed": True}
        if pull.get("state") != "MERGED":
            return NO, {"ref": ref, "landed": False, "reason": f"pull request is {str(pull.get('state')).lower()}"}
        return NO, {"ref": ref, "landed": False, "reason": f"merged into {pull.get('baseRefName')}, not {default}"}
    branch = graphql(COMPARE, owner=owner, name=name, head=ref)["defaultBranchRef"]
    if branch["compare"]["status"] in ("BEHIND", "IDENTICAL"):
        return YES, {"ref": ref, "landed": True}
    return NO, {"ref": ref, "landed": False, "reason": f"{branch['name']} does not contain it"}


def ref_arg(value: str) -> str:
    if re.fullmatch(r"#[1-9][0-9]*|[0-9a-fA-F]{7,40}", value):
        return value.lower()
    raise argparse.ArgumentTypeError("give a commit SHA (7 to 40 hex digits) or a pull request as #N")


def head_arg(value: str) -> str:
    if re.fullmatch(r"[0-9a-fA-F]{40}", value):
        return value.lower()
    raise argparse.ArgumentTypeError("give the judged head as a full 40-digit commit SHA")


def repo_arg(value: str) -> tuple[str, str]:
    owner, _, name = value.partition("/")
    if owner and name and "/" not in name:
        return owner, name
    raise argparse.ArgumentTypeError("give the repository as OWNER/REPO")


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only checks of the default branch.")
    sub = parser.add_subparsers(dest="command", required=True)
    tip_parser = sub.add_parser("tip", help="is the default branch free of failed checks?")
    tip_parser.add_argument("repo", type=repo_arg)
    gate_parser = sub.add_parser("gate", help="may this pull request merge now at its judged head?")
    gate_parser.add_argument("repo", type=repo_arg)
    gate_parser.add_argument("pr", type=int)
    gate_parser.add_argument("head", type=head_arg)
    landed_parser = sub.add_parser("landed", help="is this commit or #pull request on the default branch?")
    landed_parser.add_argument("repo", type=repo_arg)
    landed_parser.add_argument("ref", type=ref_arg)
    args = parser.parse_args()
    owner, name = args.repo
    try:
        if args.command == "tip":
            code, result = tip(owner, name)
        elif args.command == "gate":
            code, result = gate(owner, name, args.pr, args.head)
        else:
            code, result = landed(owner, name, args.ref)
    except Missing as error:
        code, result = NO, {"reason": f"not found: {error}"}
    except (Unread, KeyError, TypeError) as error:
        code, result = UNREAD, {"reason": f"could not read GitHub: {error}"}
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
