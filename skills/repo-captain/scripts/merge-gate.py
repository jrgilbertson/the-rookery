#!/usr/bin/env python3
"""Answer, from GitHub alone, whether the Captain may merge a pull request now.

check OWNER/REPO PR HEAD --operator LOGIN
    May the Captain merge or enqueue pull request PR now at HEAD, the full
    head SHA it judged? Allow only when every one of these holds, and name
    every one that fails:
    - the pull request's current head is HEAD;
    - every check the base branch requires (by branch protection or ruleset)
      has reported on the head and passed. A check the base does not require
      never denies; one that failed or is still running is listed under
      optional_failed or optional_running for the Captain's ready test. When
      the base requires nothing, a head with no reported check denies;
    - GitHub reports the pull request mergeable (unknown mergeability denies
      with its own reason: retry at a later wake);
    - no review thread is unresolved;
    - red_main, the red-main lock: while the default branch's tip has a failed
      check, only the repair may land, a judged head that contains the red tip
      and passes every check that failed there, whoever broke it. Its result is
      reported on its own so the Captain can dequeue what the lock alone
      refuses.

The gate only reads GitHub. It never merges, labels, comments, or edits, and
`gh pr merge --match-head-commit` still guards the merge itself.

Exit 0: allow. Exit 3: deny, with every reason in the JSON line on stdout.
Exit 1: GitHub could not be read, or was read only in part; treat it as deny.
Exit 2: the arguments were refused before any read.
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
PAGED = {
    "reviewThreads": "reviewThreads(ARGS) { pageInfo { hasNextPage endCursor } nodes { isResolved } }",
    "comments": "comments(ARGS) { pageInfo { hasNextPage endCursor } nodes { url body createdAt author { login } } }",
    "timelineItems": "timelineItems(ARGS, itemTypes: [BASE_REF_CHANGED_EVENT]) "
    "{ pageInfo { hasNextPage endCursor } nodes { ... on BaseRefChangedEvent { createdAt } } }",
}
FIRST = {field: text.replace("ARGS", "first: 100") for field, text in PAGED.items()}
CHECK = f"""
query($owner: String!, $name: String!, $pr: Int!) {{
  repository(owner: $owner, name: $name) {{
    defaultBranchRef {{ target {{ ... on Commit {{ oid statusCheckRollup {{ {CONTEXTS} }} }} }} }}
    pullRequest(number: $pr) {{
      state isCrossRepository author {{ login }} body headRefOid mergeable
      baseRef {{
        refUpdateRule {{ requiredStatusCheckContexts }}
        rules(first: 100) {{ pageInfo {{ hasNextPage }} nodes {{
          parameters {{ ... on RequiredStatusChecksParameters {{ requiredStatusChecks {{ context }} }} }} }} }}
      }}
      commits(last: 1) {{ nodes {{ commit {{ oid statusCheckRollup {{ {CONTEXTS} }} }} }} }}
      {FIRST["reviewThreads"]}
      {FIRST["comments"]}
      {FIRST["timelineItems"]}
    }}
  }}
}}
"""
PAGE = """
query($owner: String!, $name: String!, $pr: Int!, $after: String!) {
  repository(owner: $owner, name: $name) { pullRequest(number: $pr) { headRefOid CONNECTION } }
}
"""
COMPARE = """
query($owner: String!, $name: String!, $head: String!) {
  repository(owner: $owner, name: $name) {
    defaultBranchRef { name target { oid } compare(headRef: $head) { status } }
  }
}
"""


class Unread(Exception):
    """GitHub did not answer, or answered only in part."""


class Missing(Exception):
    """GitHub answered that the pull request does not exist."""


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


def checks(commit: dict) -> tuple[set, set, set]:
    """The commit's failed, passed, and still-running checks as (type, name) pairs.

    A check run and a commit status may share a name, and each must pass on its own.
    """
    contexts = ((commit or {}).get("statusCheckRollup") or {}).get("contexts") or {}
    if (contexts.get("pageInfo") or {}).get("hasNextPage"):
        raise Unread("the commit has more than 100 checks")
    failed, passed, running = set(), set(), set()
    for node in contexts.get("nodes") or []:
        if node.get("__typename") == "CheckRun":
            if node.get("status") == "COMPLETED":
                (passed if node.get("conclusion") in PASSED else failed).add(("CheckRun", node["name"]))
            else:
                running.add(("CheckRun", node["name"]))
        elif node.get("state") not in WAITING:
            (passed if node.get("state") == "SUCCESS" else failed).add(("StatusContext", node["context"]))
        else:
            running.add(("StatusContext", node["context"]))
    return failed, passed - failed, running - failed - passed


def names(found: set) -> list[str]:
    return sorted({name for _, name in found})


def red(target: dict) -> tuple[set, dict]:
    failed, _, _ = checks(target)
    if not failed:
        return failed, {"tip": target["oid"], "red": False}
    return failed, {"tip": target["oid"], "red": True, "failed": names(failed)}


def read_pages(owner: str, name: str, pr: int, pull: dict, fields: list[str]) -> None:
    """Replace each paged connection in pull with all of its nodes, or raise Unread."""
    for field in fields:
        connection = pull[field]
        nodes, info = list(connection["nodes"]), connection["pageInfo"]
        while info["hasNextPage"]:
            if not info.get("endCursor"):
                raise Unread(f"{field} reported another page without a cursor")
            query = PAGE.replace("CONNECTION", PAGED[field].replace("ARGS", "first: 100, after: $after"))
            page = graphql(query, owner=owner, name=name, pr=pr, after=info["endCursor"])["pullRequest"]
            if page["headRefOid"] != pull["headRefOid"]:
                raise Unread(f"the pull request head moved while its {field} were read")
            nodes += page[field]["nodes"]
            info = page[field]["pageInfo"]
        pull[field] = nodes


def required(base: dict) -> set:
    """The check names the base branch requires, from branch protection and rulesets."""
    if not base:
        raise Unread("the base branch could not be read")
    rules = base["rules"]
    if rules["pageInfo"]["hasNextPage"]:
        raise Unread("the base branch has more than 100 rules")
    found = set((base.get("refUpdateRule") or {}).get("requiredStatusCheckContexts") or [])
    for rule in rules["nodes"]:
        for item in (rule.get("parameters") or {}).get("requiredStatusChecks") or []:
            found.add(item["context"])
    return found


def head_checks(base: dict, commit: dict) -> tuple[list[str], dict]:
    needed = required(base)
    failed, passed, running = checks(commit)
    reasons = []
    for check in sorted(needed):
        kinds = {kind for kind, name in failed | passed | running if name == check}
        if any((kind, check) in failed for kind in kinds):
            reasons.append(f"required check {check} failed")
        elif any((kind, check) in running for kind in kinds):
            reasons.append(f"required check {check} is still running")
        elif not kinds:
            reasons.append(f"required check {check} has not reported on the head")
    if not needed and not failed | passed | running:
        reasons.append("no checks reported on the head, and the base requires none")
    optional = {
        "required": sorted(needed),
        "optional_failed": [n for n in names(failed) if n not in needed],
        "optional_running": [n for n in names(running) if n not in needed],
    }
    return reasons, optional


def red_main(owner: str, name: str, target: dict, head: str, judged: str, passed: set) -> dict:
    """The red-main lock. While the tip is red, only the repair may land."""
    failed, found = red(target)
    if not failed:
        return {**found, "allow": True}
    if head != judged:
        return {**found, "allow": False, "reason": f"head {head} is not the judged head {judged}"}
    branch = graphql(COMPARE, owner=owner, name=name, head=head)["defaultBranchRef"]
    if branch["target"]["oid"] != target["oid"]:
        raise Unread("the default branch moved while it was read")
    if branch["compare"]["status"] not in ("AHEAD", "IDENTICAL"):
        return {**found, "allow": False, "reason": f"head {head} does not contain the red tip"}
    unfixed = failed - passed
    if unfixed:
        return {**found, "allow": False, "reason": "head has not passed: " + ", ".join(names(unfixed))}
    return {**found, "allow": True, "repair": True}


def check(owner: str, name: str, pr: int, judged: str, operator: str) -> tuple[int, dict]:
    repo = graphql(CHECK, owner=owner, name=name, pr=pr)
    pull = repo["pullRequest"]
    head = pull["headRefOid"]
    commits = pull["commits"]["nodes"]
    if not commits or commits[0]["commit"]["oid"] != head:
        raise Unread(f"pull request #{pr} head moved while it was read")
    read_pages(owner, name, pr, pull, ["reviewThreads", "comments", "timelineItems"])
    reasons = []
    if head != judged:
        reasons.append(f"head {head} is not the judged head {judged}")
    check_reasons, listed = head_checks(pull["baseRef"], commits[0]["commit"])
    reasons += check_reasons
    if pull["mergeable"] == "CONFLICTING":
        reasons.append("the pull request conflicts with its base branch")
    elif pull["mergeable"] != "MERGEABLE":
        reasons.append("GitHub has not computed mergeability yet (unknown); retry at a later wake")
    unresolved = sum(1 for thread in pull["reviewThreads"] if not thread["isResolved"])
    if unresolved:
        reasons.append(f"{unresolved} unresolved review thread(s)")
    _, passed, _ = checks(commits[0]["commit"])
    lock = red_main(owner, name, repo["defaultBranchRef"]["target"], head, judged, passed)
    if not lock["allow"]:
        reasons.append(f"red main: {lock['reason']}")
    result = {"allow": not reasons, "reasons": reasons, "head": head, "checks": listed, "red_main": lock}
    return (NO if reasons else YES), result


def head_arg(value: str) -> str:
    if re.fullmatch(r"[0-9a-fA-F]{40}", value):
        return value.lower()
    raise argparse.ArgumentTypeError("give the judged head as a full 40-digit commit SHA")


def repo_arg(value: str) -> tuple[str, str]:
    owner, _, name = value.partition("/")
    if owner and name and "/" not in name:
        return owner, name
    raise argparse.ArgumentTypeError("give the repository as OWNER/REPO")


def login_arg(value: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9](?:-?[A-Za-z0-9]){0,38}", value):
        return value
    raise argparse.ArgumentTypeError("give the operator's GitHub login")


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only merge gate for the repo-captain.")
    sub = parser.add_subparsers(dest="command", required=True)
    check_parser = sub.add_parser("check", help="may this pull request merge now at its judged head?")
    check_parser.add_argument("repo", type=repo_arg)
    check_parser.add_argument("pr", type=int)
    check_parser.add_argument("head", type=head_arg)
    check_parser.add_argument("--operator", type=login_arg, required=True)
    args = parser.parse_args()
    owner, name = args.repo
    try:
        code, result = check(owner, name, args.pr, args.head, args.operator)
    except Missing as error:
        code, result = NO, {"allow": False, "reasons": [f"not found: {error}"]}
    except (Unread, KeyError, TypeError) as error:
        code, result = UNREAD, {"allow": False, "reasons": [f"could not read GitHub: {error}"]}
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
