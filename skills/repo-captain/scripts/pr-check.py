#!/usr/bin/env python3
"""Tell the repo-captain wake loop whether GitHub pull-request state moved.

One read-only GraphQL query becomes a structural snapshot that stores no titles,
branch names, or bodies; bodies are read only to skip the Captain's own `Fleet:`
receipts and to list in each delta's `ownerless` the same-repository pull
requests with no column-0 `Owner:` line. Same-repository open pull requests whose
head branch is listed in $state/ignore-branches advance the snapshot without waking.
Exit 0: nothing moved. Exit 10: wake the Captain and read pr-delta.json.
Exit 1: the fetch failed below the wake threshold.

What counts as moved: on an open pull request, its head, mergeability,
merge-state or merge-queue status, an unresolved inline thread, a
CHANGES_REQUESTED review, or the operator's own top-level comment; on a pull
request merged in the last 24 hours, its merge-commit CI changing or staying
absent 10 minutes after the merge. Bot comments, comment-only reviews and the
Captain's own `Fleet:` receipts, which it posts under the operator's login,
do not count; a `Verdict:` comment does.

Polling degrades on an authentication error, the third consecutive failed
poll, or more open pull requests than the query's newest 50. It wakes once
per episode: a clean poll ends an error episode, and a poll that sees every
open pull request ends a truncation episode. Until then the wake loop's
heartbeat and sweep drive full rereads.

Until the Captain claims pr-delta.json by renaming it to pr-delta.read.json,
each new change unions into the unclaimed file and a `degraded` file stays as
written, so no unread change is lost.

Why ignore-branches: while a worker runs lfg or babysits its own pull
request, it answers that pull request's movement itself and the Captain waits
for its worker_done. So a same-repository open pull request on a listed
branch is dropped from the delta, while its snapshot still advances without
storing the branch name, and unlisting the branch after worker_done causes no
catch-up wake. Everything else still wakes within one poll: other open pull
requests (held, past worker_done, or opened by hand), operator verdicts and
merge-queue ejections once the branch is unlisted, any merge or close of a
listed pull request, default-branch CI after a merge, and fork pull requests
(isCrossRepository), even on a listed branch name.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone

QUERY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    openPRs: pullRequests(states: OPEN, first: 50, orderBy: {field: CREATED_AT, direction: DESC}) {
      pageInfo { hasNextPage } nodes {
        number body headRefName isCrossRepository headRefOid mergeable mergeStateStatus mergeQueueEntry { state }
        reviewThreads(last: 50) { nodes { isResolved comments(last: 20) { nodes { updatedAt } } } }
        latestOpinionatedReviews(first: 10) { nodes { state updatedAt } }
        comments(last: 10) { nodes { id body updatedAt author { login } } }
      }
    }
    mergedPRs: pullRequests(states: MERGED, first: 50, orderBy: {field: UPDATED_AT, direction: DESC}) {
      nodes { number mergedAt mergeCommit { oid statusCheckRollup { state } } }
    }
  }
}
"""
EXIT_UNCHANGED, EXIT_FAILED, EXIT_WAKE = 0, 1, 10
CI_ABSENT_AFTER_MERGE_SECONDS, RECENT_MERGE_SECONDS = 600, 24 * 3600
ERROR_LIMIT = 3
AUTH_MARKERS = ("401", "bad credentials", "authentication", "gh auth login")


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def read_json(path: str, default):
    try:
        with open(path, encoding="utf-8") as handle:
            value = json.load(handle)
    except (OSError, ValueError):
        return default
    return value if isinstance(value, dict) else default


def read_branches(path: str) -> set:
    try:
        with open(path, encoding="utf-8") as handle:
            return {line.strip() for line in handle if line.strip()}
    except (OSError, ValueError):
        return set()


def write_json(path: str, value) -> None:
    fd, temp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".pr-check-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, indent=1, sort_keys=True)
        os.replace(temp, path)
    except BaseException:
        os.unlink(temp)
        raise


def fetch(repo: str) -> dict:
    owner, _, name = repo.partition("/")
    result = subprocess.run(
        ["gh", "api", "graphql", "-f", "query=" + QUERY, "-f", "owner=" + owner, "-f", "name=" + name],
        capture_output=True, text=True, timeout=120, check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr)
    payload = json.loads(result.stdout)
    if payload.get("errors"):
        raise RuntimeError("GraphQL errors")
    return payload["data"]["repository"]


def open_entry(pr: dict, operator: str) -> dict:
    unresolved = [thread for thread in pr["reviewThreads"]["nodes"] if not thread["isResolved"]]
    thread_times = [c["updatedAt"] for thread in unresolved for c in thread["comments"]["nodes"]]
    changes = [r["updatedAt"] for r in pr["latestOpinionatedReviews"]["nodes"] if r["state"] == "CHANGES_REQUESTED"]
    mine = [c for c in pr["comments"]["nodes"]  # the Captain posts its Fleet: receipts as the operator
            if (c.get("author") or {}).get("login") == operator and not (c.get("body") or "").startswith("Fleet:")]
    latest = max(mine, key=lambda c: (c["updatedAt"], c["id"]), default=None)
    queue = pr.get("mergeQueueEntry")
    return {
        "headRefOid": pr["headRefOid"],
        "mergeable": pr["mergeable"],
        "mergeStateStatus": pr["mergeStateStatus"],
        "mergeQueueState": queue["state"] if queue else None,
        "unresolvedThreads": len(unresolved),
        "unresolvedUpdatedAt": max(thread_times, default=None),
        "changesRequested": len(changes),
        "changesRequestedAt": max(changes, default=None),
        "operatorComment": [latest["id"], latest["updatedAt"]] if latest else None,
    }


def merged_entry(pr: dict, now: datetime) -> dict:
    commit = pr.get("mergeCommit") or {}
    rollup = commit.get("statusCheckRollup")
    absent = rollup is None and (now - parse_time(pr["mergedAt"])).total_seconds() >= CI_ABSENT_AFTER_MERGE_SECONDS
    return {"mergeCommitOid": commit.get("oid"), "ciState": rollup["state"] if rollup else None, "ciAbsent10m": absent}


def moved(old: dict, new: dict, report_removed: bool) -> dict:
    changes = {}
    for number in set(old) | set(new):
        if number not in old:
            changes[number] = ["added"]
        elif number not in new:
            if report_removed:
                changes[number] = ["removed"]
        else:
            fields = sorted(key for key in new[number] if old[number].get(key) != new[number][key])
            if fields:
                changes[number] = fields
    return changes


def main() -> int:
    parser = argparse.ArgumentParser(description="Report whether pull-request state moved since the last poll.")
    parser.add_argument("--repo", required=True, help="OWNER/NAME of the watched repository")
    parser.add_argument("--operator", required=True, help="the operator's exact GitHub login")
    parser.add_argument("--state", required=True, help="the Captain's state folder")
    args = parser.parse_args()
    snapshot_path, delta_path, errors_path = (
        os.path.join(args.state, f"pr-{name}.json") for name in ("snapshot", "delta", "check-errors")
    )
    now = datetime.now(timezone.utc)
    checked_at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        repository = fetch(args.repo)
        snapshot = {
            "open": {str(pr["number"]): open_entry(pr, args.operator) for pr in repository["openPRs"]["nodes"]},
            "merged": {str(pr["number"]): merged_entry(pr, now) for pr in repository["mergedPRs"]["nodes"]
                       if (now - parse_time(pr["mergedAt"])).total_seconds() < RECENT_MERGE_SECONDS},
            "truncated": repository["openPRs"]["pageInfo"]["hasNextPage"],
        }
    except Exception as error:
        errors = read_json(errors_path, {"count": 0, "reported": False})
        errors["count"] += 1
        auth = isinstance(error, RuntimeError) and any(marker in str(error).lower() for marker in AUTH_MARKERS)
        wake = not errors["reported"] and (auth or errors["count"] >= ERROR_LIMIT)
        if wake:
            write_json(delta_path, {"kind": "degraded", "checkedAt": checked_at, "errors": errors["count"]})
            errors["reported"] = True
        write_json(errors_path, errors)
        return EXIT_WAKE if wake else EXIT_FAILED
    if os.path.exists(errors_path):
        os.unlink(errors_path)
    old = read_json(snapshot_path, {})
    for number, entry in snapshot["open"].items():  # an operator comment that scrolled out of the window still stands
        if entry["operatorComment"] is None:
            entry["operatorComment"] = old.get("open", {}).get(number, {}).get("operatorComment")
    if snapshot["truncated"]:  # more open PRs than the window: wake once per episode and never diff a partial set
        if not old.get("truncated"):
            write_json(delta_path, {"kind": "degraded", "checkedAt": checked_at, "reason": "truncated"})
        write_json(snapshot_path, snapshot)
        return EXIT_UNCHANGED if old.get("truncated") else EXIT_WAKE
    ignored = read_branches(os.path.join(args.state, "ignore-branches"))
    ignored_open = {str(pr["number"]) for pr in repository["openPRs"]["nodes"]
                    if not pr.get("isCrossRepository") and pr.get("headRefName") in ignored}
    ownerless = sorted((str(pr["number"]) for pr in repository["openPRs"]["nodes"] if not pr.get("isCrossRepository")
                        and str(pr["number"]) not in ignored_open and not any(line[:6].lower() == "owner:" for line
                        in (pr.get("body") or "").replace("\r\n", "\n").split("\n"))), key=int)
    raw_open = moved(old.get("open", {}), snapshot["open"], report_removed=True)
    delta = {
        "open": {number: fields for number, fields in raw_open.items() if number not in ignored_open},
        "merged": moved(old.get("merged", {}), snapshot["merged"], report_removed=False),
    }
    if not delta["open"] and not delta["merged"]:
        if raw_open or old.get("truncated"):
            write_json(snapshot_path, snapshot)
        return EXIT_UNCHANGED
    previous = read_json(delta_path, {})  # still unclaimed: the Captain renames it when it reads it
    if previous.get("kind") != "degraded":
        for section, changes in delta.items():
            for number, fields in previous.get(section, {}).items():
                changes[number] = sorted(set(fields) | set(changes.get(number, [])))
        write_json(delta_path, {"kind": "delta", "checkedAt": checked_at, **delta, "ownerless": ownerless})
    write_json(snapshot_path, snapshot)
    return EXIT_WAKE


if __name__ == "__main__":
    raise SystemExit(main())
