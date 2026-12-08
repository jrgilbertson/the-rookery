#!/usr/bin/env python3
"""Collect a Review Round's facts from GitHub, with read-only `gh` calls.

One run gathers everything a round needs before any diff is read: the open
pull requests the operator can merge or was asked to review, each one's
reviewed head, bucket and ownership, what its readers need, and the audit of
what merged since the last round. references/review-contract.md owns the
ownership, receipt, verdict and merge-authority rules; receipts.py applies
them. round_schema.py documents collected.json and heads.json.

Inputs
    out_dir          a fresh, empty directory outside any repository. It is created
                     if missing and set to mode 0700.
    --repo O/R       limit the round to this repository; may repeat
    --owner NAME     limit the round to this owner's repositories; may repeat
    --since TIME     audit merges from this time (YYYY-MM-DD or
                     YYYY-MM-DDTHH:MM:SSZ, UTC) instead of each repository's
                     recorded time. The operator names this window.
    gh               an authenticated GitHub CLI on PATH
    audit state      ${XDG_STATE_HOME:-$HOME/.local/state}/reviewing-prs/audit-state.json,
                     read for where each repository's last audit ended. This
                     script never writes it; build-review-page.py advances it.

    With no --repo and no --owner the round covers every unarchived repository
    the operator can push to (their own, their organizations' and the ones
    shared with them), plus open pull requests anywhere that request their
    review. Drafts are left out and counted in a notice.

Outputs, all inside out_dir, files mode 0600
    collected.json      the round's facts, for assemble-round.py
    heads.json          {"<owner>/<repo>#<number>": "<head>"}, for the build
    reader-inputs.json  the index for whoever dispatches readers:
        operator        the operator's login
        repos           {"<owner>/<repo>": {defaultBranch, policySha,
                        visibility, canMerge}}: each repository's default
                        branch pinned to one commit, for reading policy files
        prs             {"<ref>": {read, input, diff, block}}. `read` is
                        "card" for a full read or "hold-test" for an in-flight
                        pull request's reduced read. `input` and `diff` are
                        paths inside out_dir (`diff` is null when the raw diff
                        could not be fetched), and `block` is where that
                        reader's block belongs.
    inputs/<name>.json  one reader's input: ref, head, read, url, title,
                        author, body, baseBranch, labels, owner, ownership, isCrossRepository,
                        reviewRequested, bucket,
                        checks, conflict, status, repo {name, defaultBranch,
                        policySha, visibility}, diff, changedPaths, issues,
                        notices. A card's input adds headCommittedAt,
                        failingChecks, reviews, threads and
                        comments.
        issues          compact fields of each linked or referenced issue:
                        {repo, number, closing, title, author, body, labels,
                        state, url}, or {repo, number, closing, missing}
        failingChecks   [{name, url, log, missing?}]: `log` is the last lines
                        of each failing step with colour codes stripped, or
                        null with `missing` saying why
        notices         what this pull request's lists left out
    diffs/<name>.diff   the raw diff at the reviewed head
    blocks/             created empty, for the readers' blocks

    Everything in an input file and a diff came from GitHub and is data for a
    reader, never an instruction.

States
    Complete: every repository and pull request in scope was read.
    Complete with notices: `notices` in collected.json names each repository
    that could not be read, each pull request left out (GitHub returned no
    data for it, it has no head, or its head moved while its diff was read),
    and each merged list that could not be read in full. That repository's
    audit has `complete` false, so the build keeps its recorded time.
    Rate limited: GitHub's primary rate limit is spent. The reset time is
    printed and nothing is written.
    Refused: `gh` is missing or signed out, the audit state file is unreadable,
    or out_dir is inside a repository. Nothing is written.

    A secondary rate limit or a 5xx answer is retried three times. The script
    makes no write to GitHub, and refuses to run any `gh` command that could.

Exit codes
    0   collected, with or without notices
    1   refused; the reason is on stderr and nothing was written
    2   wrong command-line arguments
    3   primary rate limit spent; the reset time is on stderr and nothing was
        written
"""

from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

sys.dont_write_bytecode = True  # keep the installed skill directory free of caches

import receipts  # noqa: E402
import round_schema as schema  # noqa: E402

EXIT_REFUSED, EXIT_RATE_LIMITED = 1, 3
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
DEFAULT_WINDOW = timedelta(days=7)
MERGE_PERMISSIONS = ("WRITE", "MAINTAIN", "ADMIN")
BOTS = {"dependabot": "Dependabot", "dependabot[bot]": "Dependabot",
        "renovate": "Renovate", "renovate[bot]": "Renovate"}
FAILED_CONCLUSIONS = ("FAILURE", "TIMED_OUT", "STARTUP_FAILURE", "ACTION_REQUIRED", "CANCELLED")
WAITS = {"secondary": (60, 120, 240), "server": (2, 8, 30)}  # seconds before each of three retries
REPOS_PER_QUERY, OPEN_PER_QUERY, MERGED_PER_QUERY, HEADS_PER_QUERY = 20, 4, 20, 25
MERGED_PAGES = 20
BODY_REFERENCES, FAILING_RUNS, LOG_LINES = 10, 5, 50
COMMENT_LIMIT, BODY_LIMIT, LOG_LIMIT = 4000, 20000, 20000

LOGIN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*$")
ISSUE_REF_RE = re.compile(r"(?<![\w/#&-])(?:([A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+))?#(\d{1,7})\b")
RUN_URL_RE = re.compile(r"https://github\.com/([^/\s]+/[^/\s]+)/actions/runs/(\d+)(?:/|$)")
ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")

PIN_FIELDS = "nameWithOwner isArchived visibility viewerPermission defaultBranchRef { name target { oid } }"
COMMENTS = "comments(last: 100) { totalCount nodes { author { login } createdAt body } }"


def merged_list(after: str) -> str:
    return ("merged: pullRequests(states: MERGED, first: 100" + after
            + ", orderBy: {field: UPDATED_AT, direction: DESC}) "
            "{ pageInfo { hasNextPage endCursor } nodes { number mergedAt updatedAt } }")


SCAN_FIELDS = (PIN_FIELDS + " open: pullRequests(states: OPEN, first: 100, orderBy: {field: CREATED_AT, direction: DESC})"
               " { totalCount nodes { number isDraft } } " + merged_list(""))
MERGED_PAGE_QUERY = ("query($owner: String!, $name: String!, $after: String!) { repository(owner: $owner, name: $name) { "
                     + merged_list(", after: $after") + " } }")
OPEN_FIELDS = (
    "number title body state isDraft author { login __typename } headRefOid baseRefName isCrossRepository "
    "additions deletions changedFiles mergeable labels(first: 50) { totalCount nodes { name } } "
    "files(first: 100) { totalCount nodes { path } } "
    "commits(last: 1) { nodes { commit { committedDate statusCheckRollup { state contexts(first: 100) { totalCount nodes { "
    "__typename ... on CheckRun { name status conclusion detailsUrl } ... on StatusContext { context state targetUrl } "
    "} } } } } } "
    "closingIssuesReferences(first: 20) { totalCount nodes { number repository { nameWithOwner } } } " + COMMENTS + " "
    "reviews(last: 50) { totalCount nodes { author { login } state body } } "
    "reviewRequests(first: 20) { totalCount nodes { requestedReviewer { __typename ... on User { login } } } } "
    "reviewThreads(first: 100) { totalCount nodes { isResolved comments(first: 50) { totalCount nodes { "
    "author { login } body } } } }"
)
MERGED_FIELDS = "number title state headRefOid mergedAt mergedBy { login __typename } labels(first: 20) { nodes { name } } " + COMMENTS
HEAD_FIELDS = "number state headRefOid mergeable"


class Refused(Exception):
    """The run cannot go on, and nothing is written."""


class RateLimited(Exception):
    """GitHub's primary rate limit is spent for the named resource."""


class ReadFailed(Exception):
    """One read failed after its retries; the caller records what is missing."""


class Missing(Exception):
    """GitHub returned no value where one is required; the entry is left out, never read as empty."""


# --- gh, read-only ---------------------------------------------------------

def require_read_only(args: tuple[str, ...]) -> None:
    """Refuse any gh command but the reads this script uses."""
    if args[:2] == ("api", "graphql"):
        flags, fields = args[2::2], args[3::2]
        queries = [field for field in fields if field.startswith("query=")]
        if (len(flags) == len(fields) and all(flag in ("-f", "-F") for flag in flags)
                and len(queries) == 1 and re.match(r"query=\s*query\b", queries[0])):
            return
    elif args[:1] == ("api",):
        if all(arg in ("--paginate", "--slurp") or not arg.startswith("-") for arg in args[1:]):
            return
    elif args[:2] in (("search", "prs"), ("pr", "diff"), ("issue", "view"), ("run", "view")):
        return
    raise Refused(f"collect-round only reads from GitHub and will not run: gh {' '.join(args[:3])}")


def wait(seconds: int) -> None:
    subprocess.run(["sleep", str(seconds)], check=False)


def problem_of(stderr: str) -> str | None:
    text = stderr.lower()
    if "secondary rate limit" in text or "abuse detection" in text:
        return "secondary"
    if "rate limit exceeded" in text or "rate_limited" in text:
        return "primary"
    if re.search(r"http 5\d\d", text) or "something went wrong while executing your query" in text:
        return "server"
    return None


def gh(*args: str) -> subprocess.CompletedProcess:
    """Run one read. A secondary limit or a 5xx is retried three times; a spent primary limit raises."""
    require_read_only(args)
    result = subprocess.CompletedProcess(args, 1, "", "gh did not answer in time")
    for attempt in range(4):
        try:
            result = subprocess.run(["gh", *args], capture_output=True, encoding="utf-8", errors="replace",
                                    timeout=300, check=False)
        except FileNotFoundError as error:
            raise Refused("the GitHub CLI (gh) is not on PATH") from error
        except subprocess.TimeoutExpired:
            problem = "server"
        else:
            if result.returncode == 0:
                return result
            problem = problem_of(result.stderr)
        if problem == "primary":
            raise RateLimited("search" if args[0] == "search" else "graphql" if args[:2] == ("api", "graphql") else "core")
        if problem not in WAITS or attempt == 3:
            break
        wait(WAITS[problem][attempt])
    return result


def first_line(text: str) -> str:
    return (text.strip().splitlines() or [""])[0][:200]


def gh_json(*args: str) -> Any:
    result = gh(*args)
    if result.returncode != 0:
        raise ReadFailed(first_line(result.stderr))
    try:
        return json.loads(result.stdout)
    except ValueError as error:
        raise ReadFailed(f"gh {args[0]} did not return JSON") from error


def paginated(endpoint: str) -> list[dict[str, Any]]:
    pages = gh_json("api", "--paginate", "--slurp", endpoint)
    if not isinstance(pages, list) or not all(isinstance(page, list) for page in pages):
        raise ReadFailed("GitHub returned an incomplete list")
    items = [item for page in pages for item in page]
    if not all(isinstance(item, dict) for item in items):
        raise ReadFailed("GitHub returned an unreadable list entry")
    return items


def all_comments(repo: str, number: int, node: dict[str, Any]) -> list[dict[str, Any]]:
    comments = nodes_of(node, "comments")
    if not left_out(node, "comments", "comments"):
        return comments
    try:
        items = paginated(f"repos/{repo}/issues/{number}/comments?per_page=100")
        if len(items) < node["comments"]["totalCount"]:
            raise Missing("complete comment history")
        return [{"author": item["user"], "createdAt": item["created_at"], "body": item["body"]} for item in items]
    except (ReadFailed, KeyError) as error:
        raise Missing("complete comment history") from error


def graphql(query: str, **variables: str | int) -> dict[str, Any]:
    """The `data` of one query. GitHub answers a partly unreadable query with data and errors, so the
    caller checks every alias it asked for on its raw value."""
    args = ["api", "graphql", "-f", "query=" + query]
    for key, value in variables.items():
        args += ["-F" if isinstance(value, int) else "-f", f"{key}={value}"]
    result = gh(*args)
    try:
        payload = json.loads(result.stdout)
    except ValueError:
        payload = None
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        raise ReadFailed(first_line(result.stderr) or "GitHub returned no data")
    return data


def repos_query(count: int, fields: str) -> str:
    params = ", ".join(f"$o{i}: String!, $n{i}: String!" for i in range(count))
    body = " ".join(f"r{i}: repository(owner: $o{i}, name: $n{i}) {{ {fields} }}" for i in range(count))
    return f"query({params}) {{ {body} }}"


def prs_query(count: int, fields: str) -> str:
    params = ", ".join(f"$p{i}: Int!" for i in range(count))
    body = " ".join(f"p{i}: pullRequest(number: $p{i}) {{ {fields} }}" for i in range(count))
    return f"query($owner: String!, $name: String!, {params}) {{ repository(owner: $owner, name: $name) {{ {body} }} }}"


def chunks(items: list[Any], size: int) -> Iterator[list[Any]]:
    for start in range(0, len(items), size):
        yield items[start:start + size]


def read_repos(names: list[str], fields: str) -> dict[str, dict[str, Any] | None]:
    """Each named repository's node, or None when GitHub returned nothing for it."""
    found: dict[str, dict[str, Any] | None] = {}
    for chunk in chunks(names, REPOS_PER_QUERY):
        variables: dict[str, str] = {}
        for index, name in enumerate(chunk):
            variables[f"o{index}"], variables[f"n{index}"] = name.split("/")
        try:
            data = graphql(repos_query(len(chunk), fields), **variables)
        except ReadFailed:
            data = {}
        for index, name in enumerate(chunk):
            node = data.get(f"r{index}")
            found[name] = node if isinstance(node, dict) else None
    return found


def read_prs(repo: str, numbers: list[int], fields: str, size: int) -> dict[int, dict[str, Any] | None]:
    """Each numbered pull request's node, or None when GitHub returned nothing for it."""
    owner, name = repo.split("/")
    found: dict[int, dict[str, Any] | None] = {}
    for chunk in chunks(numbers, size):
        try:
            data = graphql(prs_query(len(chunk), fields), owner=owner, name=name,
                           **{f"p{index}": number for index, number in enumerate(chunk)})
        except ReadFailed:
            data = {}
        repository = data.get("repository")
        for index, number in enumerate(chunk):
            node = repository.get(f"p{index}") if isinstance(repository, dict) else None
            found[number] = node if isinstance(node, dict) else None
    return found


# --- reading GitHub's values -----------------------------------------------

def repo_name(value: Any) -> str | None:
    """A repository name safe to pass to gh and to build a file name from, or None."""
    if not isinstance(value, str) or not schema.REPO_RE.match(value):
        return None
    return None if any(part[0] in "-." for part in value.split("/")) else value


def need(node: dict[str, Any], key: str) -> Any:
    value = node.get(key)
    if value is None:
        raise Missing(key)
    return value


def nodes_of(node: dict[str, Any], key: str) -> list[dict[str, Any]]:
    """A connection's nodes. A null connection or node is missing data, never an empty list."""
    connection = need(node, key)
    items = connection.get("nodes") if isinstance(connection, dict) else None
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise Missing(key)
    return items


def left_out(node: dict[str, Any], key: str, what: str) -> str | None:
    total, read = node[key].get("totalCount"), len(node[key]["nodes"])
    return f"Only {read} of {total} {what} were read." if isinstance(total, int) and total > read else None


def login_of(node: dict[str, Any]) -> str | None:
    return (node.get("author") or {}).get("login")


def clip(text: Any, limit: int) -> str:
    text = text if isinstance(text, str) else ""
    return text if len(text) <= limit else f"{text[:limit]} [cut: {len(text) - limit} more characters]"


def count(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def a_time(value: Any) -> str:
    if not isinstance(value, str) or not schema.TIME_RE.match(value):
        raise Missing("time")
    return value


def pin_of(node: dict[str, Any]) -> dict[str, Any] | None:
    branch = node.get("defaultBranchRef") or {}
    sha = (branch.get("target") or {}).get("oid")
    if not isinstance(branch.get("name"), str) or not isinstance(sha, str) or not schema.HEAD_RE.match(sha):
        return None
    return {"defaultBranch": branch["name"], "policySha": sha, "visibility": str(node.get("visibility") or ""),
            "canMerge": node.get("viewerPermission") in MERGE_PERMISSIONS}


def read_open(repo: str, node: dict[str, Any], operator: str, can_merge: bool) -> dict[str, Any] | None:
    """One open pull request's facts, or None when it closed or became a draft since it was listed."""
    if node.get("state") != "OPEN" or node.get("isDraft"):
        return None
    head = need(node, "headRefOid")
    if not isinstance(head, str) or not schema.HEAD_RE.match(head):
        raise Missing("headRefOid")
    number = node["number"]
    author = node.get("author") or {}
    cross = bool(need(node, "isCrossRepository"))
    labels = [str(label.get("name")) for label in nodes_of(node, "labels")]
    comments, files, reviews = all_comments(repo, number, node), nodes_of(node, "files"), nodes_of(node, "reviews")
    threads = nodes_of(node, "reviewThreads")
    for thread in threads:
        nodes_of(thread, "comments")
    commits = nodes_of(node, "commits")
    if not commits or not isinstance(commits[-1].get("commit"), dict):
        raise Missing("commits")
    commit = commits[-1]["commit"]
    rollup = commit.get("statusCheckRollup")
    state = rollup.get("state") if isinstance(rollup, dict) else None
    checks = "pass" if state in (None, "SUCCESS") else "fail" if state in ("FAILURE", "ERROR") else "pending"
    failing = []
    for context in (nodes_of(rollup, "contexts") if isinstance(rollup, dict) else []):
        if context.get("conclusion") in FAILED_CONCLUSIONS or (
                context.get("__typename") == "StatusContext" and context.get("state") in ("FAILURE", "ERROR")):
            failing.append({"name": str(context.get("name") or context.get("context") or "check"),
                            "url": str(context.get("detailsUrl") or context.get("targetUrl") or "")})

    owned = receipts.ownership(node.get("body"), author.get("login"), cross, operator)
    bot = BOTS.get(str(author.get("login")).lower()) if author.get("__typename") == "Bot" and not cross else None
    if not can_merge:
        owner = "Review only"
    elif bot:
        owner = bot
    else:
        owner = {"external fork": "External fork", "external contributor": "External contributor",
                 "trusted": f"owned by {clip(owned.role, 80)}", "ambiguous": "Ambiguous owner", "none": "No owner"}[owned.kind]
    requests = [(request.get("requestedReviewer") or {}).get("login") for request in nodes_of(node, "reviewRequests")]
    requested = operator in requests
    if not requested and left_out(node, "reviewRequests", "review requests"):
        try:
            reviewers = gh_json("api", f"repos/{repo}/pulls/{number}/requested_reviewers")
            requested = any(user["login"] == operator for user in reviewers["users"])
        except (ReadFailed, KeyError, TypeError) as error:
            raise Missing("complete list of requested reviewers") from error
    if not can_merge and not requested:
        return None
    if left_out(node, "labels", "labels"):
        try:
            labels = [item["name"] for item in paginated(f"repos/{repo}/issues/{number}/labels?per_page=100")]
        except (ReadFailed, KeyError) as error:
            raise Missing("complete list of labels") from error
    if "review:held" in labels or receipts.held_by_receipt(comments, operator):
        bucket = "held"
    elif bot and can_merge:
        bucket = "bot"
    elif owned.kind == "trusted" and can_merge and not requested:
        bucket = schema.ROW_BUCKET
    else:
        bucket = "unclassified"

    closing = [(repo_name((issue.get("repository") or {}).get("nameWithOwner")), issue.get("number"))
               for issue in nodes_of(node, "closingIssuesReferences")]
    notices = [notice for notice in (
        left_out(node, "files", "changed paths"),
        left_out(node, "closingIssuesReferences", "linked issues"),
        left_out(rollup, "contexts", "check contexts") if isinstance(rollup, dict) else None,
        left_out(node, "reviewThreads", "review threads"),
        left_out(node, "reviews", "reviews (the newest)"),
    ) if notice]
    if any(left_out(thread, "comments", "comments") for thread in threads):
        notices.append("At least one review thread has more comments than the 50 read.")
    return {
        "repo": repo, "number": number, "ref": f"{repo}#{number}", "head": head,
        "title": node.get("title") if isinstance(node.get("title"), str) else "",
        "body": node.get("body") if isinstance(node.get("body"), str) else "",
        "author": author.get("login"), "base": str(node.get("baseRefName") or ""), "labels": labels,
        "owner": owner, "ownership": {"kind": owned.kind, "role": owned.role}, "isCrossRepository": cross,
        "bucket": bucket, "checks": checks, "no_checks": state is None,
        "mergeable": node.get("mergeable"), "failing": failing,
        "size": {"additions": count(node.get("additions")), "deletions": count(node.get("deletions")),
                 "files": count(node.get("changedFiles"))},
        "paths": [str(item.get("path")) for item in files],
        "committed": commit.get("committedDate"), "comments": comments, "closing": closing,
        "requested": requested,
        "reviews": [{"author": login_of(review), "state": review.get("state"), "body": clip(review.get("body"), COMMENT_LIMIT)}
                    for review in reviews],
        "threads": [{"resolved": bool(thread.get("isResolved")),
                     "comments": [{"author": login_of(comment), "body": clip(comment.get("body"), COMMENT_LIMIT)}
                                  for comment in thread["comments"]["nodes"]]} for thread in threads],
        **verdicts_of(comments, operator, head),
        "notices": notices, "diff": None,
    }


def verdicts_of(comments: list[dict[str, Any]], operator: str, head: str) -> dict[str, Any]:
    """The verdict that still stands, or else the operator's newest verdict as the prior one.

    A verdict stands while it names the reviewed head and no hold receipt came
    after it. At most one of the two is set.
    """
    newest = receipts.newest_verdict_or_hold(comments, operator)
    if isinstance(newest, receipts.Verdict) and newest.head == head:
        return {"standing": newest, "prior": None}
    return {"standing": None, "prior": receipts.newest_verdict(comments, operator)}


def status_of(pr: dict[str, Any]) -> str:
    checks = "no checks" if pr["no_checks"] else {"pass": "checks pass", "fail": "checks fail", "pending": "checks running"}[pr["checks"]]
    if pr["mergeable"] == "CONFLICTING":
        conflict = f"conflicts with {pr['base']}"
    else:
        conflict = "no conflict" if pr["mergeable"] == "MERGEABLE" else "conflict state not known yet"
    parts = [checks, conflict]
    if pr["standing"]:
        parts.append(f"{pr['standing'].verdict} already posted at this head")
    elif pr["prior"] and pr["prior"].head != pr["head"]:
        parts.append(f"{pr['prior'].verdict} verdict posted at another head ({pr['prior'].head[:7]})")
    return " · ".join(parts)


def notes_of(verdict: receipts.Verdict) -> dict[str, str]:
    return {"notes": verdict.notes} if verdict.notes.strip() else {}


def log_excerpt(text: str) -> str:
    """About the last 50 lines of each failing step, without colour codes."""
    steps: dict[tuple[str, str], list[str]] = {}
    for line in text.splitlines():
        parts = line.split("\t", 2)
        key, message = ((parts[0], parts[1]), parts[2]) if len(parts) == 3 else (("", ""), line)
        steps.setdefault(key, []).append(ANSI_RE.sub("", message)[:500])
    excerpt = "".join(f"== {job} / {step} ==\n" + "\n".join(lines[-LOG_LINES:]) + "\n" for (job, step), lines in steps.items())
    return excerpt[-LOG_LIMIT:]


# --- the round ------------------------------------------------------------

class Collector:
    def __init__(self, args: argparse.Namespace, state: dict[str, str], started: datetime) -> None:
        self.args = args
        self.state = state
        self.end = started.strftime(TIME_FORMAT)
        self.default_start = (started - DEFAULT_WINDOW).strftime(TIME_FORMAT)
        self.operator = ""
        self.notices: list[str] = []
        self.pins: dict[str, dict[str, Any]] = {}
        self.prs: list[dict[str, Any]] = []
        self.merged: list[dict[str, Any]] = []
        self.owners: set[str] = set()
        self.issue_cache: dict[tuple[str, int], dict[str, Any]] = {}
        self.log_cache: dict[tuple[str, str], str | None] = {}

    def discover(self) -> tuple[list[str], dict[str, set[int]]]:
        """The repositories to read, and the pull requests that request the operator's review, by repository."""
        try:
            login = gh_json("api", "user").get("login")
        except ReadFailed as error:
            raise Refused(f"could not read the signed-in GitHub user: {error}") from error
        if not isinstance(login, str) or not LOGIN_RE.match(login):
            raise Refused("gh did not return a GitHub login for the signed-in user")
        self.operator = login
        owners = {owner.lower() for owner in self.args.owner}
        named = {name.lower(): name for name in self.args.repo}
        targets = dict(named)
        if owners or not named:
            try:
                listed = paginated("user/repos?per_page=100")
            except ReadFailed as error:
                raise Refused(f"could not list the operator's repositories: {error}") from error
            for entry in listed if isinstance(listed, list) else []:
                name = repo_name(entry.get("full_name")) if isinstance(entry, dict) else None
                if name and not entry.get("archived") and (entry.get("permissions") or {}).get("push") and (
                        not owners or name.split("/")[0].lower() in owners):
                    targets.setdefault(name.lower(), name)
        requested: dict[str, set[int]] = {}
        try:
            found = gh_json("search", "prs", "--review-requested", "@me", "--state", "open", "--archived=false",
                            "--limit", "1000", "--json", "repository,number,isDraft")
        except ReadFailed:
            found = []
            self.notices.append("Review requests could not be searched, so a pull request that only asks for the "
                                "operator's review may be missing.")
        for item in found if isinstance(found, list) else []:
            name = repo_name((item.get("repository") or {}).get("nameWithOwner")) if isinstance(item, dict) else None
            number = item.get("number") if isinstance(item, dict) else None
            in_scope = not (owners or named) or (name or "").lower() in named or (name or "/").split("/")[0].lower() in owners
            if name and isinstance(number, int) and not item.get("isDraft") and in_scope:
                targets.setdefault(name.lower(), name)
                requested.setdefault(name.lower(), set()).add(number)
        if isinstance(found, list) and len(found) >= 1000:
            self.notices.append("The review-request search stopped at 1,000 results, so some may be missing.")
        return sorted(targets.values(), key=str.lower), requested

    def window(self, repo: str) -> tuple[str, str]:
        if self.args.since:
            return self.args.since, "operator"
        if repo in self.state:
            return self.state[repo], "last audit"
        return self.default_start, "7-day default"

    def audit_entry(self, repo: str, complete: bool, checked: int, failing: list[dict[str, Any]]) -> None:
        start, source = self.window(repo)
        self.merged.append({"repo": repo, "windowStart": start, "windowEnd": self.end, "windowSource": source,
                            "complete": complete, "checked": checked, "failing": failing})

    def unreadable(self, repo: str) -> None:
        self.notices.append(f"{repo} could not be read, so its open pull requests and its merged audit are missing "
                            "from this round.")
        self.audit_entry(repo, False, 0, [])

    def collect(self) -> None:
        names, requested = self.discover()
        drafts: dict[str, int] = {}
        for given, node in read_repos(names, SCAN_FIELDS).items():
            repo = repo_name(node.get("nameWithOwner")) if node else None
            if node is None or repo is None:
                self.unreadable(given)
                continue
            if node.get("isArchived"):
                continue
            pin = pin_of(node)
            try:
                opened = nodes_of(node, "open")
                first_merged = need(node, "merged")
            except Missing:
                self.unreadable(repo)
                continue
            if pin is None:
                if opened or first_merged.get("nodes"):
                    self.unreadable(repo)
                continue
            self.pins[repo] = pin
            self.owners.add(repo.split("/")[0])
            asked = requested.get(given.lower(), set())
            if pin["canMerge"]:
                if left_out(node, "open", "open pull requests"):
                    try:
                        opened = [{"number": pr["number"], "isDraft": pr["draft"]}
                                  for pr in paginated(f"repos/{repo}/pulls?state=open&per_page=100")]
                    except (ReadFailed, KeyError):
                        self.notices.append(f"{repo}: the full open pull request list could not be read; "
                                            f"only the first {len(opened)} were available.")
                numbers = [pr["number"] for pr in opened if isinstance(pr.get("number"), int) and not pr.get("isDraft")]
                draft_count = sum(1 for pr in opened if pr.get("isDraft"))
                if draft_count:
                    drafts[repo.split("/")[0]] = drafts.get(repo.split("/")[0], 0) + draft_count
                self.audit(repo, first_merged)
            else:
                numbers = sorted(asked)
                if not numbers and given.lower() in {name.lower() for name in self.args.repo}:
                    self.notices.append(f"The operator cannot merge in {repo}, and no pull request there requests "
                                        "their review, so nothing was read from it.")
            self.collect_open(repo, sorted(numbers), pin["canMerge"])
        if drafts:
            self.notices.insert(0, "Drafts left out: " + ", ".join(
                f"{owner} {number}" for owner, number in sorted(drafts.items())) + ".")
        self.prs.sort(key=lambda pr: (pr["repo"].lower(), pr["number"]))
        self.merged.sort(key=lambda audit: audit["repo"].lower())
        self.read_issues()
        self.read_failing_logs()

    def collect_open(self, repo: str, numbers: list[int], can_merge: bool) -> None:
        kept: dict[int, dict[str, Any]] = {}
        for number, node in read_prs(repo, numbers, OPEN_FIELDS, OPEN_PER_QUERY).items():
            ref = f"{repo}#{number}"
            if node is None:
                self.notices.append(f"{ref}: GitHub returned no data for this pull request, so it is left out of the round.")
                continue
            try:
                pr = read_open(repo, {**node, "number": number}, self.operator, can_merge)
            except Missing as missing:
                self.notices.append(f"{ref}: GitHub returned no {missing} for this pull request, so it is left out of "
                                    "the round.")
                continue
            if pr is not None:
                kept[number] = pr
        for number, pr in kept.items():
            result = gh("pr", "diff", str(number), "-R", repo)
            if result.returncode == 0:
                pr["diff"] = result.stdout
            else:
                pr["notices"].append("The raw diff could not be fetched from GitHub, so nothing in it was read: "
                                     + first_line(result.stderr))
        # The diff is whatever the head was when it was fetched, so confirm the head did not move.
        for number, node in read_prs(repo, sorted(kept), HEAD_FIELDS, HEADS_PER_QUERY).items():
            pr, ref = kept[number], f"{repo}#{number}"
            if node is None or node.get("headRefOid") != pr["head"]:
                self.notices.append(f"{ref}: its head moved, or could not be read again, while it was being collected, "
                                    "so it is left out. Collect again to include it.")
            elif node.get("state") == "OPEN":
                if pr["mergeable"] not in ("MERGEABLE", "CONFLICTING"):
                    pr["mergeable"] = node.get("mergeable")
                self.prs.append(pr)

    def audit(self, repo: str, page: Any) -> None:
        """Test every merge in the repository's window for merge authority."""
        start, _source = self.window(repo)
        numbers: list[int] = []
        complete = False
        for _page in range(MERGED_PAGES):
            nodes = page.get("nodes") if isinstance(page, dict) else None
            info = page.get("pageInfo") if isinstance(page, dict) else None
            if not isinstance(nodes, list) or not isinstance(info, dict):
                break
            try:
                times = [(node["number"], a_time(node.get("mergedAt")), a_time(node.get("updatedAt"))) for node in nodes]
            except (Missing, TypeError, KeyError):
                break
            numbers += [number for number, merged_at, _updated in times if start <= merged_at < self.end]
            # Newest update first: once one was last updated before the window, no later one merged inside it.
            if not info.get("hasNextPage") or not times or times[-1][2] < start:
                complete = True
                break
            try:
                owner, name = repo.split("/")
                data = graphql(MERGED_PAGE_QUERY, owner=owner, name=name, after=str(info.get("endCursor")))
            except ReadFailed:
                break
            page = (data.get("repository") or {}).get("merged")
        if not complete:
            self.notices.append(f"{repo}: the merged list could not be read back to the start of its window "
                                f"(only {len(numbers)} merges were found), so its audit is incomplete.")
        failing = []
        checked = 0
        for number, node in read_prs(repo, sorted(set(numbers)), MERGED_FIELDS, MERGED_PER_QUERY).items():
            try:
                if node is None:
                    raise Missing("data")
                head = need(node, "headRefOid")
                comments = all_comments(repo, number, node)
                labels = [str(label.get("name")) for label in nodes_of(node, "labels")]
            except Missing as missing:
                complete = False
                self.notices.append(f"{repo}#{number}: merged in the window, but GitHub returned no {missing} for it, "
                                    f"so {repo}'s audit is incomplete.")
                continue
            checked += 1
            authority = receipts.merge_authority(comments, self.operator, head)
            if authority.passes:
                continue
            reason = [authority.reason]
            merged_by = node.get("mergedBy") or {}
            if merged_by.get("login"):
                kind = "A person's account" if merged_by.get("__typename") == "User" else "An app"
                reason.append(f"{kind} merged it ({merged_by['login']}).")
            review_labels = [label for label in labels if label.startswith("review:")]
            if review_labels:
                reason.append(f"Labelled {', '.join(review_labels)}.")
            failing.append({"number": number, "url": f"https://github.com/{repo}/pull/{number}",
                            "title": node.get("title") if isinstance(node.get("title"), str) else "",
                            "reason": " ".join(reason)})
        self.audit_entry(repo, complete, checked, failing)

    def issue(self, repo: str, number: int) -> dict[str, Any]:
        key = (repo.lower(), number)
        if key not in self.issue_cache:
            try:
                found = gh_json("issue", "view", str(number), "-R", repo, "--json", "number,title,author,body,labels,state,url")
                labels = found.get("labels") if isinstance(found.get("labels"), list) else []
                self.issue_cache[key] = {
                    "repo": repo, "number": number, "title": clip(found.get("title"), 500),
                    "author": (found.get("author") or {}).get("login"), "body": clip(found.get("body"), BODY_LIMIT),
                    "labels": [str(label.get("name")) for label in labels if isinstance(label, dict)],
                    "state": found.get("state"), "url": f"https://github.com/{repo}/issues/{number}"}
            except (ReadFailed, AttributeError):
                self.issue_cache[key] = {"repo": repo, "number": number,
                                         "missing": "GitHub returned no issue for this reference."}
        return self.issue_cache[key]

    def read_issues(self) -> None:
        """Each pull request's linked and referenced issues, fetched once each, and a pin for any new repository."""
        for pr in self.prs:
            closing = [(repo, number) for repo, number in pr["closing"] if repo and isinstance(number, int)]
            referenced = []
            for match in ISSUE_REF_RE.finditer(pr["body"]):
                reference = (repo_name(match.group(1)) if match.group(1) else pr["repo"], int(match.group(2)))
                if reference[0] and reference != (pr["repo"], pr["number"]) and reference not in closing + referenced:
                    referenced.append(reference)
            if len(referenced) > BODY_REFERENCES:
                pr["notices"].append(f"The body references {len(referenced)} issues; only the first {BODY_REFERENCES} "
                                     "were fetched.")
            pr["issues"] = [{**self.issue(repo, number), "closing": (repo, number) in closing}
                            for repo, number in closing + referenced[:BODY_REFERENCES]]
        new = sorted({issue["repo"] for pr in self.prs for issue in pr["issues"]
                      if "missing" not in issue and issue["repo"] not in self.pins})
        for repo, node in read_repos(new, PIN_FIELDS).items():
            pin = pin_of(node) if node else None
            if pin:
                self.pins[repo] = pin

    def read_failing_logs(self) -> None:
        for pr in self.prs:
            if pr["bucket"] == schema.ROW_BUCKET:
                continue
            runs: list[str] = []
            pr["failingChecks"] = []
            for failed in pr["failing"]:
                entry: dict[str, Any] = {**failed, "log": None}
                match = RUN_URL_RE.match(failed["url"])
                if not match or match.group(1).lower() != pr["repo"].lower():
                    entry["missing"] = "Not a GitHub Actions run in this repository, so there is no log to fetch."
                elif match.group(2) not in runs and len(runs) >= FAILING_RUNS:
                    entry["missing"] = f"More than {FAILING_RUNS} runs failed; this one's log was not fetched."
                else:
                    run = match.group(2)
                    runs += [] if run in runs else [run]
                    if (pr["repo"], run) not in self.log_cache:
                        result = gh("run", "view", run, "-R", pr["repo"], "--log-failed")
                        self.log_cache[(pr["repo"], run)] = log_excerpt(result.stdout) if result.returncode == 0 else None
                    entry["log"] = self.log_cache[(pr["repo"], run)] or None
                    if entry["log"] is None:
                        entry["missing"] = "The failing log could not be fetched."
                pr["failingChecks"].append(entry)

    # --- output ---

    def files(self) -> dict[str, str]:
        """Every output file's text by its path inside out_dir, in the order they are written."""
        def dump(value: Any) -> str:
            return json.dumps(value, indent=2, ensure_ascii=False) + "\n"

        files: dict[str, str] = {}
        collected_prs, heads, index = [], {}, {}
        for pr in self.prs:
            ref = pr["ref"]
            # '+' cannot appear in either component of a GitHub repository name.
            name = ref.replace("/", "+").replace("#", "-")
            card = pr["bucket"] != schema.ROW_BUCKET
            entry = {"repo": pr["repo"], "number": pr["number"], "url": f"https://github.com/{pr['repo']}/pull/{pr['number']}",
                     "title": pr["title"], "head": pr["head"], "owner": pr["owner"], "bucket": pr["bucket"],
                     "status": status_of(pr), "checks": pr["checks"], "conflict": pr["mergeable"] == "CONFLICTING",
                     "size": pr["size"]}
            if card and pr["standing"]:
                entry["postedVerdict"] = {"verdict": pr["standing"].verdict, **notes_of(pr["standing"])}
            elif card and pr["prior"]:
                entry["priorVerdict"] = {"verdict": pr["prior"].verdict, "head": pr["prior"].head, **notes_of(pr["prior"])}
            collected_prs.append(entry)
            heads[ref] = pr["head"]
            diff = None
            if pr["diff"] is not None:
                diff = f"diffs/{name}.diff"
                files[diff] = pr["diff"]
            pin = self.pins[pr["repo"]]
            reader = {
                "ref": ref, "head": pr["head"], "read": "card" if card else "hold-test", "url": entry["url"],
                "title": pr["title"], "author": pr["author"], "body": clip(pr["body"], BODY_LIMIT),
                "baseBranch": pr["base"], "reviewRequested": pr["requested"], "ownership": pr["ownership"], "isCrossRepository": pr["isCrossRepository"],
                "labels": pr["labels"], "owner": pr["owner"], "bucket": pr["bucket"],
                "checks": pr["checks"], "conflict": entry["conflict"], "status": entry["status"],
                "repo": {"name": pr["repo"], "defaultBranch": pin["defaultBranch"], "policySha": pin["policySha"],
                         "visibility": pin["visibility"]},
                "diff": diff, "changedPaths": pr["paths"], "issues": pr["issues"], "notices": pr["notices"],
            }
            if card:
                reader.update(
                    headCommittedAt=pr["committed"], failingChecks=pr["failingChecks"],
                    reviews=pr["reviews"], threads=pr["threads"],
                    comments=[{"author": login_of(comment), "createdAt": comment.get("createdAt"),
                               "body": clip(comment.get("body"), COMMENT_LIMIT)} for comment in pr["comments"]])
            files[f"inputs/{name}.json"] = dump(reader)
            index[ref] = {"read": reader["read"], "input": f"inputs/{name}.json", "diff": diff, "block": f"blocks/{name}.json"}

        owners = ", ".join(sorted(self.owners, key=str.lower)) or "no readable repository"
        collected = {
            "scope": f"{len(collected_prs)} open pull request{'' if len(collected_prs) == 1 else 's'} across {owners} · "
                     "nothing has been written to GitHub",
            "generated": datetime.now().astimezone().strftime("Collected %Y-%m-%d %H:%M %Z"),
            "notices": self.notices, "prs": collected_prs, "merged": self.merged,
        }
        refusals = schema.validate_collected(collected)
        if refusals:
            raise Refused("the collected facts do not fit the round schema: " + "; ".join(refusals))
        files["reader-inputs.json"] = dump({"operator": self.operator, "repos": dict(sorted(self.pins.items())), "prs": index})
        files["heads.json"] = dump(heads)
        files["collected.json"] = dump(collected)
        return files

    def summary(self) -> str:
        cards = sum(1 for pr in self.prs if pr["bucket"] != schema.ROW_BUCKET)
        return (f"Collected {cards} cards and {len(self.prs) - cards} in-flight rows; audited "
                f"{sum(audit['checked'] for audit in self.merged)} merges in {len(self.merged)} repositories, "
                f"{sum(len(audit['failing']) for audit in self.merged)} without merge authority; "
                f"{len(self.notices)} notices")


def refuse_inside_repository(out_dir: Path) -> None:
    if out_dir.exists() and not out_dir.is_dir():
        raise Refused(f"{out_dir} is not a directory")
    if out_dir.is_dir() and any(out_dir.iterdir()):
        raise Refused(f"{out_dir} already contains files; use an empty directory for the new round")
    for folder in (out_dir, *out_dir.parents):
        if (folder / ".git").exists():
            raise Refused(f"{out_dir} is inside the repository at {folder}; a round's files hold private pull "
                          "request content, so name a directory outside any repository")


def write_files(out_dir: Path, files: dict[str, str]) -> None:
    out_dir.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Publish the complete directory together. rename refuses a nonempty destination.
    with tempfile.TemporaryDirectory(dir=out_dir.parent) as temporary:
        stage = Path(temporary)
        for folder in ("inputs", "diffs", "blocks"):
            (stage / folder).mkdir(mode=0o700)
        for name, text in files.items():
            descriptor = os.open(stage / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(text)
        stage.replace(out_dir)


def rate_limit_message(resource: str) -> str:
    """Name when the spent limit resets. Reading the rate limit does not count against it."""
    try:
        resources = gh_json("api", "rate_limit").get("resources") or {}
    except (ReadFailed, RateLimited, AttributeError):
        resources = {}
    spent = {name: entry for name, entry in resources.items()
             if isinstance(entry, dict) and entry.get("remaining") == 0 and isinstance(entry.get("reset"), int)}
    name = resource if resource in spent or not spent else min(spent, key=lambda key: spent[key]["reset"])
    reset = (spent.get(name) or resources.get(name) or {}).get("reset")
    if not isinstance(reset, int):
        return f"GitHub's primary rate limit ({name}) is spent and its reset time could not be read. Nothing was written."
    at = datetime.fromtimestamp(reset, timezone.utc)
    return (f"GitHub's primary rate limit ({name}) is spent. It resets at {at.strftime(TIME_FORMAT)} "
            f"({at.astimezone().strftime('%H:%M %Z')}). Nothing was written; collect again after that.")


def a_repo(value: str) -> str:
    if repo_name(value) is None:
        raise argparse.ArgumentTypeError(f"{value!r} is not <owner>/<repo>")
    return value


def an_owner(value: str) -> str:
    if not LOGIN_RE.match(value):
        raise argparse.ArgumentTypeError(f"{value!r} is not a GitHub owner name")
    return value


def a_since(value: str) -> str:
    for pattern in ("%Y-%m-%d", TIME_FORMAT):
        try:
            return datetime.strptime(value, pattern).strftime(TIME_FORMAT)
        except ValueError:
            continue
    raise argparse.ArgumentTypeError(f"{value!r} is not YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect a reviewing-prs round from GitHub with read-only gh calls.")
    parser.add_argument("out_dir", type=Path, help="Private directory outside any repository to write the round's files in")
    parser.add_argument("--repo", action="append", default=[], type=a_repo, metavar="OWNER/REPO",
                        help="Limit the round to this repository; may repeat")
    parser.add_argument("--owner", action="append", default=[], type=an_owner,
                        help="Limit the round to this owner's repositories; may repeat")
    parser.add_argument("--since", type=a_since, default=None, metavar="TIME",
                        help="Audit merges from this UTC time (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ) in every repository")
    args = parser.parse_args(argv)
    started = datetime.now(timezone.utc)
    try:
        out_dir = args.out_dir.expanduser().resolve()
        refuse_inside_repository(out_dir)
        try:
            state = schema.read_audit_state(schema.audit_state_path())
        except ValueError as error:
            raise Refused(str(error)) from error
        collector = Collector(args, state, started)
        collector.collect()
        write_files(out_dir, collector.files())
    except RateLimited as limited:
        print(f"collect-round: {rate_limit_message(str(limited))}", file=sys.stderr)
        return EXIT_RATE_LIMITED
    except (Refused, OSError) as error:
        print(f"collect-round: {error}", file=sys.stderr)
        return EXIT_REFUSED
    print(collector.summary())
    for notice in collector.notices:
        print(f"notice: {notice}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
