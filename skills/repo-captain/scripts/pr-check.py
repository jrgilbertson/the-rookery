#!/usr/bin/env python3
"""Tell the repo-captain wake loop whether GitHub pull-request state moved.

One read-only GraphQL query becomes a structural snapshot (no titles, branch
names, or comment bodies). Exit 0: nothing moved. Exit 10: wake the Captain and
read pr-delta.json. Exit 1: the fetch failed below the wake threshold.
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
    openPRs: pullRequests(states: OPEN, first: 20, orderBy: {field: CREATED_AT, direction: DESC}) {
      nodes {
        number headRefOid mergeable mergeStateStatus mergeQueueEntry { state }
        reviewThreads(first: 50) { nodes { isResolved comments(last: 1) { nodes { updatedAt } } } }
        reviews(last: 10) { nodes { state updatedAt } }
        comments(last: 10) { nodes { id updatedAt author { login } } }
      }
    }
    mergedPRs: pullRequests(states: MERGED, first: 10, orderBy: {field: UPDATED_AT, direction: DESC}) {
      nodes { number mergedAt mergeCommit { oid statusCheckRollup { state } } }
    }
  }
}
"""
CI_ABSENT_SECONDS = 600  # push CI counts as absent once a merge is 10 minutes old
FRESH_SECONDS = 600  # an unread delta younger than this absorbs the next one
ERROR_LIMIT = 3
AUTH_MARKERS = ("401", "bad credentials", "authentication", "gh auth login")


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def read_json(path: str, default):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return default


def write_json(path: str, value) -> None:
    fd, temp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".pr-check-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, indent=1, sort_keys=True)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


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
    changes = [r["updatedAt"] for r in pr["reviews"]["nodes"] if r["state"] == "CHANGES_REQUESTED"]
    comments = [c for c in pr["comments"]["nodes"] if (c.get("author") or {}).get("login") == operator]
    mine = [(c["updatedAt"], c["id"]) for c in comments]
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
        "operatorComment": list(reversed(max(mine))) if mine else None,
    }


def merged_entry(pr: dict, now: datetime) -> dict:
    commit = pr.get("mergeCommit") or {}
    rollup = commit.get("statusCheckRollup")
    absent = rollup is None and (now - parse_time(pr["mergedAt"])).total_seconds() >= CI_ABSENT_SECONDS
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
            "merged": {str(pr["number"]): merged_entry(pr, now) for pr in repository["mergedPRs"]["nodes"]},
        }
    except Exception as error:  # a failed or unreadable poll counts toward the wake threshold
        errors = read_json(errors_path, {"count": 0, "reported": False})
        errors["count"] += 1
        auth = any(marker in str(error).lower() for marker in AUTH_MARKERS)
        wake = not errors["reported"] and (auth or errors["count"] >= ERROR_LIMIT)
        if wake:
            write_json(delta_path, {"kind": "degraded", "checkedAt": checked_at, "errors": errors["count"]})
            errors["reported"] = True
        write_json(errors_path, errors)
        return 10 if wake else 1
    if os.path.exists(errors_path):
        os.unlink(errors_path)
    old = read_json(snapshot_path, {})
    delta = {
        "open": moved(old.get("open", {}), snapshot["open"], report_removed=True),
        "merged": moved(old.get("merged", {}), snapshot["merged"], report_removed=False),
    }
    if not delta["open"] and not delta["merged"]:
        return 0
    previous = read_json(delta_path, {})
    try:
        age = (now - parse_time(previous["checkedAt"])).total_seconds()
        fresh = previous["kind"] == "delta" and age < FRESH_SECONDS
    except (KeyError, TypeError, ValueError, AttributeError):
        fresh = False
    if fresh:
        for section, changes in delta.items():
            for number, fields in previous.get(section, {}).items():
                changes[number] = sorted(set(fields) | set(changes.get(number, [])))
    write_json(delta_path, {"kind": "delta", "checkedAt": checked_at, **delta})
    write_json(snapshot_path, snapshot)
    return 10


if __name__ == "__main__":
    raise SystemExit(main())
