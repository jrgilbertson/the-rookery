#!/usr/bin/env python3
"""Identify staged case inputs and export observable Claude turns for owner review."""
import argparse
import getpass
import hashlib
import json
import math
import os
import re
import shutil
import socket
import sys
from pathlib import Path

SLUG = re.compile(r"[a-z0-9][a-z0-9-]*")
ARMS = {"claude-skill": "Claude with skill", "claude-baseline": "Claude baseline"}
PRIVATE_PATH = re.compile(r"(?:/(?:Users|home)/[^/\s`'\"<>]+|/(?:private/var|var/folders)/[^\s`'\"<>]*|~(?=/))")
TOKEN = re.compile(r"\b(?:sk-[\w-]{8,}|(?:sk|rk)_(?:live|test)_[\w]+|glpat-[\w-]+|npm_[\w]+|gh[pousr]_[\w]+|github_pat_[\w]+|xox[baprs]-[\w-]+|AKIA[A-Z0-9]{16})\b")
CREDENTIAL_KEY = r"(?:[\w-]*(?:api[_-]?key|password|token|secret)|authorization)"
CREDENTIAL_PREFIX = rf"""\b(?:bearer\s+|{CREDENTIAL_KEY}["']?\s*[:=]\s*)"""
CREDENTIAL = re.compile(
    rf'({CREDENTIAL_PREFIX})(?!"<credential>")'
    r"""(?:(?:bearer|basic)\s+[^\s<>"']+|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|[^\s"'`,;}{<>]+)""", re.I)
UNTERMINATED_CREDENTIAL = re.compile(rf"""{CREDENTIAL_PREFIX}["'](?!<credential>["'])""", re.I)
# Unstructured credential material and unrecognized private paths need manual review.
RESIDUAL = re.compile(r"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----|\beyJ[\w-]+\.[\w-]+\.[\w-]+|[A-Za-z]:[\\/]Users[\\/]|/(?:home|Users|private/var|var/folders)/", re.I)
HIDDEN = {"thinking", "redacted_thinking"}


class RecordError(ValueError):
    """Safe diagnostic without private input."""


def require(ok, message):
    if not ok:
        raise RecordError(message)


def regular(root, path):
    require(path.is_relative_to(root) and path.resolve() == path and path.is_file(),
            "Missing or linked input file")
    return path


def case_hash(root):
    cases = root / "cases"
    require(cases.is_dir() and not cases.is_symlink(), "Missing cases directory")
    inputs = {}
    for path in [cases, *(root / name for name in
                 ("fixture.py", "fixtures", "suite-assertions.cjs", "suite-checks.mjs"))]:
        require(not path.is_symlink(), "Linked case input")
        for item in path.rglob("*") if path.is_dir() else [path]:
            require(not item.is_symlink(), "Linked case input")
            if item.exists() and not item.is_dir():
                inputs[os.fsencode(item.relative_to(root))] = regular(root, item)
    if (root / "checks.mjs").exists() and not (root / "promptfooconfig.cjs").exists():
        require(b"suite-checks.mjs" not in inputs, "Ambiguous suite checks")
        inputs[b"suite-checks.mjs"] = regular(root, root / "checks.mjs")
    require(any(name.startswith(b"cases/") for name in inputs), "Empty case set")
    digest = hashlib.sha256()
    for name, path in sorted(inputs.items()):
        digest.update(name + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def run_spellings(named, work):
    """Absolute paths that name the run, longest first so no replacement leaves a partial prefix."""
    # A transcript may log the path the caller gave or the resolved one; macOS links /var to /private/var.
    candidates = {os.path.abspath(named), str(work)}
    if str(work).startswith("/private/"):
        candidates.add(str(work).removeprefix("/private"))
    return sorted((path for path in candidates if Path(path).resolve() == work), key=len, reverse=True)


def scrubber(runs):
    identities = {getpass.getuser(), socket.gethostname(), socket.gethostname().split(".")[0],
                  os.environ.get("USER"), os.environ.get("LOGNAME"), os.environ.get("HOSTNAME")}
    identities.discard(None)
    names = [re.escape(name) for name in sorted(filter(None, identities), key=len, reverse=True)]
    identity = re.compile(r"(?<![\w-])(?:" + "|".join(names) + r")(?![\w-])", re.I)

    def scrub(text):
        for run in runs:
            text = text.replace(run, "<run>")
        text = text.replace(str(Path.home()), "<home>").replace("$HOME", "<home>")
        text = PRIVATE_PATH.sub("<private>", text)
        text = identity.sub("<identity>", text)
        text = TOKEN.sub("<credential>", text)
        text = CREDENTIAL.sub(r"\1<credential>", text)
        require(not any(pattern.search(text) for pattern in (PRIVATE_PATH, TOKEN, RESIDUAL, CREDENTIAL, UNTERMINATED_CREDENTIAL)),
                "Residual private path or credential requires manual review")
        return text

    return scrub


def observable(value, scrub):
    if isinstance(value, list):
        return [observable(item, scrub) for item in value
                if not (isinstance(item, dict) and item.get("type") in HIDDEN)]
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            key = scrub(key)
            require(key not in result, "Scrubbing changed two fields to the same name")
            sensitive = re.fullmatch(CREDENTIAL_KEY, key, re.I)
            result[key] = "<credential>" if sensitive else observable(item, scrub)
        return result
    return scrub(value) if isinstance(value, str) else value


def transcript(work, session, scrub):
    require(isinstance(session, str) and re.fullmatch(r"[\w-]+", session, re.ASCII), "Missing or invalid session ID")
    projects = work / "claude-home" / "projects"
    require(projects.resolve() == projects, "Linked session directory")
    matches = [project / f"{session}.jsonl" for project in projects.iterdir()
               if not project.is_symlink() and project.is_dir() and (project / f"{session}.jsonl").exists()]
    require(len(matches) == 1, "Expected exactly one matching session file")
    turns = []
    with regular(work, matches[0]).open(encoding="utf-8") as stream:
        for line in stream:
            event = json.loads(line)
            if "sessionId" in event:
                require(event["sessionId"] == session, "Mismatched session ID")
            if event.get("type") in ("assistant", "user"):
                require(event.get("sessionId") == session, "Unattributed session turn")
                message = event["message"]
                require(message["role"] == event["type"] and isinstance(message["content"], (str, list)),
                        "Malformed session turn")
                content = observable(message["content"], scrub)
                if content:
                    turns.append(dict(role=message["role"], content=content))
    require({turn["role"] for turn in turns} == {"assistant", "user"}, "Missing conversation turns")
    return turns


def usage(value):
    if value is None:
        return "Unreported"
    require(type(value) in (float, int) and math.isfinite(value) and value >= 0, "Invalid usage number")
    return str(value)


def export(named, out):
    # Check files under the resolved run so links inside it still fail closed; scrub every name for it.
    work = named.resolve()
    manifest = json.loads(regular(work, work / "manifest.json").read_text())
    suite, cases = manifest["suite"], manifest["cases"]
    require(SLUG.fullmatch(suite) and isinstance(cases, list) and cases and all(SLUG.fullmatch(c) for c in cases)
            and len(set(cases)) == len(cases), "Invalid suite or case IDs")
    trees = manifest["skillTrees"]
    require(suite in trees and all(SLUG.fullmatch(k) and re.fullmatch(r"[0-9a-f]{40}", v) for k, v in trees.items())
            and re.fullmatch(r"[0-9a-f]{40}", manifest["revision"])
            and re.fullmatch(r"[0-9a-f]{64}", manifest["caseSetSha256"]), "Invalid manifest digests")
    require(case_hash(work) == manifest["caseSetSha256"],
            "Staged inputs differ from the prepared case-set digest. Prepare a new run.")
    repo = Path(__file__).resolve().parents[2]
    require(not out.is_relative_to(repo) and not out.is_relative_to(work), "Choose a private destination outside the repository and run")
    scrub = scrubber(run_spellings(named, work))
    documents = {}
    sessions = set()
    rows = []
    expected = {f"results-{case}-{arm}.json": (case, arm) for case in cases for arm in ARMS}
    for file in sorted(work.glob("results-*.json")):
        require(file.name in expected, "Unexpected case or arm in result filename")
        case, arm = expected.pop(file.name)
        result, = json.loads(regular(work, file).read_text())["results"]["results"]
        require(result["testCase"]["description"] == case and result["provider"]["label"] == ARMS[arm],
                "Result does not match its case and arm")
        response = result.get("response")
        if response is None:
            response = {}
        require(isinstance(response, dict), "Invalid provider response")
        # Promptfoo's ResultFailureReason.ERROR is 2; assertion failures are 1.
        failed = bool(response.get("error")) or result.get("failureReason") == 2
        session = response.get("sessionId")
        label = case
        if session is None:
            require(failed, "Missing session ID on completed invocation")
        else:
            require(session not in sessions, "Same session used for multiple results")
            sessions.add(session)
            name = f"{case}-{arm}.json"
            documents[name] = json.dumps(dict(case=case, arm=arm, turns=transcript(work, session, scrub)),
                                         indent=2, ensure_ascii=False) + "\n"
            label = f"[{case}]({name})"
        tokens = response.get("tokenUsage")
        if tokens is None:
            tokens = {}
        require(isinstance(tokens, dict), "Invalid token usage")
        status = "Unmeasured (harness error)" if failed else "Completed"
        rows.append(f"| {label} | {arm} | {status} | {usage(tokens.get('prompt'))} | "
                    f"{usage(tokens.get('completion'))} | {usage(response.get('cost'))} | Pending |")
    require(rows, "No Promptfoo results")
    documents["README.md"] = "\n".join([
        f"# {suite} Eval Record (draft)", "", f"Skill revision `{manifest['revision']}`.",
        f"Case-set SHA-256 `{manifest['caseSetSha256']}`.", "Skill trees:", "",
        *(f"- {name} `{tree}`" for name, tree in sorted(trees.items())), "",
        "Baseline: no skills. One row per captured invocation.", "",
        "| Case and transcript | Arm | Completion | Input tokens | Output tokens | List-price USD | Owner label |",
        "| --- | --- | --- | ---: | ---: | ---: | --- |", *rows, "",
        *(["No result file for these case and arm pairs:", "",
           *(f"- {case} / {arm}" for case, arm in expected.values()), ""] if expected else []),
        "Read each transcript, check privacy, and record per-check owner labels, reasons and supporting turns.", ""])
    for name, body in documents.items():
        require(scrub(name) == name and scrub(body) == body, "Residual identifier in exported record")
    # Create exclusively after all inputs pass. Roll back only a directory we created.
    out.mkdir(mode=0o700)
    try:
        for name, body in documents.items():
            (out / name).write_text(body, encoding="utf-8")
    except BaseException:
        shutil.rmtree(out)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("hash").add_argument("suite_dir", type=Path)
    exporter = commands.add_parser("export")
    exporter.add_argument("work_dir", type=Path)
    exporter.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    if args.command == "hash":
        print(case_hash(args.suite_dir.resolve()))
    else:
        export(args.work_dir, args.out.parent.resolve() / args.out.name)


if __name__ == "__main__":
    try:
        main()
    except RecordError as exc:
        sys.exit(str(exc))
    except (AttributeError, KeyError, TypeError, ValueError, OSError) as exc:
        sys.exit(f"Record operation failed ({type(exc).__name__})")
