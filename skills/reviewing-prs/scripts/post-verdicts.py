#!/usr/bin/env python3
"""Prepare an exact echo of a Review Round, then apply its confirmed digest."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

sys.dont_write_bytecode = True

from receipts import Verdict, newest_verdict, ownership, verdicts_and_holds
from round_schema import HEAD_RE, ref_of, validate_results

ACTIONS = {"merge", "request changes", "defer", "not applicable"}
COMMENTS = {"merge", "request changes"}
LINE = re.compile(r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+#[1-9][0-9]*) @ ([0-9a-f]{40})")


class Refused(ValueError):
    pass


class Unknown(Refused):
    """The remote might have accepted a write whose response was lost."""


def digest(contents):
    return hashlib.sha256(contents).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def save(path, value):
    contents = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        try:
            temp.write(contents)
            temp.flush()
            os.fsync(temp.fileno())
            os.replace(temp.name, path)
        finally:
            Path(temp.name).unlink(missing_ok=True)
    return digest(contents)


def api(endpoint, *options, method=None, payload=None):
    args = ["gh", "api", "--hostname", "github.com", endpoint, *options]
    if method:
        args += ["--method", method, "--input", "-"]
    try:
        reply = subprocess.run(args, input=json.dumps(payload) if method else None, text=True,
                               capture_output=True, timeout=90, check=False)
    except subprocess.TimeoutExpired as exc:
        raise (Unknown if method else Refused)(f"Timed out reading the response from {endpoint}.") from exc
    if reply.returncode:
        # A transport error or 5xx can arrive after GitHub accepted the write.
        definite = re.search(r"\bHTTP 4\d\d\b", reply.stderr)
        error = Unknown if method and not definite else Refused
        raise error(f"GitHub could not confirm {method or 'GET'} {endpoint}: {plain(reply.stderr.strip())}")
    return reply.stdout


def api_json(endpoint, *options, method=None, payload=None):
    text = api(endpoint, *options, method=method, payload=payload)
    try:
        return json.loads(text)
    except ValueError as exc:
        raise (Unknown if method else Refused)(f"Unreadable GitHub response for {endpoint}.") from exc


def plain(value):
    """Untrusted display fields must stay on one terminal line."""
    return "".join(c if c.isprintable() else " " for c in str(value))


def facts(entry, operator):
    repo, number = entry["ref"].split("#")
    path = f"repos/{repo}"
    pages = api_json(f"{path}/issues/{number}/comments?per_page=100", "--paginate", "--slurp")
    comments = [{"author": {"login": c["user"]["login"]} if c["user"] else None,
                 "createdAt": c["created_at"], "body": c["body"]} for page in pages for c in page]
    newest = newest_verdict(comments, operator)
    events = verdicts_and_holds(comments, operator)
    # Read the branch, ownership and requested reviewers last, immediately before writing.
    pr = api_json(f"{path}/pulls/{number}")
    if pr["state"] != "open":
        raise Refused("The pull request closed.")
    base, head_repo = pr["base"], pr["head"]["repo"]
    if base["repo"]["full_name"].casefold() != repo.casefold() or base["ref"] != entry["base"]:
        raise Refused("The reviewed base changed.")
    if base["repo"]["visibility"].upper() != entry["visibility"]:
        raise Refused("Repository visibility changed. Scrub the notes and prepare again.")
    if head_repo is None:
        raise Refused("The head repository is unavailable.")
    author = pr["user"]["login"]
    # GraphQL Bot.login omits the REST app-account suffix on these authors.
    if pr["user"].get("type") == "Bot" and author.endswith("[bot]") and entry["author"] == author[:-5]:
        author = author[:-5]
    cross = head_repo["full_name"].casefold() != repo.casefold()
    owned = ownership(pr["body"], author, cross, operator)
    if author != entry["author"] or asdict(owned) != entry["ownership"]:
        raise Refused("The reviewed ownership changed.")
    return {"newest": tagged(newest), "latest": {"event": tagged(events[-1] if events else None), "count": len(events)},
            "head": pr["head"]["sha"],
            "title": pr["title"], "requested": any(r["login"] == operator for r in pr["requested_reviewers"]),
            "team": bool(pr["requested_teams"])}


def tagged(event):
    """A verdict or receipt as a plain dict whose `kind` says which it is."""
    if event is None:
        return None
    return {"kind": "verdict", **asdict(event)} if isinstance(event, Verdict) else asdict(event)


def same_comment(event, entry):
    """True when `event` is a verdict comment with this line's head, verdict and notes."""
    return bool(event) and event["kind"] == "verdict" and all(event[key] == entry[key] for key in ("head", "verdict", "notes"))


def report_next(entry):
    if entry["verdict"] == "defer":
        return "Operator may return to this pull request."
    if entry["verdict"] == "not applicable":
        return "Author handles any remaining review requests."
    if entry["ownership"]["kind"] == "trusted" and entry["owner"] != "Review only":
        return f"{plain(entry['ownership']['role'])} acts on the verdict."
    return "Operator merges it or hands it to an agent."


def prepare(root, lines):
    cards = {}
    for pr in load(root / "round.json")["prs"]:
        ref = ref_of(pr)
        if not ref or ref in cards:
            raise Refused("Round contains a missing or duplicate pull request reference.")
        cards[ref] = pr
    heads = load(root / "heads.json")
    index = load(root / "reader-inputs.json")
    operator = index["operator"]
    if api_json("user")["login"] != operator:
        raise Refused("The authenticated login differs from the collecting operator.")
    entries, rejected, seen, echoes = [], [], set(), []
    for i, line in enumerate(lines.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            # Chat clients can trim the space after an empty notes delimiter.
            if line.endswith(" |"):
                line += " "
            address, action, notes = line.split(" | ", 2)
            match = LINE.fullmatch(address)
            if not match:
                raise Refused("Expected owner/repo#number @ full head.")
            ref, head = match.group(1), match.group(2)
            if ref not in cards:
                raise Refused("Unknown pull request or no verdict card.")
            if heads.get(ref) != head or cards[ref]["head"] != head:
                raise Refused("Wrong reviewed head.")
            if action not in ACTIONS:
                raise Refused("Unknown verdict.")
            if ref in seen:
                raise Refused("Duplicate line for this pull request.")
            seen.add(ref)
            source = load(root / index["prs"][ref]["input"])
            if source["ref"] != ref or source["head"] != head or source["repo"]["name"] != ref.split("#")[0]:
                raise Refused("Collection input disagrees with the reviewed head or repository.")
            notes = " ".join(notes.split()).replace('"', "'")
            if any(not c.isprintable() for c in notes):
                raise Refused("Remove control characters from the note before preparing.")
            entry = {"ref": ref, "head": head, "verdict": action, "notes": notes, "owner": source["owner"],
                     "ownership": source["ownership"], "author": source["author"], "base": source["baseBranch"],
                     "visibility": source["repo"]["visibility"]}
            live = facts(entry, operator)
            # Apply posts only while the newest verdict-or-hold comment and their count are still these.
            prior = live["newest"]
            moved = live["head"] != head
            entry.update(prior=live["latest"], requested=live["requested"], review=live["requested"] and not moved and action in COMMENTS,
                         remove=live["requested"] and action == "not applicable" and not moved)
            detail = [f"{ref}  {plain(live['title'])}",
                      f"Author {plain(entry['author'])} · {plain(entry['owner'])} · base {plain(entry['base'])}",
                      f"Reviewed {head} · {action}"]
            if moved:
                detail.append("Head moved to " + live["head"] + ". Leave any review request open.")
            if action in COMMENTS:
                body = f'Verdict: {action}\nHead: {head}\nNotes: "{notes}"'
                body_hash = digest(body.encode())
                (root / (body_hash + ".body")).write_bytes(body.encode())
                entry["bodyHash"] = body_hash
                if same_comment(live["latest"]["event"], entry):
                    detail.append("Identical verdict already posted. Skip the comment.")
                elif same_comment(prior, entry):
                    detail.append("A hold came after the identical verdict. Post this comment again.")
                elif prior and prior["verdict"] == action:
                    detail.append("Add a second comment with the new notes or reviewed head.")
                elif prior:
                    detail.append("Replace the newest posted verdict with this comment.")
                else:
                    detail.append("Post this comment.")
                detail.append(body)
            elif action == "defer":
                detail.append("No write.")
            else:
                detail.append("No verdict comment.")
            if action not in COMMENTS and prior and prior["verdict"] == "merge":
                detail.append(f"{action.capitalize()} does not retract the posted Merge.")
            if entry["review"]:
                detail.append("Submit an approval review." if action == "merge" else "Submit a request-changes review.")
            elif entry["remove"]:
                detail.append(f"Remove requested reviewer {operator}.")
            else:
                detail.append("No review or reviewer removal.")
            if live["team"]:
                detail.append("Team review requests stay open.")
            detail.append(report_next(entry))
            entries.append(entry)
            echoes.append("\n".join(detail))
        except (ValueError, KeyError, TypeError, OSError) as exc:
            rejected.append(f"Rejected line {i}: {plain(exc)}")
    plan_id = save(root / "plan.json", {"confirmation": secrets.token_hex(16), "operator": operator, "entries": entries})
    for block in [*echoes, *rejected]:
        print(block, end="\n\n")
    print(f"Prepared {len(entries)}. Rejected {len(rejected)}. Plan SHA-256 {plan_id}")
    return 0 if entries else 1


def answer_request(entry, operator, body, live, earlier, result, path, results):
    """Consume this confirmation once, even if GitHub later requests another review."""
    previous = next((r["review"] for r in reversed(earlier)
                     if r.get("review") in {"submitted", "removed reviewer", "no request remains", "unknown"}), None)
    if previous in {"submitted", "removed reviewer", "no request remains"}:
        result["review"] = previous
        if live["requested"]:
            result["difference"] = "New review request left open; the confirmed action already finished."
        return False
    if not live["requested"]:
        result["review"] = "no request remains"
        return False
    if previous == "unknown":
        raise Refused("The previous review action may have succeeded. Prepare and confirm a new echo for the open request.")

    # If the process dies during the request, a retry must reconcile an unknown outcome.
    result["review"] = "unknown"
    save(path, results)
    repo, number = entry["ref"].split("#")
    endpoint = f"repos/{repo}/pulls/{number}"
    try:
        if entry["remove"]:
            api(endpoint + "/requested_reviewers", method="DELETE", payload={"reviewers": [operator]})
            result["review"] = "removed reviewer"
        else:
            api(endpoint + "/reviews", method="POST",
                payload={"body": body, "commit_id": entry["head"],
                         "event": "APPROVE" if entry["verdict"] == "merge" else "REQUEST_CHANGES"})
            result["review"] = "submitted"
    except Unknown:
        raise
    except (Refused, OSError):
        result["review"] = "refused"
        raise
    return True


def apply(root, plan_id):
    data = (root / "plan.json").read_bytes()
    if digest(data) != plan_id:
        raise Refused("Plan differs from the confirmed echo.")
    plan = json.loads(data)
    operator = plan["operator"]
    if api_json("user")["login"] != operator:
        raise Refused("The authenticated login changed.")
    heads = load(root / "heads.json")
    bodies = {}
    for entry in plan["entries"]:
        if heads.get(entry["ref"]) != entry["head"] or not HEAD_RE.fullmatch(entry["head"]):
            raise Refused(f"{entry['ref']}: reviewed head differs from heads.json.")
        if entry["verdict"] in COMMENTS:
            checked = entry["bodyHash"]
            contents = (root / (checked + ".body")).read_bytes()
            if digest(contents) != checked:
                raise Refused(f"{entry['ref']}: prepared body changed.")
            bodies[entry["ref"]] = contents.decode("utf-8")

    path = root / "results.json"
    results = load(path) if path.exists() else {"results": []}
    errors = validate_results(results)
    if errors:
        raise Refused("Invalid existing results: " + "; ".join(errors))
    any_write, failed = False, False
    for entry in plan["entries"]:
        ref = entry["ref"]
        repo, number = ref.split("#")
        prefix = f"repos/{repo}"
        result = {k: entry[k] for k in ("ref", "head", "verdict", "notes")}
        result.update(posted=False, comment="none", review="none", next=report_next(entry))
        result["plan"] = plan_id
        earlier = [r for r in results["results"] if r.get("plan") == plan_id and r["ref"] == ref]
        results["results"].append(result)
        step = None
        try:
            live = facts(entry, operator)
            moved = live["head"] != entry["head"]
            if moved:
                result["difference"] = "Head moved. Leave the review request open."
            action = entry["verdict"]
            if action in COMMENTS:
                if same_comment(live["latest"]["event"], entry):
                    result.update(posted=True, comment="already posted")
                else:
                    if live["latest"] != entry["prior"] or any(r["posted"] for r in earlier):
                        raise Refused("The verdict history changed. Prepare and confirm a new echo.")
                    step = "comment"
                    sent = api_json(f"{prefix}/issues/{number}/comments", method="POST", payload={"body": bodies[ref]})
                    any_write = True
                    result.update(posted=True, comment="posted", url=sent["html_url"])
                    step = None
                    save(path, results)
                if entry["review"] and not moved:
                    live = facts(entry, operator)
                    if live["head"] != entry["head"]:
                        result["difference"] = "Head moved. Leave the review request open."
                    elif not same_comment(live["latest"]["event"], entry):
                        raise Refused("Verdict changed before submitting the review.")
                    else:
                        any_write |= answer_request(entry, operator, bodies[ref], live, earlier, result, path, results)
            elif action == "not applicable" and entry["remove"] and not moved:
                any_write |= answer_request(entry, operator, None, live, earlier, result, path, results)
            if live["requested"] and result["review"] == "none":
                result["request"] = ("The direct review request appeared after preparation and stays open."
                                     if entry.get("requested") is False else "The direct review request stays open.")
            if live["team"]:
                result["team"] = "Team request stays open."
        except (ValueError, KeyError, TypeError, OSError) as exc:
            failed = True
            result["error"] = plain(exc)
            if step:
                result[step] = "unknown" if isinstance(exc, Unknown) else "refused"
            any_write |= isinstance(exc, Unknown)
        try:
            save(path, results)
        except OSError as exc:
            print(f"Cannot record outcomes for {ref}: {exc}. Reread by applying the confirmed plan again.", file=sys.stderr)
            return 2 if any_write else 1
        print(json.dumps(result, ensure_ascii=True))
    return (2 if any_write else 1) if failed else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    pre = commands.add_parser("prepare")
    pre.add_argument("round_dir", type=Path)
    pre.add_argument("lines", type=Path)
    post = commands.add_parser("apply")
    post.add_argument("round_dir", type=Path)
    post.add_argument("plan_sha256")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        # The whole round shares a single writer, including prepare and retries.
        with (args.round_dir / ".posting.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if args.operation == "prepare":
                return prepare(args.round_dir, args.lines)
            return apply(args.round_dir, args.plan_sha256)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"post-verdicts: {plain(exc)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
