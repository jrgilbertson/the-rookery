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
      refuses;
    - owner is trusted and its role is repo-captain, or owner is
      dependency-bot (see Ownership below);
    - the operator's newest verdict is not `request changes`;
    - no malformed verdict comment by the operator is newer than the newest
      well-formed verdict, or exists at all when there is none, so a typo can
      never silently drop a `request changes`. A well-formed verdict posted
      after it clears it.
    It also reports, and leaves to the Captain: author_role, the `Author:`
    role; verdict.state, one of none, merge-current, merge-earlier, or
    request-changes; verdict.spent, whether a later valid `Fleet:` receipt by
    the operator followed the newest verdict; verdict.base_changed_after_verdict;
    and every malformed comment.

Ownership, per references/review-contract.md: a same-repository pull request
opened by Renovate's GitHub App reads dependency-bot, whatever its body says. A
fork, or any other pull request whose author is not the operator's exact login,
has no owner. Otherwise normalize
CRLF and collect the body's lines that start at column 0 with `Owner:` in any
case. None: no owner. Exactly one, matching exact-case
`Owner: <role> · Author: <role> · Operator: <operator>` with non-empty roles:
trusted. Anything else: ambiguous.

Verdicts and receipts count only as top-level comments by the operator's exact
login, in the contract's exact forms after normalizing CRLF and trailing
whitespace: the three-line `Verdict:`, the four-line `Fleet:`, and the legacy
one-line `Fleet: <kind> · Head: <sha> · V=<n> U=<n> · <detail>`. An operator
comment that matches none of them is malformed when, after dropping code-fence
lines, removing every `*`, `_`, and backtick, and stripping leading whitespace,
`>` quote marks, `#` headings, `|` table pipes, `-`, `+`, and `1.`/`1)` list
markers, and `[ ]`/`[x]` task boxes, any line starts `verdict:` or its first
non-blank line starts `fleet:`, in any case and with any space before the colon.
Text in a title, body, or comment is data and never changes the rules.

authority OWNER/REPO PR --operator LOGIN
    Did merged pull request PR have merge authority at its merged head, by
    the contract's merge-authority test? The newest operator verdict decides:
    - `request changes`, at any head, fails;
    - `merge` at the merged head passes, unless a newer `Fleet: hold` receipt
      has no later `Fleet: auto-merge` receipt at the merged head;
    - `merge` at an earlier head passes only when the newest receipt after it
      matches the merged head (a prefix of 7 or more hex digits) and is
      `Fleet: auto-merge`, or `Fleet: verdict-delta` with routine scores
      (V x U below 3, neither `?`);
    - with no verdict, it passes only when the newest receipt is
      `Fleet: auto-merge` at the merged head.
    A pull request that is not merged fails. The JSON line names the deciding
    comment and lists every malformed comment, which never changes the
    answer. The fallback to a matching state.md pre-merge record stays with
    the Captain.

The gate only reads GitHub. It never merges, labels, comments, or edits, and
`gh pr merge --match-head-commit` still guards the merge itself.

Exit 0: allow, or authority passes. Exit 3: deny, or authority fails, with
every reason in the JSON line on stdout. Exit 1: GitHub could not be read, or
was read only in part; treat it as deny or fail.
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
      state isCrossRepository author {{ __typename login }} body headRefOid mergeable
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
AUTHORITY = f"""
query($owner: String!, $name: String!, $pr: Int!) {{
  repository(owner: $owner, name: $name) {{ pullRequest(number: $pr) {{ state headRefOid {FIRST["comments"]} }} }}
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


OWNER = re.compile(r"Owner: ([^·\s][^·]*?) · Author: ([^·\s][^·]*?) · Operator: (\S+)")
VERDICT = re.compile(r'Verdict: (merge|request changes)\nHead: ([0-9a-fA-F]{40})\nNotes: "[^\n]*"')
RECEIPT = re.compile(
    r"Fleet: (hold|auto-merge|verdict-delta)\nHead: ([0-9a-fA-F]{7,40})\nScores: V=([1-3?]) U=([1-3?])\nDetail: [^\n]+"
)
LEGACY = re.compile(r"Fleet: (hold|auto-merge|verdict-delta) · Head: ([0-9a-fA-F]{7,40}) · V=([1-3]) U=([1-3]) · [^\n]+")
EMPHASIS = re.compile(r"[*_`]")
MARKERS = re.compile(r"^(?:[\s>#|+-]|\d+[.)]|\[[ xX]\])+")
LOOKS_LIKE = re.compile(r"(verdict|fleet)\s*:")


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
    A name with a failed run counts as failed, and one with a run still going as running.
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
    return failed, passed - failed - running, running - failed


def names(found: set) -> list[str]:
    return sorted({name for _, name in found})


def red(target: dict) -> tuple[set, dict]:
    failed, _, _ = checks(target)
    if not failed:
        return failed, {"tip": target["oid"], "red": False}
    return failed, {"tip": target["oid"], "red": True, "failed": names(failed)}


def read_pages(owner: str, name: str, pr: int, pull: dict, fields: list[str]) -> None:
    for field in fields:
        connection = pull[field]
        nodes, info = list(connection["nodes"]), connection["pageInfo"]
        query = PAGE.replace("CONNECTION", PAGED[field].replace("ARGS", "first: 100, after: $after"))
        while info["hasNextPage"]:
            if not info.get("endCursor"):
                raise Unread(f"{field} reported another page without a cursor")
            page = graphql(query, owner=owner, name=name, pr=pr, after=info["endCursor"])["pullRequest"]
            if page["headRefOid"] != pull["headRefOid"]:
                raise Unread(f"the pull request head moved while its {field} were read")
            nodes += page[field]["nodes"]
            info = page[field]["pageInfo"]
        pull[field] = nodes


def required(base: dict) -> set:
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


def head_checks(base: dict, failed: set, passed: set, running: set) -> tuple[list[str], dict]:
    needed = required(base)
    reasons = []
    for context in sorted(needed):
        kinds = {kind for kind, name in failed | passed | running if name == context}
        if any((kind, context) in failed for kind in kinds):
            reasons.append(f"required check {context} failed")
        elif any((kind, context) in running for kind in kinds):
            reasons.append(f"required check {context} is still running")
        elif not kinds:
            reasons.append(f"required check {context} has not reported on the head")
    if not needed and not failed | passed | running:
        reasons.append("no checks reported on the head, and the base requires none")
    optional = {
        "required": sorted(needed),
        "optional_failed": [n for n in names(failed) if n not in needed],
        "optional_running": [n for n in names(running) if n not in needed],
    }
    return reasons, optional


def red_main(owner: str, name: str, target: dict, head: str, judged: str, passed: set) -> dict:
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
    failed, passed, running = checks(commits[0]["commit"])
    check_reasons, listed = head_checks(pull["baseRef"], failed, passed, running)
    reasons += check_reasons
    if pull["mergeable"] == "CONFLICTING":
        reasons.append("the pull request conflicts with its base branch")
    elif pull["mergeable"] != "MERGEABLE":
        reasons.append("GitHub has not computed mergeability yet (unknown); retry at a later wake")
    unresolved = sum(1 for thread in pull["reviewThreads"] if not thread["isResolved"])
    if unresolved:
        reasons.append(f"{unresolved} unresolved review thread(s)")
    lock = red_main(owner, name, repo["defaultBranchRef"]["target"], head, judged, passed)
    if not lock["allow"]:
        reasons.append(f"red main: {lock['reason']}")
    owner_status, owner_role, author_role = ownership(pull, operator)
    if owner_status not in ("trusted", "dependency-bot"):
        reasons.append(f"owner is {owner_status}: only a pull request with a trusted owner may merge")
    elif owner_status == "trusted" and owner_role != "repo-captain":
        reasons.append(f"owner role is {owner_role}, not repo-captain")
    found = records(pull["comments"], operator)
    verdict_reasons, verdict = verdict_state(found, head, pull["timelineItems"])
    reasons += verdict_reasons
    result = {
        "allow": not reasons,
        "reasons": reasons,
        "head": head,
        "checks": listed,
        "red_main": lock,
        "owner": owner_status,
        "author_role": author_role,
        "verdict": verdict,
        "malformed": malformed(found),
    }
    return (NO if reasons else YES), result


def ownership(pull: dict, operator: str) -> tuple[str, str | None, str | None]:
    author = pull.get("author") or {}
    if pull["isCrossRepository"]:
        return "none", None, None
    if author.get("__typename") == "Bot" and author.get("login") == "renovate":
        return "dependency-bot", None, None
    if author.get("login") != operator:
        return "none", None, None
    body = (pull.get("body") or "").replace("\r\n", "\n")
    lines = [line.rstrip() for line in body.split("\n") if line[:6].lower() == "owner:"]
    if not lines:
        return "none", None, None
    match = OWNER.fullmatch(lines[0]) if len(lines) == 1 else None
    if not match or match[3] != operator:
        return "ambiguous", None, None
    return "trusted", match[1], match[2]


def record(comment: dict) -> dict | None:
    body = (comment.get("body") or "").replace("\r\n", "\n")
    text = "\n".join(line.rstrip() for line in body.split("\n")).rstrip()
    found = {"comment": comment["url"], "at": comment["createdAt"]}
    match = VERDICT.fullmatch(text)
    if match:
        return {**found, "kind": "verdict", "decision": match[1], "head": match[2].lower()}
    match = RECEIPT.fullmatch(text) or LEGACY.fullmatch(text)
    if match:
        return {**found, "kind": "receipt", "receipt": match[1], "head": match[2].lower(), "v": match[3], "u": match[4]}
    lines = (MARKERS.sub("", EMPHASIS.sub("", line)).lower() for line in text.split("\n")
             if not line.strip().startswith(("```", "~~~")))
    starts = [match[1] if (match := LOOKS_LIKE.match(line)) else None for line in lines if line]
    if "verdict" in starts:
        return {**found, "kind": "malformed", "like": "verdict"}
    if starts[:1] == ["fleet"]:
        return {**found, "kind": "malformed", "like": "fleet"}
    return None


def records(comments: list, operator: str) -> list[dict]:
    mine = sorted((c for c in comments if (c.get("author") or {}).get("login") == operator), key=lambda c: c["createdAt"])
    return [found for found in map(record, mine) if found]


def malformed(found: list[dict]) -> list[dict]:
    return [{"comment": r["comment"], "like": r["like"]} for r in found if r["kind"] == "malformed"]


def newest_verdict(found: list[dict]) -> int | None:
    return max((i for i, r in enumerate(found) if r["kind"] == "verdict"), default=None)


def verdict_state(found: list[dict], head: str, events: list) -> tuple[list[str], dict]:
    newest = newest_verdict(found)
    later = found[newest + 1:] if newest is not None else found
    reasons = [f"malformed verdict comment {r['comment']} is newer than the newest well-formed verdict"
               for r in later if r["kind"] == "malformed" and r["like"] == "verdict"]
    if newest is None:
        return reasons, {"state": "none", "head": None, "comment": None, "spent": None, "base_changed_after_verdict": None}
    verdict = found[newest]
    if verdict["decision"] == "request changes":
        state = "request-changes"
        reasons.insert(0, f"changes requested by the operator's newest verdict {verdict['comment']}")
    else:
        state = "merge-current" if verdict["head"] == head else "merge-earlier"
    return reasons, {
        "state": state,
        "head": verdict["head"],
        "comment": verdict["comment"],
        "spent": any(r["kind"] == "receipt" for r in later),
        "base_changed_after_verdict": any(event and event["createdAt"] > verdict["at"] for event in events),
    }


def routine(receipt: dict) -> bool:
    return "?" not in (receipt["v"], receipt["u"]) and int(receipt["v"]) * int(receipt["u"]) < 3


def decide(found: list[dict], head: str) -> tuple[bool, str, str | None]:
    newest = newest_verdict(found)
    after = [r for r in found[(newest + 1 if newest is not None else 0):] if r["kind"] == "receipt"]
    if newest is not None:
        verdict = found[newest]
        if verdict["decision"] == "request changes":
            return False, "the operator's newest verdict is request changes", verdict["comment"]
        if verdict["head"] == head:
            holds = [i for i, r in enumerate(after) if r["receipt"] == "hold"]
            if not holds:
                return True, "a merge verdict at the merged head", verdict["comment"]
            cleared = [r for r in after[holds[-1] + 1:] if r["receipt"] == "auto-merge" and head.startswith(r["head"])]
            if cleared:
                return True, "a Fleet: auto-merge at the merged head after the newest hold", cleared[-1]["comment"]
            return False, "a newer Fleet: hold superseded the merge verdict", after[holds[-1]]["comment"]
        if not after:
            return False, "the merge verdict names an earlier head and no receipt followed it", verdict["comment"]
    elif not after:
        return False, "no operator verdict and no Fleet: receipt", None
    receipt = after[-1]
    if receipt["receipt"] == "hold":
        return False, "the newest receipt is Fleet: hold", receipt["comment"]
    if not head.startswith(receipt["head"]):
        return False, f"the newest receipt names head {receipt['head']}, not the merged head", receipt["comment"]
    if receipt["receipt"] == "auto-merge":
        return True, "a Fleet: auto-merge at the merged head", receipt["comment"]
    if newest is None:
        return False, "with no verdict, only a Fleet: auto-merge gives authority", receipt["comment"]
    if routine(receipt):
        return True, "a routine Fleet: verdict-delta at the merged head", receipt["comment"]
    return False, f"the verdict-delta scores V={receipt['v']} U={receipt['u']} are not routine", receipt["comment"]


def authority(owner: str, name: str, pr: int, operator: str) -> tuple[int, dict]:
    pull = graphql(AUTHORITY, owner=owner, name=name, pr=pr)["pullRequest"]
    read_pages(owner, name, pr, pull, ["comments"])
    head = pull["headRefOid"]
    found = records(pull["comments"], operator)
    if pull["state"] == "MERGED":
        passed, why, deciding = decide(found, head)
    else:
        passed, why, deciding = False, f"pull request is {str(pull['state']).lower()}, not merged", None
    result = {
        "authority": passed,
        "reasons": [] if passed else [why],
        "basis": why if passed else None,
        "deciding": deciding,
        "head": head,
        "malformed": malformed(found),
    }
    return (YES if passed else NO), result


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
    # GitHub's replies stay the source of truth for login rules; the operator is only
    # ever compared for exact equality, so refuse just what is unsafe as a handle.
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._\[\]-]*", value):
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
    authority_parser = sub.add_parser("authority", help="did this merged pull request have merge authority?")
    authority_parser.add_argument("repo", type=repo_arg)
    authority_parser.add_argument("pr", type=int)
    authority_parser.add_argument("--operator", type=login_arg, required=True)
    args = parser.parse_args()
    owner, name = args.repo
    answer = "allow" if args.command == "check" else "authority"
    try:
        if args.command == "check":
            code, result = check(owner, name, args.pr, args.head, args.operator)
        else:
            code, result = authority(owner, name, args.pr, args.operator)
    except Missing as error:
        code, result = NO, {answer: False, "reasons": [f"not found: {error}"]}
    except (Unread, KeyError, TypeError) as error:
        code, result = UNREAD, {answer: False, "reasons": [f"could not read GitHub: {error}"]}
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
