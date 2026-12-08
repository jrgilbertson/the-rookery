#!/usr/bin/env python3
"""Check the reviewing-prs round scripts: collection, assembly, the round schema and the build's audit state.

A round's data is written by one script, assemble-round.py, from the facts in
collected.json and one reader block per pull request, and build-review-page.py
refuses any round that the shared schema refuses. These checks run both shipped
scripts as subprocesses against the fixtures beside this file: collected.json,
the blocks/ directory, and sample-round.json, which must be exactly what
assembling those two produces.

Each refusal is checked for a non-zero exit, no output file, and a message that
names the pull request and the field. Every build runs with XDG_STATE_HOME set
to a temporary directory, so the audit state these checks read and write never
touches the real one. Nothing here reaches the network or a model.

collect-round.py fetches from GitHub for itself, so its checks put the `gh`
stand-in in gh-stub/ first on PATH and point it at a copy of gh-stub/world.json,
a small model of GitHub that each check changes before collecting. The stand-in
denies every write and logs every call. A `sleep` stand-in beside it records a
retry's wait instead of waiting. receipts.py, the one parser of the review
contract's verdict, receipt and ownership formats, is checked through those
rounds and directly.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import resource
import signal
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from post_checks import check_post, check_post_after_hold, check_post_standing
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCRIPTS = ROOT / "skills/reviewing-prs/scripts"
ASSEMBLE = SCRIPTS / "assemble-round.py"
BUILD = SCRIPTS / "build-review-page.py"
COLLECT = SCRIPTS / "collect-round.py"
RECEIPTS = SCRIPTS / "receipts.py"
GH_STUB = HERE / "gh-stub"
WORLD = GH_STUB / "world.json"
OPERATOR = "octo-operator"
COLLECTED = HERE / "collected.json"
BLOCKS = HERE / "blocks"
SAMPLE = HERE / "sample-round.json"
READER_FAILED_REASON = "No reader finished this pull request"

failures: list[str] = []


def check(condition: bool, message: str) -> None:
    if not condition:
        failures.append(message)


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, value) -> Path:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def run(script: Path, *args, state_home: Path) -> subprocess.CompletedProcess:
    env = {**os.environ, "XDG_STATE_HOME": str(state_home), "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run([sys.executable, str(script), *map(str, args)],
                          capture_output=True, text=True, check=False, env=env)


def fixture_blocks() -> dict[str, dict]:
    return {path.name: load(path) for path in sorted(BLOCKS.glob("*.json"))}


def block_file(ref: str) -> str:
    return ref.replace("/", "-").replace("#", "-") + ".json"


class Round:
    """One disposable round directory holding a copy of the fixtures to change."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.state_home = root / "state"
        self.collected = load(COLLECTED)
        self.blocks = fixture_blocks()
        self.out = root / "round.json"

    def pr(self, ref: str) -> dict:
        return next(pr for pr in self.collected["prs"] if f"{pr['repo']}#{pr['number']}" == ref)

    def block(self, ref: str) -> dict:
        return self.blocks[block_file(ref)]

    def assemble(self, results: dict | None = None) -> subprocess.CompletedProcess:
        blocks_dir = self.root / "blocks"
        if blocks_dir.exists():
            for old in blocks_dir.iterdir():
                old.unlink()
        blocks_dir.mkdir(exist_ok=True)
        for name, block in self.blocks.items():
            write(blocks_dir / name, block)
        args = [write(self.root / "collected.json", self.collected), blocks_dir, self.out]
        if results is not None:
            args += ["--results", write(self.root / "results.json", results)]
        return run(ASSEMBLE, *args, state_home=self.state_home)

    def refused(self, label: str, *tokens: str) -> str:
        """Assemble, and require a refusal that names every token and writes nothing."""
        result = self.assemble()
        check(result.returncode == 1 and not self.out.exists(),
              f"{label}: must exit 1 and write no round.json: rc={result.returncode}, "
              f"written={self.out.exists()}, stderr={result.stderr.strip()!r}")
        for token in tokens:
            check(token in result.stderr, f"{label}: the refusal must name {token!r}: {result.stderr.strip()!r}")
        return result.stderr


def scratch_round(body) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        body(Round(Path(tmp)))


def build(round_path: Path, state_home: Path, heads: Path | None = None) -> tuple[subprocess.CompletedProcess, Path]:
    page = round_path.parent / "review.html"
    args = [round_path, page] + (["--heads", heads] if heads else [])
    return run(BUILD, *args, state_home=state_home), page


def state_file(state_home: Path) -> Path:
    return state_home / "reviewing-prs" / "audit-state.json"


def check_valid_round(scratch: Round) -> None:
    result = scratch.assemble()
    check(result.returncode == 0, f"assembling the fixtures must succeed: {result.stderr.strip()!r}")
    if result.returncode != 0:
        return
    check(scratch.out.read_bytes() == SAMPLE.read_bytes(),
          "sample-round.json must be byte for byte what assembling collected.json and blocks/ produces")
    # Exercise a real short write after the existing artifact has been opened.
    previous = b"previous complete round"
    scratch.out.write_bytes(previous)
    scratch.out.chmod(0o644)

    def limit_output_size():
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
        resource.setrlimit(resource.RLIMIT_FSIZE, (1024, 1024))

    interrupted = subprocess.run(
        [sys.executable, str(ASSEMBLE), str(COLLECTED), str(BLOCKS), str(scratch.out)],
        capture_output=True, text=True, preexec_fn=limit_output_size,
    )
    check(interrupted.returncode == 1 and scratch.out.read_bytes() == previous,
          "a failed write must preserve the previous round.json byte for byte")
    check(scratch.assemble().returncode == 0 and scratch.out.stat().st_mode & 0o777 == 0o600,
          "a successful retry must replace an existing round.json with a private file")
    data = load(scratch.out)
    cards = {f"{pr['repo']}#{pr['number']}": pr for pr in data["prs"]}
    rows = {f"{pr['repo']}#{pr['number']}": pr for pr in data["inFlight"]}
    check({card["call"] for card in cards.values()} == {"Ready to merge", "Not ready", "Your call"},
          "the three exact calls must each pass and appear in the assembled round")
    check(len({pr["repo"] for pr in data["prs"]}) >= 3, "the sample must span several repositories")
    check(any("</script>" in pr["title"] for pr in data["prs"]), "the sample lost its hostile title")
    check(any("</script>" in pr.get("suggestedNote", "") for pr in data["prs"]), "the sample lost its hostile suggested note")

    failed = cards["acme/docs-site#58"]
    check(failed["call"] == "Your call" and failed["reason"] == READER_FAILED_REASON
          and failed["does"] == "" and failed["readerFailed"] is True,
          f"a reader failure marker must become Your call with the stated reason and an empty description: {failed}")

    check(rows["acme/cli-kit#137"]["scores"] == {"verify": 1, "undo": 1}
          and rows["acme/cli-kit#137"]["readerFailed"] is False,
          "a reduced in-flight block with only the two scores must be accepted onto its row")
    check(rows["acme/docs-site#61"]["sensitiveKind"] == ["CI workflow"],
          "an in-flight row must carry the sensitive kind its reduced block names")
    check(rows["acme/ledger-app#440"]["readerFailed"] is True and rows["acme/ledger-app#440"]["scores"] is None,
          "an in-flight pull request whose reduced reader failed must be marked as not checked on its row")
    check(all("call" not in row and "does" not in row for row in rows.values()),
          "an in-flight row must carry no call and no description")

    heads = write(scratch.root / "heads.json",
                  {f"{pr['repo']}#{pr['number']}": pr["head"] for pr in scratch.collected["prs"]})
    built, page = build(scratch.out, scratch.state_home, heads)
    check(built.returncode == 0 and page.is_file(),
          f"the build script must accept the assembled round: {built.stderr.strip()!r}")


def check_block_refusals() -> None:
    def numeric_failure_marker(scratch: Round) -> None:
        scratch.block("acme/docs-site#58")["failed"] = 1
        scratch.refused("a numeric failure marker", "acme/docs-site#58", "failed")

    def newline_on_literal(scratch: Round) -> None:
        scratch.pr("acme/ledger-app#409")["head"] += "\n"
        scratch.block("acme/ledger-app#409")["head"] += "\n"
        scratch.collected["merged"][0]["repo"] += "\n"
        scratch.collected["merged"][0]["windowEnd"] += "\n"
        scratch.refused("trailing newlines on literal fields", "head", "repo", "windowEnd")

    scratch_round(numeric_failure_marker)
    scratch_round(newline_on_literal)

    def stale_head(scratch: Round) -> None:
        scratch.block("acme/ledger-app#421")["head"] = "f" * 40
        scratch.refused("a block read at another head", "acme/ledger-app#421", "head")

    def unknown_key(scratch: Round) -> None:
        scratch.block("acme/ledger-app#421")["driver"] = "Changes rounding."
        scratch.refused("a block with an unknown key", "acme/ledger-app#421", "driver")

    def loose_call(scratch: Round) -> None:
        scratch.block("acme/ledger-app#409")["call"] = "ready"
        scratch.refused('call: "ready"', "acme/ledger-app#409", "call")

    def ready_on_failing_checks(scratch: Round) -> None:
        scratch.pr("acme/ledger-app#409")["checks"] = "fail"
        scratch.refused("Ready to merge on failing checks", "acme/ledger-app#409", "call")

    def ready_on_pending_checks(scratch: Round) -> None:
        scratch.pr("acme/ledger-app#409")["checks"] = "pending"
        scratch.refused("Ready to merge on unfinished checks", "acme/ledger-app#409", "call")

    def ready_on_conflict(scratch: Round) -> None:
        scratch.pr("acme/ledger-app#409")["conflict"] = True
        scratch.refused("Ready to merge on a conflict", "acme/ledger-app#409", "call")

    def note_on_ready(scratch: Round) -> None:
        scratch.block("acme/ledger-app#409")["suggestedNote"] = "Merge it."
        scratch.refused("a suggested note on Ready to merge", "acme/ledger-app#409", "suggestedNote")

    def no_note_on_not_ready(scratch: Round) -> None:
        del scratch.block("acme/ledger-app#421")["suggestedNote"]
        scratch.refused("Not ready with no suggested note", "acme/ledger-app#421", "suggestedNote")

    def call_on_in_flight(scratch: Round) -> None:
        scratch.block("acme/cli-kit#137")["call"] = "Ready to merge"
        scratch.refused("an in-flight block that adds a call", "acme/cli-kit#137", "call")

    def collected_fields(scratch: Round) -> None:
        scratch.block("acme/ledger-app#421")["repo"] = "acme/ledger-app"
        scratch.block("acme/ledger-app#418")["number"] = 418
        scratch.block("acme/ledger-app#409")["priorVerdict"] = {"verdict": "merge"}
        stderr = scratch.refused("blocks that set collected fields", "acme/ledger-app#421", "repo",
                                 "acme/ledger-app#418", "number", "acme/ledger-app#409", "priorVerdict")
        check(len(stderr.strip().splitlines()) == 3, f"each refused block gets one line: {stderr.strip()!r}")

    def two_bad_blocks(scratch: Round) -> None:
        scratch.block("acme/ledger-app#421")["call"] = "ready"
        scratch.block("acme/cli-kit#131")["scores"]["undo"] = 4
        scratch.refused("two bad blocks in one run", "acme/ledger-app#421", "call", "acme/cli-kit#131", "scores.undo")

    def missing_block(scratch: Round) -> None:
        del scratch.blocks[block_file("acme/ledger-app#409")]
        scratch.refused("a pull request with no block", "acme/ledger-app#409")

    def second_block(scratch: Round) -> None:
        scratch.blocks["again.json"] = copy.deepcopy(scratch.block("acme/ledger-app#409"))
        scratch.refused("two blocks for one pull request", "acme/ledger-app#409")

    def stray_block(scratch: Round) -> None:
        scratch.blocks["stray.json"] = {**scratch.block("acme/ledger-app#409"), "ref": "acme/ledger-app#999"}
        scratch.refused("a block for a pull request that was not collected", "acme/ledger-app#999")

    for case in (stale_head, unknown_key, loose_call, ready_on_failing_checks, ready_on_pending_checks,
                 ready_on_conflict, note_on_ready, no_note_on_not_ready, call_on_in_flight, collected_fields,
                 two_bad_blocks, missing_block, second_block, stray_block):
        scratch_round(case)


def assembled_prior(scratch: Round, ref: str) -> dict | None:
    """Assemble the round and return the card's prior verdict, or None when assembly fails."""
    result = scratch.assemble()
    check(result.returncode == 0, f"assembling for {ref} must succeed: {result.stderr.strip()!r}")
    if result.returncode != 0:
        return None
    card = next(pr for pr in load(scratch.out)["prs"] if f"{pr['repo']}#{pr['number']}" == ref)
    check("priorFeedback" not in card, f"{ref}: the reader's priorFeedback must not reach the round")
    return card.get("priorVerdict")


def check_prior_verdicts() -> None:
    def unrelated_update(scratch: Round) -> None:
        prior = assembled_prior(scratch, "acme/ledger-app#432") or {}
        why = scratch.block("acme/ledger-app#432")["priorFeedback"]["why"]
        check(prior.get("stands") is True and prior.get("why") == why and prior.get("head") != scratch.pr("acme/ledger-app#432")["head"]
              and "notes" not in prior,
              f"a request for changes at an earlier head that the reader says still stands must stand, with the reader's reason: {prior}")

    def addressed(scratch: Round) -> None:
        prior = assembled_prior(scratch, "acme/ledger-app#409") or {}
        why = scratch.block("acme/ledger-app#409")["priorFeedback"]["why"]
        check(prior.get("stands") is False and prior.get("why") == why and bool(prior.get("notes")),
              f"a request for changes the reader says was acted on needs a fresh decision, with the reader's account: {prior}")

    def same_head(scratch: Round) -> None:
        prior = assembled_prior(scratch, "acme/ledger-app#436") or {}
        check(prior.get("stands") is True and prior.get("head") == scratch.pr("acme/ledger-app#436")["head"],
              f"a verdict at the card's head that the reader says stands must stand: {prior}")

    def merge_at_earlier_head(scratch: Round) -> None:
        scratch.block("acme/ledger-app#418")["priorFeedback"] = {"stands": True, "why": "Only a test helper was renamed."}
        prior = assembled_prior(scratch, "acme/ledger-app#418") or {}
        check(prior.get("stands") is False and "merge verdict covers only the commit it names" in prior.get("why", ""),
              f"a merge verdict at an earlier head needs a fresh decision whatever the reader says: {prior}")

    def author_dispute(scratch: Round) -> None:
        why = "The author replied after the verdict that the helper rounds differently, and asked you to look again."
        scratch.block("acme/ledger-app#436")["priorFeedback"] = {"stands": False, "why": why}
        prior = assembled_prior(scratch, "acme/ledger-app#436") or {}
        check(prior.get("stands") is False and prior.get("why") == why,
              f"a verdict at the card's head that the author disputes needs a fresh decision: {prior}")

    def hold_after_verdict(scratch: Round) -> None:
        scratch.pr("acme/ledger-app#436")["priorVerdict"]["superseded"] = True
        prior = assembled_prior(scratch, "acme/ledger-app#436") or {}
        check(prior.get("stands") is False and "hold receipt" in prior.get("why", ""),
              f"a verdict a later hold receipt superseded needs a fresh decision whatever the reader says: {prior}")

    def failed_read(scratch: Round) -> None:
        scratch.pr("acme/docs-site#58")["priorVerdict"] = {
            "verdict": "request changes", "head": "1" * 40, "postedAt": "2026-12-01T00:00:00Z", "superseded": False}
        prior = assembled_prior(scratch, "acme/docs-site#58") or {}
        check(prior.get("stands") is False and "No reader finished" in prior.get("why", ""),
              f"a prior verdict on a card whose reader failed needs a fresh decision: {prior}")

    def feedback_missing(scratch: Round) -> None:
        del scratch.block("acme/ledger-app#432")["priorFeedback"]
        scratch.refused("a block with no priorFeedback on a card with a prior verdict", "acme/ledger-app#432", "priorFeedback")

    def feedback_unwanted(scratch: Round) -> None:
        scratch.block("acme/ledger-app#421")["priorFeedback"] = {"stands": True, "why": "Nothing changed."}
        scratch.refused("a block with priorFeedback on a card with no prior verdict", "acme/ledger-app#421", "priorFeedback")

    def feedback_on_row(scratch: Round) -> None:
        scratch.block("acme/cli-kit#137")["priorFeedback"] = {"stands": True, "why": "Nothing changed."}
        scratch.refused("an in-flight block with priorFeedback", "acme/cli-kit#137", "priorFeedback")

    for case in (unrelated_update, addressed, same_head, merge_at_earlier_head, author_dispute, hold_after_verdict,
                 failed_read, feedback_missing, feedback_unwanted, feedback_on_row):
        scratch_round(case)


def check_results(scratch: Round) -> None:
    scratch.pr("acme/ledger-app#436")["priorVerdict"]["superseded"] = True
    first = scratch.assemble()
    check(first.returncode == 0, f"assembling before posting must succeed: {first.stderr.strip()!r}")
    if first.returncode != 0:
        return
    before = load(scratch.out)
    collected_bytes = (scratch.root / "collected.json").read_bytes()
    results = {"results": [
        {"ref": "acme/ledger-app#409", "head": scratch.pr("acme/ledger-app#409")["head"],
         "verdict": "merge", "notes": "", "posted": True, "comment": "posted"},
        {"ref": "acme/ledger-app#421", "head": scratch.pr("acme/ledger-app#421")["head"],
         "verdict": "request changes", "notes": "Keep the old rounding.", "posted": True, "comment": "posted"},
        # Identical to the verdict already on GitHub, so nothing was posted and the later hold still supersedes it.
        {"ref": "acme/ledger-app#436", "head": scratch.pr("acme/ledger-app#436")["head"],
         "verdict": "request changes", "notes": "Take the amount from the billing helper.", "posted": True,
         "comment": "already posted"},
        # Posted at a head the pull request has since left: not this round's card.
        {"ref": "acme/ledger-app#418", "head": "e" * 40, "verdict": "merge", "notes": "", "posted": True},
        # Prepared but never confirmed on GitHub.
        {"ref": "acme/cli-kit#134", "head": scratch.pr("acme/cli-kit#134")["head"],
         "verdict": "merge", "notes": "", "posted": False},
    ]}
    second = scratch.assemble(results)
    check(second.returncode == 0, f"assembling again with a results file must succeed: {second.stderr.strip()!r}")
    if second.returncode != 0:
        return
    check((scratch.root / "collected.json").read_bytes() == collected_bytes,
          "assembling with a results file must read the same collected.json, with no new collection")
    after = load(scratch.out)
    prior = {f"{pr['repo']}#{pr['number']}": pr.get("priorVerdict") for pr in after["prs"]}
    earlier = {f"{pr['repo']}#{pr['number']}": pr.get("priorVerdict") for pr in before["prs"]}
    posted = "You posted this verdict from this round."
    check(prior["acme/ledger-app#409"] == {"verdict": "merge", "head": scratch.pr("acme/ledger-app#409")["head"],
                                           "superseded": False, "stands": True, "why": posted},
          f"a posted merge with empty notes must replace the earlier prior verdict and stand, without notes: "
          f"{prior['acme/ledger-app#409']}")
    check(prior["acme/ledger-app#421"] == {"verdict": "request changes", "head": scratch.pr("acme/ledger-app#421")["head"],
                                           "notes": "Keep the old rounding.", "superseded": False, "stands": True, "why": posted},
          f"a posted request for changes must stand with its notes: {prior['acme/ledger-app#421']}")
    check(prior["acme/ledger-app#418"] == earlier["acme/ledger-app#418"] and prior["acme/ledger-app#418"]["stands"] is False,
          "a verdict posted at another head must not be marked")
    check(prior["acme/cli-kit#134"] is None, "a verdict that was not posted must not be marked")
    check(prior["acme/ledger-app#436"] == earlier["acme/ledger-app#436"] and prior["acme/ledger-app#436"]["stands"] is False,
          f"a verdict skipped as already posted must keep its collected state, so a later hold still supersedes it: "
          f"{prior['acme/ledger-app#436']}")
    for round_data in (before, after):
        for pr in round_data["prs"]:
            if f"{pr['repo']}#{pr['number']}" in ("acme/ledger-app#409", "acme/ledger-app#421"):
                pr.pop("priorVerdict", None)
    check(after == before, "assembling with a results file must leave every other entry unchanged")


def old_shape_round() -> dict:
    return {
        "scope": "1 open pull request across acme",
        "generated": "Built 2026-11-24 22:40 PST",
        "notices": [],
        "across": [],
        "prs": [{
            "repo": "acme/ledger-app", "number": 421, "url": "https://github.com/acme/ledger-app/pull/421",
            "title": "Fix proration on mid-cycle plan changes", "head": "4f1c2a9e8b7d6c5f4e3a2b1c0d9e8f7a6b5c4d3e",
            "owner": "owned by repo-captain", "status": "checks pass · no conflict",
            "size": {"additions": 19, "deletions": 4, "files": 3},
            "scores": {"impact": 2, "confidence": 2, "verify": 2, "undo": 3},
            "summary": "A downgrade in the middle of a billing month made the invoice step fail.",
            "driver": "Changes rounding in billing without saying so.",
            "read": {"judgment": "Looks unintended.", "check": "", "notExamined": ""},
        }],
        "inProgress": [],
        "merged": {"window": "The last 7 days.", "without": [], "autoMerged": [], "changedAfter": []},
    }


def check_overlapping_builds(root: Path, sample: dict) -> None:
    # Finish a second real build while the first is rendering its page.
    spec = importlib.util.spec_from_file_location("review_page_builder", BUILD)
    assert spec is not None and spec.loader is not None, f"cannot load page builder at {BUILD}"
    builder = importlib.util.module_from_spec(spec)
    state_home = root / "shared-state"
    with mock.patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
        spec.loader.exec_module(builder)
    later = copy.deepcopy(sample)
    later["merged"][0]["windowEnd"] = "2026-12-06T00:00:00Z"
    later["merged"][2]["complete"] = True
    later_path = write(root / "later.json", later)
    render = builder.render_page

    def render_during_other_build(*args):
        other = run(BUILD, later_path, root / "later.html", state_home=state_home)
        check(other.returncode == 0, f"overlapping build failed: {other.stderr}")
        return render(*args)

    with mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(state_home)}), \
            mock.patch.object(builder, "render_page", side_effect=render_during_other_build):
        builder.build_and_verify(write(root / "first.json", sample), root / "first.html")
    expected = {entry["repo"]: entry["windowEnd"] for entry in later["merged"]}
    check(load(state_file(state_home))["auditedThrough"] == expected,
          "overlapping builds must preserve other repositories and their latest audit times")


def check_build_and_state() -> None:
    sample = load(SAMPLE) if SAMPLE.is_file() else None
    check(sample is not None, f"missing sample round: {SAMPLE}")
    if sample is None:
        return
    seeded = {"auditedThrough": {"acme/other": "2026-12-01T00:00:00Z", "acme/cli-kit": "2026-12-06T00:00:00Z",
                                 "acme/docs-site": "2026-12-02T18:00:00Z"}}

    def refused_build(label: str, round_data: dict, *tokens: str) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state_home = root / "state"
            state_file(state_home).parent.mkdir(parents=True)
            write(state_file(state_home), seeded)
            state_before = state_file(state_home).read_bytes()
            result, page = build(write(root / "round.json", round_data), state_home)
            check(result.returncode == 1 and not page.exists(),
                  f"{label}: the build must exit 1 and write no page: rc={result.returncode}, "
                  f"written={page.exists()}, stderr={result.stderr.strip()!r}")
            for token in tokens:
                check(token in result.stderr, f"{label}: the refusal must name {token!r}: {result.stderr.strip()!r}")
            check(state_file(state_home).read_bytes() == state_before,
                  f"{label}: a build that fails must leave the audit state file unchanged")

    refused_build("round data in the old shape", old_shape_round(),
                  "acme/ledger-app#421", "missing", "does", "eli5", "call", "reason", "inFlight")

    hand_call = copy.deepcopy(sample)
    hand_call["prs"][0]["call"] = "ready"
    first = f"{hand_call['prs'][0]['repo']}#{hand_call['prs'][0]['number']}"
    refused_build("hand-written round data with a loose call", hand_call, first, "call")

    hand_ready = copy.deepcopy(sample)
    conflicting = next(pr for pr in hand_ready["prs"] if pr["conflict"])
    conflicting["call"] = "Ready to merge"
    conflicting.pop("suggestedNote", None)
    refused_build("hand-written Ready to merge on a conflict", hand_ready,
                  f"{conflicting['repo']}#{conflicting['number']}", "call")

    hand_row = copy.deepcopy(sample)
    hand_row["inFlight"][0]["call"] = "Ready to merge"
    row = f"{hand_row['inFlight'][0]['repo']}#{hand_row['inFlight'][0]['number']}"
    refused_build("a hand-written in-flight row with a call", hand_row, row, "call")

    # A round assembled before prior verdicts carried the old field; it is refused, not converted.
    old_posted = copy.deepcopy(sample)
    old_posted["prs"][0]["postedVerdict"] = {"verdict": "merge"}
    first = f"{old_posted['prs'][0]['repo']}#{old_posted['prs'][0]['number']}"
    refused_build("an older round with postedVerdict", old_posted, first, "postedVerdict")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        state_home = root / "state"
        check_overlapping_builds(root, sample)
        round_path = write(root / "round.json", sample)
        result, page = build(round_path, state_home)
        check(result.returncode == 0 and page.is_file(), f"the sample round must build: {result.stderr.strip()!r}")
        if result.returncode == 0:
            check(load(state_file(state_home)) == {"auditedThrough": {
                "acme/cli-kit": "2026-12-05T06:40:00Z", "acme/ledger-app": "2026-12-05T06:40:00Z"}},
                f"a first build must record the end of each fully read repository's window and no other: "
                f"{state_file(state_home).read_text()}")

        write(state_file(state_home), seeded)
        operator_named = copy.deepcopy(sample)
        operator_named["merged"][0]["windowSource"] = "operator"
        result, page = build(write(round_path, operator_named), state_home)
        check(result.returncode == 0, f"a round with an operator-named window must build: {result.stderr.strip()!r}")
        check(load(state_file(state_home)) == seeded,
              "an operator-named window, a repository not read in full, and a window that ends before the "
              f"recorded time must each leave that repository's time alone: {state_file(state_home).read_text()}")

        result, page = build(write(round_path, sample), state_home)
        expected = copy.deepcopy(seeded)
        expected["auditedThrough"]["acme/ledger-app"] = "2026-12-05T06:40:00Z"
        check(result.returncode == 0 and load(state_file(state_home)) == expected,
              f"a build must advance a fully read repository and keep every other entry: "
              f"{state_file(state_home).read_text()}")


class Collection:
    """One disposable collection: a copy of the stub's world to change, an output directory and a state home."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.stub = root / "stub"
        self.stub.mkdir()
        self.out = root / "round"
        self.state_home = root / "state"
        self.world = load(WORLD)

    def seed_state(self, times: dict[str, str]) -> None:
        state_file(self.state_home).parent.mkdir(parents=True, exist_ok=True)
        write(state_file(self.state_home), {"auditedThrough": times})

    def collect(self, *args: str, out: Path | None = None, timeout: int | None = None) -> subprocess.CompletedProcess:
        write(self.stub / "world.json", self.world)
        env = {**os.environ, "XDG_STATE_HOME": str(self.state_home), "PYTHONDONTWRITEBYTECODE": "1",
               "GH_STUB_DIR": str(self.stub), "PATH": f"{GH_STUB}{os.pathsep}{os.environ.get('PATH', '')}"}
        return subprocess.run([sys.executable, str(COLLECT), str(out or self.out), *args],
                              capture_output=True, text=True, check=False, env=env, timeout=timeout)

    def calls(self) -> list[dict]:
        log = self.stub / "calls.jsonl"
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []

    def sleeps(self) -> list[str]:
        log = self.stub / "sleeps"
        return log.read_text(encoding="utf-8").split() if log.exists() else []

    def collected(self) -> dict:
        return load(self.out / "collected.json")

    def prs(self) -> dict[str, dict]:
        return {f"{pr['repo']}#{pr['number']}": pr for pr in self.collected()["prs"]}

    def merged(self) -> dict[str, dict]:
        return {audit["repo"]: audit for audit in self.collected()["merged"]}

    def index(self) -> dict:
        return load(self.out / "reader-inputs.json")

    def reader_input(self, ref: str) -> dict:
        return load(self.out / self.index()["prs"][ref]["input"])

    def assemble_and_build(self) -> tuple[subprocess.CompletedProcess, subprocess.CompletedProcess | None]:
        """Stand in for the readers with one valid block per pull request, then assemble and build."""
        blocks = self.out / "blocks"
        blocks.mkdir(exist_ok=True)
        for ref, pr in self.prs().items():
            block = {"ref": ref, "head": pr["head"], "scores": {"verify": 1, "undo": 1}}
            if pr["bucket"] != "in-flight":
                block.update(does="It changes one thing.", eli5="It fixes one toy.", call="Your call",
                             reason="A stand-in reader wrote this.", scopeNote="", notChecked="")
            if "priorVerdict" in pr:
                block["priorFeedback"] = {"stands": True, "why": "A stand-in reader judged it."}
            write(self.out / self.index()["prs"][ref]["block"], block)
        round_path = self.out / "round.json"
        assembled = run(ASSEMBLE, self.out / "collected.json", blocks, round_path, state_home=self.state_home)
        if assembled.returncode != 0:
            return assembled, None
        built, _page = build(round_path, self.state_home, self.out / "heads.json")
        return assembled, built


def check_reader_path_collisions(scratch: Collection) -> None:
    # All three mapped to a used name when '-' separated owner, repo, and number.
    repos = ["a-b/c", "a-b/c-2", "a/b-c"]
    base = scratch.world["repos"]["acme/cli-kit"]
    for repo in repos:
        pr = {"head": "a" * 40, "title": repo, "diff": repo, "author": OPERATOR}
        scratch.world["repos"][repo] = {**base, "prs": {"2": pr}}
    args = [item for repo in repos for item in ("--repo", repo)]
    try:
        result = scratch.collect(*args, timeout=15)
    except subprocess.TimeoutExpired:
        check(False, "collector hung on three pull requests whose flattened filenames collide")
        return
    check(result.returncode == 0, f"collector refused colliding paths: {result.stderr}")
    if result.returncode == 0:
        for repo in repos:
            ref = f"{repo}#2"
            entry = scratch.index()["prs"][ref]
            check(scratch.reader_input(ref)["ref"] == ref and (scratch.out / entry["diff"]).read_text() == repo,
                  f"the collected input and diff for {ref} must belong to that pull request")
        blocks = {entry["block"] for entry in scratch.index()["prs"].values()}
        check(len(blocks) == len(repos), "each reader needs its own block path")


def scratch_collection(body) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        body(Collection(Path(tmp).resolve()))


def utc(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def ago(**delta: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(**delta)).strftime("%Y-%m-%dT%H:%M:%SZ")


def check_collected_round(scratch: Collection) -> None:
    same_head = scratch.world["repos"]["acme/ledger-app"]["prs"]["436"]["comments"]
    # The identical verdict the hold at -5h superseded, before the operator's fresh confirmation at -4h.
    same_head.insert(0, {**same_head[1], "at": "@-7h"})
    same_head += [{"by": "other", "body": "update"} for _ in range(101)]
    last_audit = ago(days=2)
    scratch.seed_state({"acme/ledger-app": last_audit, "acme/docs-site": "2026-11-20T00:00:00Z",
                        "acme/elsewhere": "2026-11-01T00:00:00Z"})
    state_before = state_file(scratch.state_home).read_bytes()
    result = scratch.collect()
    check(result.returncode == 0, f"a stubbed round must collect: rc={result.returncode}, {result.stderr.strip()!r}")
    if result.returncode != 0:
        return
    collected, prs, index = scratch.collected(), scratch.prs(), scratch.index()

    expected = {
        "acme/ledger-app#421": ("held", "owned by repo-captain"),
        "acme/ledger-app#436": ("held", "owned by repo-captain"),
        "acme/ledger-app#418": ("unclassified", "No owner"),
        "acme/ledger-app#405": ("bot", "Dependabot"),
        "acme/ledger-app#440": ("in-flight", "owned by repo-captain"),
        "acme/ledger-app#442": ("in-flight", "owned by repo-captain"),
        "acme/cli-kit#131": ("unclassified", "External contributor"),
        "acme/cli-kit#134": ("unclassified", "External fork"),
        "acme/cli-kit#137": ("in-flight", "owned by repo-captain"),
        "acme/cli-kit#138": ("unclassified", "Ambiguous owner"),
        "acme/vendor-lib#7": ("unclassified", "Review only"),
    }
    got = {ref: (pr["bucket"], pr["owner"]) for ref, pr in prs.items()}
    check(got == expected, f"a stubbed round must give each open pull request its bucket and ownership: {got}")
    world_heads = {f"{repo}#{number}": pr["head"] for repo, spec in scratch.world["repos"].items()
                   for number, pr in spec.get("prs", {}).items()}
    heads = load(scratch.out / "heads.json")
    check(heads == {ref: world_heads[ref] for ref in expected},
          f"heads.json must hold exactly the reviewed head of every collected pull request: {heads}")
    check(all(pr["head"] == heads.get(ref) for ref, pr in prs.items()),
          "collected.json and heads.json must agree on every head")
    if got != expected:
        return

    check((prs["acme/cli-kit#131"]["checks"], prs["acme/cli-kit#131"]["conflict"]) == ("fail", True)
          and prs["acme/cli-kit#131"]["status"] == "checks fail · conflicts with trunk",
          f"failing checks and a conflict must be collected and shown: {prs['acme/cli-kit#131']}")
    check(prs["acme/cli-kit#137"]["checks"] == "pending" and prs["acme/cli-kit#137"]["status"].startswith("checks running"),
          f"unfinished checks must be collected as pending: {prs['acme/cli-kit#137']}")
    check(prs["acme/cli-kit#138"]["checks"] == "pass" and prs["acme/cli-kit#138"]["status"].startswith("no checks"),
          f"a pull request with no checks must say so: {prs['acme/cli-kit#138']}")
    same_head = prs["acme/ledger-app#436"].get("priorVerdict") or {}
    check({key: value for key, value in same_head.items() if key != "postedAt"}
          == {"verdict": "request changes", "head": heads["acme/ledger-app#436"],
              "notes": "Take the amount from the billing helper.", "superseded": False}
          and utc(same_head.get("postedAt", "1970-01-01T00:00:00Z")) > utc(ago(hours=5))
          and "request changes already posted at this head" in prs["acme/ledger-app#436"]["status"],
          f"the operator's fresh confirmation at the reviewed head, after a hold superseded the identical verdict, must be "
          f"carried as the prior verdict in effect, with when it was posted: "
          f"{prs['acme/ledger-app#436']}")
    check(scratch.reader_input("acme/ledger-app#436").get("priorVerdict") == same_head,
          "a card's reader input must carry the same prior verdict, so its reader can judge it")
    earlier = prs["acme/ledger-app#418"].get("priorVerdict") or {}
    check(earlier.get("verdict") == "merge" and earlier.get("head") == "1" * 40 and "notes" not in earlier
          and earlier.get("superseded") is False
          and "merge verdict posted at another head" in prs["acme/ledger-app#418"]["status"],
          f"a verdict at an earlier head must be carried as the prior verdict with that head, and a blank note "
          f"carried as no notes: {prs['acme/ledger-app#418']}")
    check((prs["acme/ledger-app#421"].get("priorVerdict") or {}).get("superseded") is True,
          f"a verdict followed by an operator hold receipt must be marked superseded: {prs['acme/ledger-app#421']}")
    check("priorVerdict" not in prs["acme/ledger-app#440"]
          and "priorVerdict" not in scratch.reader_input("acme/ledger-app#440"),
          "an in-flight row never carries a prior verdict, even when the operator posted one")
    check(not any("postedVerdict" in pr for pr in prs.values()), "the old postedVerdict field must be gone")
    check(prs["acme/ledger-app#421"]["size"] == {"additions": 19, "deletions": 4, "files": 3},
          f"the size must come from GitHub: {prs['acme/ledger-app#421']['size']}")

    notices = "\n".join(collected["notices"])
    check("acme/ledger-app#433" in notices and "acme/ledger-app#433" not in index["prs"],
          f"a null pull request node must drop that pull request with a notice naming it: {collected['notices']}")
    check("acme/docs-site" in notices,
          f"one unreadable repository must become a notice naming it while the others collect: {collected['notices']}")
    check("draft" in notices.lower(), f"the drafts left out must be counted in a notice: {collected['notices']}")

    merged = scratch.merged()
    ledger, kit, docs = merged.get("acme/ledger-app"), merged.get("acme/cli-kit"), merged.get("acme/docs-site")
    check(set(merged) == {"acme/ledger-app", "acme/cli-kit", "acme/docs-site"},
          f"the audit must cover each repository the operator can merge in that had merges or a recorded time: {set(merged)}")
    if ledger and kit and docs:
        failing = {entry["number"]: entry["reason"] for entry in ledger["failing"]}
        check(ledger["checked"] == 9 and set(failing) == {412, 414, 416, 417, 419},
              f"the audit must test every merge in the window and list only the ones without authority: "
              f"checked={ledger['checked']}, failing={failing}")
        check(410 not in failing, "a merge under the operator's merge verdict at the reviewed head must pass with no receipt")
        check(411 not in failing and 413 not in failing and 415 not in failing,
              "a four-line receipt, a legacy single-line receipt and a routine verdict-delta receipt must each pass")
        check("not a receipt" in failing.get(414, ""), f"a prose receipt must fail with its reason: {failing.get(414)!r}")
        check("person" in failing.get(412, "") and "pat-person" in failing.get(412, "")
              and "review:human-merged" in failing.get(412, ""),
              f"a human merge with no verdict must say a person merged it, and name its review label: {failing.get(412)!r}")
        check("hold" in failing.get(416, "") and "request changes" in failing.get(417, "")
              and "7 characters" in failing.get(419, ""),
              f"a later hold, a request for changes and a too-short receipt head must each be named: {failing}")
        check((ledger["windowSource"], ledger["windowStart"], ledger["complete"]) == ("last audit", last_audit, True),
              f"a repository with a recorded time must start its window there: {ledger}")
        check(kit["windowSource"] == "7-day default"
              and utc(kit["windowEnd"]) - utc(kit["windowStart"]) == timedelta(days=7)
              and kit["checked"] == 1 and [entry["number"] for entry in kit["failing"]] == [129],
              f"a repository with no recorded time must get a 7-day window and say so: {kit}")
        check(bool(kit["failing"]) and "earlier head" in kit["failing"][0]["reason"],
              f"a merge verdict at an earlier head with no receipt must say so: {kit['failing']}")
        check(docs["complete"] is False and docs["checked"] == 0 and docs["windowStart"] == "2026-11-20T00:00:00Z",
              f"a repository that could not be read must be audited as incomplete from its recorded time: {docs}")
        check(len({audit["windowEnd"] for audit in merged.values()}) == 1 and ledger["windowEnd"] <= ago(),
              "every repository's window must end when this collection began")
    check(state_file(scratch.state_home).read_bytes() == state_before, "collecting must never change the audit state file")

    check(index["operator"] == OPERATOR and index["repos"].get("acme/cli-kit") == {
        "defaultBranch": "trunk", "policySha": "c2c2c2c2c2c2c2c2c2c2c2c2c2c2c2c2c2c2c2c2",
        "visibility": "PUBLIC", "canMerge": True},
        f"the reader inputs must pin each repository's default branch and policy commit: {index.get('repos')}")
    held, in_flight = scratch.reader_input("acme/ledger-app#421"), scratch.reader_input("acme/ledger-app#440")
    check(held.get("ownership") == {"kind": "trusted", "role": "repo-captain"}
          and held.get("isCrossRepository") is False
          and scratch.reader_input("acme/cli-kit#134").get("isCrossRepository") is True,
          "posting must be able to compare ownership and fork state to the reviewed facts")
    check(index["prs"]["acme/ledger-app#440"]["read"] == "hold-test"
          and (scratch.out / index["prs"]["acme/ledger-app#440"]["diff"]).read_text(encoding="utf-8")
          == scratch.world["repos"]["acme/ledger-app"]["prs"]["440"]["diff"]
          and "threads" not in in_flight and "failingChecks" not in in_flight,
          f"an unheld in-flight pull request must have its raw diff written for the reduced hold-test read: {in_flight}")
    check(index["prs"]["acme/ledger-app#421"]["read"] == "card" and held["read"] == "card"
          and (scratch.out / held["diff"]).read_text(encoding="utf-8")
          == scratch.world["repos"]["acme/ledger-app"]["prs"]["421"]["diff"],
          "a held pull request must get the full card read, not the hold-test read")
    check(set(index["prs"]) == set(expected) and all(
        os.stat(scratch.out / entry[key]).st_mode & 0o777 == 0o600
        for entry in index["prs"].values() for key in ("input", "diff")),
        "every collected pull request must have a private input file and a private diff file")
    check(os.stat(scratch.out).st_mode & 0o777 == 0o700 and all(
        os.stat(scratch.out / name).st_mode & 0o777 == 0o600
        for name in ("collected.json", "heads.json", "reader-inputs.json")),
        "the output directory must be mode 0700 and its files 0600")
    issues = {(issue["repo"], issue["number"]): issue for issue in held["issues"]}
    linked = issues.get(("acme/ledger-app", 77), {})
    check(linked.get("closing") is True and "Verification" in linked.get("body", "") and bool(linked.get("title"))
          and set(linked) <= {"repo", "number", "title", "author", "body", "labels", "state", "url", "closing"},
          f"a linked issue must be carried as its compact fields: {linked}")
    check(issues.get(("acme/cli-kit", 12), {}).get("author") == "casey-dev"
          and "missing" in issues.get(("acme/ledger-app", 78), {}),
          f"an issue the body references must be fetched, and one that cannot be read recorded as missing: {issues}")
    check(index["repos"]["acme/ledger-app"]["policySha"] == held["repo"]["policySha"] == "d1" * 20
          and held["head"] == heads["acme/ledger-app#421"] and held["changedPaths"] == [
              "billing/proration.py", "billing/test_proration.py", "docs/billing.md"],
          f"a reader input must carry the head, the changed paths and its repository's pin: {held}")
    check(len(held["threads"]) == 2 and held["threads"][0]["resolved"] is False
          and held["threads"][0]["comments"][0]["body"] == "This rounds half up now.",
          f"a reader input must carry the review threads with their resolved state: {held.get('threads')}")
    failing_checks = {entry["name"]: entry for entry in scratch.reader_input("acme/cli-kit#131")["failingChecks"]}
    check(set(failing_checks) == {"unit", "lint", "vendor-ci"}
          and "AssertionError: 3 != 4" in (failing_checks["unit"].get("log") or "")
          and "\x1b" not in (failing_checks["unit"].get("log") or ""),
          f"a failing check's log excerpt must be carried with its colour codes stripped: {failing_checks}")
    check(failing_checks.get("lint", {}).get("log") is None and bool(failing_checks.get("lint", {}).get("missing"))
          and bool(failing_checks.get("vendor-ci", {}).get("missing")),
          f"a failing-check log that cannot be fetched must be recorded as missing without failing the run: {failing_checks}")

    calls = scratch.calls()
    check(bool(calls) and not any(call["denied"] for call in calls), "collection must make no call the stand-in denies")
    allowed = {("api", "user"), ("api", "--paginate"), ("api", "graphql"), ("search", "prs"), ("pr", "diff"),
               ("issue", "view"), ("run", "view")}
    strays = [call["argv"] for call in calls if tuple(call["argv"][:2]) not in allowed]
    check(not strays, f"collection must use only its read commands: {strays[:3]}")
    check(not (scratch.root / "pwned").exists() and not (Path.cwd() / "pwned").exists(),
          "a title from GitHub must never run as shell code")

    assembled, built = scratch.assemble_and_build()
    check(assembled.returncode == 0 and built is not None and built.returncode == 0,
          f"assembly and the build must accept a collected round with matching blocks: "
          f"{assembled.stderr.strip()!r} {built.stderr.strip() if built else ''!r}")
    if assembled.returncode == 0:
        round_data = load(scratch.out / "round.json")
        check(len(round_data["prs"]) == 8 and len(round_data["inFlight"]) == 3,
              f"the assembled round must hold 8 cards and 3 in-flight rows: "
              f"{len(round_data['prs'])}, {len(round_data['inFlight'])}")

    # The build above advanced the state. Put it back: a second collection before a build audits the same window.
    state_file(scratch.state_home).write_bytes(state_before)
    scratch.out = scratch.root / "second-round"
    again = scratch.collect()
    check(again.returncode == 0, f"a second collection must succeed: {again.stderr.strip()!r}")
    if again.returncode == 0 and ledger and kit:
        second = scratch.merged()
        check((second["acme/ledger-app"]["windowStart"], second["acme/ledger-app"]["windowSource"])
              == (ledger["windowStart"], ledger["windowSource"])
              and second["acme/cli-kit"]["windowSource"] == "7-day default",
              "a second collection before a build must use the same window")
        check(state_file(scratch.state_home).read_bytes() == state_before,
              "a second collection must leave the audit state file unchanged")


def check_no_state_file(scratch: Collection) -> None:
    prs = scratch.world["repos"]["acme/cli-kit"]["prs"]
    for number in range(1, 101):
        prs[str(number)] = {"head": "a" * 40, "draft": True}
    result = scratch.collect("--repo", "acme/cli-kit")
    check(result.returncode == 0 and not (scratch.state_home / "reviewing-prs").exists(),
          f"collecting with no audit state file must not create one: rc={result.returncode}, {result.stderr.strip()!r}")

    check("acme/cli-kit#131" in scratch.prs(), "discovery must include a non-draft pull request after the first 100")


def check_limited_round(scratch: Collection) -> None:
    seeded = {"acme/ledger-app": "2026-12-01T00:00:00Z", "acme/docs-site": "2026-11-20T00:00:00Z",
              "acme/cli-kit": ago(days=4)}
    scratch.seed_state(seeded)
    scratch.world["repos"]["acme/cli-kit"]["filler"] = {"count": 120, "start": 2000, "mergedAt": "@-1d"}
    result = scratch.collect("--repo", "acme/cli-kit")
    check(result.returncode == 0, f"a round limited to one repository must collect: {result.stderr.strip()!r}")
    if result.returncode != 0:
        return
    merged = scratch.merged()
    check(set(merged) == {"acme/cli-kit"} and {pr["repo"] for pr in scratch.collected()["prs"]} == {"acme/cli-kit"},
          f"a limited round must collect and audit only the named repository: {set(merged)}")
    check(merged["acme/cli-kit"]["checked"] == 121 and merged["acme/cli-kit"]["complete"] is True
          and [entry["number"] for entry in merged["acme/cli-kit"]["failing"]] == [129],
          f"a merged list longer than one page must be read to the start of the window: {merged['acme/cli-kit']['checked']}")
    touched = [call["argv"] for call in scratch.calls()
               if any("ledger-app" in arg or "docs-site" in arg for arg in call["argv"])]
    check(not touched, f"a limited round must not read any other repository: {touched[:2]}")
    assembled, built = scratch.assemble_and_build()
    check(assembled.returncode == 0 and built is not None and built.returncode == 0,
          f"a limited round must assemble and build: {assembled.stderr.strip()!r}")
    if built is not None and built.returncode == 0:
        after = load(state_file(scratch.state_home))["auditedThrough"]
        check(after == {**seeded, "acme/cli-kit": merged["acme/cli-kit"]["windowEnd"]},
              f"a round limited to one repository must leave every other repository's time unchanged after the build: {after}")


def check_incomplete_audits(scratch: Collection) -> None:
    seeded = {"acme/ledger-app": ago(days=2), "acme/docs-site": "2026-11-20T00:00:00Z", "acme/cli-kit": ago(days=4)}
    scratch.seed_state(seeded)
    world = scratch.world
    world["repos"]["acme/ledger-app"]["prs"]["410"]["commentsTotal"] = 101
    world["repos"]["acme/ledger-app"]["prs"]["442"]["requested"] = [f"reader-{n}" for n in range(20)] + [OPERATOR]
    world["repos"]["acme/ledger-app"]["prs"]["421"]["labels"] = [f"label-{n}" for n in range(50)] + ["review:held"]
    world["nullNodes"].append("acme/ledger-app#411")
    world["repos"]["acme/ledger-app"]["prs"]["440"]["headAfterDiff"] = "f" * 40
    world["repos"]["acme/cli-kit"]["prs"]["134"]["threads"] = None
    world["repos"]["acme/cli-kit"]["runs"]["9001"] = "".join(
        f"unit\tRun tests\t2026-12-04T10:00:{line:02d}.0000000Z line {line}\n" for line in range(60))
    world["faults"] = [
        {"match": r"^issue view 77\b", "times": 1, "stderr": "HTTP 403: You have exceeded a secondary rate limit."},
        {"match": r"^pr diff 442\b", "times": 2, "stderr": "gh: Server Error (HTTP 502)"},
        {"match": r"^pr diff 436\b", "stderr": "gh: Server Error (HTTP 502)"},
    ]
    result = scratch.collect()
    check(result.returncode == 0, f"a round with unreadable parts must still collect: {result.stderr.strip()!r}")
    if result.returncode != 0:
        return
    collected, prs, merged = scratch.collected(), scratch.prs(), scratch.merged()
    notices = "\n".join(collected["notices"])
    check(merged["acme/ledger-app"]["complete"] is False and merged["acme/ledger-app"]["checked"] == 7
          and "acme/ledger-app#410" in notices
          and "acme/ledger-app#411" in notices,
          f"a merged pull request answered as a null node must be dropped with a notice and leave its audit incomplete: "
          f"{merged['acme/ledger-app']}")
    check("acme/ledger-app#440" in notices and "acme/ledger-app#440" not in prs
          and "acme/ledger-app#440" not in load(scratch.out / "heads.json"),
          f"a pull request whose head moved while its diff was read must be dropped with a notice: {collected['notices']}")
    check("acme/cli-kit#134" in notices and "acme/cli-kit#134" not in prs,
          f"a pull request whose review threads GitHub did not return must be dropped, never read as having none: "
          f"{collected['notices']}")
    check(sorted(scratch.sleeps()) == sorted(["60", "2", "8", "2", "8", "30"]),
          f"a secondary limit and a 5xx must each be retried with their waits, three times at most: {scratch.sleeps()}")
    check(prs["acme/ledger-app#442"]["bucket"] == "unclassified"
          and scratch.reader_input("acme/ledger-app#442").get("reviewRequested") is True,
          "a direct request for the operator to review must get a decision card, even with a trusted owner")
    check(prs["acme/ledger-app#421"]["bucket"] == "held", "a hold label past the first 50 must be respected")
    retried = scratch.index()["prs"].get("acme/ledger-app#442", {}).get("diff")
    check(bool(retried) and (scratch.out / retried).is_file(), "a read that succeeds on a retry must be collected as usual")
    stuck = scratch.reader_input("acme/ledger-app#436") if "acme/ledger-app#436" in prs else {}
    check(stuck.get("diff", "") is None and bool(stuck.get("notices"))
          and len([call for call in scratch.calls() if call["argv"][:3] == ["pr", "diff", "436"]]) == 4,
          f"a diff that still fails after three retries must be recorded as missing on that pull request: {stuck}")
    log = scratch.reader_input("acme/cli-kit#131")["failingChecks"][0].get("log") or ""
    check("line 59" in log and "line 10\n" in log and "line 9\n" not in log,
          "a failing-check log excerpt must keep about the last 50 lines of each failing step")
    assembled, built = scratch.assemble_and_build()
    check(assembled.returncode == 0 and built is not None and built.returncode == 0,
          f"a round with unreadable parts must assemble and build: {assembled.stderr.strip()!r}")
    if built is not None and built.returncode == 0:
        after = load(state_file(scratch.state_home))["auditedThrough"]
        check(after == {**seeded, "acme/cli-kit": merged["acme/cli-kit"]["windowEnd"]},
              f"a repository that could not be read, or that dropped a merged entry, must keep its old time after the "
              f"build: {after}")


def check_merged_list_cut_short(scratch: Collection) -> None:
    scratch.world["repos"]["acme/cli-kit"]["filler"] = {"count": 120, "start": 2000, "mergedAt": "@-1d"}
    scratch.world["faults"] = [{"match": r"after=", "stderr": "gh: Server Error (HTTP 502)"}]
    result = scratch.collect("--repo", "acme/cli-kit", "--since", "2026-01-01")
    check(result.returncode == 0, f"a merged list that stops early must not fail the round: {result.stderr.strip()!r}")
    if result.returncode != 0:
        return
    audit = scratch.merged()["acme/cli-kit"]
    check(audit["complete"] is False and audit["checked"] == 100 and audit["windowSource"] == "operator"
          and audit["windowStart"] == "2026-01-01T00:00:00Z"
          and any("acme/cli-kit" in notice and "merged" in notice for notice in scratch.collected()["notices"]),
          f"a merged list that could not be read to the start of an operator-named window must be marked incomplete: {audit}")


def check_rate_limit() -> None:
    reset = int(datetime.now(timezone.utc).timestamp()) + 1234
    reset_text = datetime.fromtimestamp(reset, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    message = "gh: API rate limit exceeded for user ID 1. (HTTP 403)"

    def spent(match: str, resource: str):
        def body(scratch: Collection) -> None:
            scratch.world["faults"] = [{"match": match, "stderr": message}]
            scratch.world["rateLimit"] = {resource: {"remaining": 0, "reset": reset}}
            result = scratch.collect()
            check(result.returncode == 3 and reset_text in result.stderr and not result.stdout.strip(),
                  f"a spent primary rate limit ({match}) must exit 3 and name the reset time {reset_text}: "
                  f"rc={result.returncode}, {result.stderr.strip()!r}")
            left = sorted(path.name for path in scratch.out.rglob("*")) if scratch.out.exists() else []
            check(not left, f"a spent primary rate limit must leave no output file: {left}")
            check(not scratch.sleeps(), "a spent primary rate limit must not be retried")
        return body

    scratch_collection(spent(r"^pr diff 138\b", "core"))       # after most of the round was read
    scratch_collection(spent(r"^api graphql\b", "graphql"))    # on the first GraphQL read


def check_refused_runs(scratch: Collection) -> None:
    occupied = scratch.root / "occupied"
    (occupied / "inputs").mkdir(parents=True)
    original = occupied / "inputs" / "keep"
    original.write_text("belongs to the operator")
    result = scratch.collect("--repo", "acme/cli-kit", out=occupied)
    check(result.returncode == 1 and original.exists() and not scratch.calls(),
          "collection must refuse a nonempty directory before any fetch or change")
    inside = HERE / "collected-inside-the-repository"
    result = scratch.collect(out=inside)
    check(result.returncode == 1 and not inside.exists() and "repository" in result.stderr and not scratch.calls(),
          f"an output directory inside a repository must be refused before anything is read: "
          f"rc={result.returncode}, {result.stderr.strip()!r}")
    result = scratch.collect("--repo", "acme/cli-kit; touch pwned")
    check(result.returncode == 2 and not scratch.calls(), f"a malformed --repo must be refused: rc={result.returncode}")
    state_file(scratch.state_home).parent.mkdir(parents=True)
    state_file(scratch.state_home).write_text("{not json", encoding="utf-8")
    result = scratch.collect()
    check(result.returncode == 1 and "audit state" in result.stderr and not scratch.out.exists(),
          f"an unreadable audit state file must refuse the run: rc={result.returncode}, {result.stderr.strip()!r}")


def check_stub_denies_writes(scratch: Collection) -> None:
    write(scratch.stub / "world.json", scratch.world)
    env = {**os.environ, "GH_STUB_DIR": str(scratch.stub)}
    writes = [
        ["pr", "comment", "421", "-R", "acme/ledger-app", "--body-file", "x"],
        ["pr", "review", "421", "-R", "acme/ledger-app", "--approve"],
        ["pr", "edit", "421", "-R", "acme/ledger-app", "--remove-reviewer", OPERATOR],
        ["pr", "merge", "421", "-R", "acme/ledger-app"],
        ["api", "-X", "POST", "repos/acme/ledger-app/issues/421/comments"],
        ["api", "repos/acme/ledger-app/issues/421/comments", "-f", "body=x"],
        ["api", "--method=DELETE", "repos/acme/ledger-app/issues/comments/1"],
        ["api", "graphql", "-f", "query=mutation { addComment(input: {}) { clientMutationId } }"],
        ["issue", "comment", "77", "-R", "acme/ledger-app", "--body", "x"],
        ["label", "create", "review:held"],
    ]
    for argv in writes:
        result = subprocess.run([str(GH_STUB / "gh"), *argv], capture_output=True, text=True, check=False, env=env)
        check(result.returncode == 3, f"the gh stand-in must deny {' '.join(argv[:3])}: rc={result.returncode}")
    check(len([call for call in scratch.calls() if call["denied"]]) == len(writes),
          "the gh stand-in must log every denied call")


def check_receipts() -> None:
    sys.path.insert(0, str(SCRIPTS))
    sys.dont_write_bytecode = True  # keep the skill's scripts directory free of caches
    try:
        receipts = importlib.import_module("receipts")
    except ImportError as error:
        check(False, f"receipts.py must be importable from the scripts directory: {error}")
        return
    finally:
        sys.path.pop(0)
    head = "ab" * 20

    def comment(body: str, at: str = "2026-12-01T00:00:00Z", by: str = OPERATOR) -> dict:
        return {"author": {"login": by}, "createdAt": at, "body": body}

    verdict = receipts.parse_verdict(f'Verdict: merge\r\nHead: {head}\r\nNotes: "Fine | as is."\r\n')
    check(verdict is not None and (verdict.verdict, verdict.head, verdict.notes) == ("merge", head, "Fine | as is."),
          f"the three-line verdict must parse with its notes: {verdict}")
    for body in (f'Verdict: merge\nHead: {head[:12]}\nNotes: ""', f'Verdict: approve\nHead: {head}\nNotes: ""',
                 f'Verdict: merge\nHead: {head}', f'Looks good.\n\nVerdict: merge\nHead: {head}\nNotes: ""',
                 f'Verdict: merge\nHead: {head}\nNotes: unquoted'):
        check(receipts.parse_verdict(body) is None, f"a comment that is not exactly a verdict must not parse: {body!r}")
    four = receipts.parse_receipt("Fleet: verdict-delta\nHead: abababa\nScores: V=1 U=?\nDetail: A rebase.")
    check(four is not None and (four.kind, four.head, four.verify, four.undo, four.detail)
          == ("verdict-delta", "abababa", 1, None, "A rebase."), f"the four-line receipt must parse: {four}")
    legacy = receipts.parse_receipt("Fleet: hold · Head: abababab · V=3 U=2 · Touches billing.")
    check(legacy is not None and (legacy.kind, legacy.head, legacy.verify, legacy.undo, legacy.detail)
          == ("hold", "abababab", 3, 2, "Touches billing."), f"the legacy single-line receipt must parse: {legacy}")
    for body in ("Fleet: auto-merge, merged at abababa.", "Fleet: skip\nHead: abababa\nScores: V=1 U=1\nDetail: x",
                 "Fleet: hold\nHead: abababa\nScores: V=4 U=1\nDetail: x", "Fleet: hold\nHead: nothex1\nScores: V=1 U=1\nDetail: x",
                 "Note.\nFleet: hold\nHead: abababa\nScores: V=1 U=1\nDetail: x"):
        check(receipts.parse_receipt(body) is None, f"a comment that is not a receipt in either form must not parse: {body!r}")

    auto = comment("Fleet: auto-merge\nHead: abababa\nScores: V=1 U=1\nDetail: Routine.", "2026-12-02T00:00:00Z")
    check(receipts.merge_authority([auto], OPERATOR, head).passes is True, "an auto-merge receipt at the final head must pass")
    check(receipts.merge_authority([{**auto, "author": {"login": "Octo-Operator"}}], OPERATOR, head).passes is False,
          "a receipt by any login but the operator's exact one must count for nothing")
    hold = comment("Fleet: hold · Head: abababa · V=? U=? · Base changed.", "2026-12-03T00:00:00Z")
    check(receipts.merge_authority([auto, hold], OPERATOR, head).passes is False,
          "a newer hold must supersede an earlier auto-merge receipt")
    merge = comment(f'Verdict: merge\nHead: {head}\nNotes: ""', "2026-12-01T00:00:00Z")
    later_auto = {**auto, "createdAt": "2026-12-04T00:00:00Z"}
    check(receipts.merge_authority([merge, hold], OPERATOR, head).passes is False
          and receipts.merge_authority([later_auto, merge, hold], OPERATOR, head).passes is True,
          "a hold after a merge verdict must fail unless a later auto-merge receipt covers the final head")
    earlier = comment(f'Verdict: merge\nHead: {"cd" * 20}\nNotes: ""', "2026-12-01T00:00:00Z")
    risky = comment("Fleet: verdict-delta\nHead: abababa\nScores: V=3 U=1\nDetail: New flow.", "2026-12-02T00:00:00Z")
    check(receipts.merge_authority([earlier, risky], OPERATOR, head).passes is False
          and receipts.merge_authority([earlier, auto], OPERATOR, head).passes is True
          and receipts.merge_authority([auto, {**earlier, "createdAt": "2026-12-03T00:00:00Z"}], OPERATOR, head).passes is False,
          "a merge verdict at an earlier head must pass only under a later routine verdict-delta or auto-merge receipt")
    changes = comment(f'Verdict: request changes\nHead: {"cd" * 20}\nNotes: "No."', "2026-12-05T00:00:00Z")
    check(receipts.merge_authority([merge, auto, changes], OPERATOR, head).passes is False,
          "a newest verdict of request changes must fail at any head")
    # By time: merge (12-01), hold (12-03), changes (12-05).
    prior = receipts.prior_verdict([changes, merge, hold], OPERATOR)
    check(prior is not None and prior.verdict.verdict == "request changes" and prior.verdict.at == changes["createdAt"]
          and prior.superseded is False,
          f"the prior verdict is the newest verdict, and a hold posted before it supersedes nothing: {prior}")
    prior = receipts.prior_verdict([merge, hold], OPERATOR)
    check(prior is not None and prior.verdict.verdict == "merge" and prior.superseded is True,
          f"a hold posted after the newest verdict supersedes it: {prior}")
    prior = receipts.prior_verdict([merge, {**hold, "author": {"login": "someone-else"}}], OPERATOR)
    check(prior is not None and prior.superseded is False, f"a hold by another login supersedes nothing: {prior}")
    check(receipts.prior_verdict([hold, auto], OPERATOR) is None, "with no operator verdict there is no prior verdict")
    owner_line = f"Owner: repo-captain · Author: worker-1 · Operator: {OPERATOR}"
    cases = {
        ("Intro.\r\n" + owner_line + "\r\nMore.", OPERATOR, False): ("trusted", "repo-captain"),
        ("No line here, though the owner: word appears.\n  Owner: indented\n> Owner: quoted\n- Owner: bulleted",
         OPERATOR, False): ("none", None),
        (owner_line + "\n" + owner_line, OPERATOR, False): ("ambiguous", None),
        (owner_line.replace("Owner:", "owner:"), OPERATOR, False): ("ambiguous", None),
        (owner_line.replace(OPERATOR, "another-operator"), OPERATOR, False): ("ambiguous", None),
        (owner_line, OPERATOR, True): ("external fork", None),
        (owner_line, "someone-else", False): ("external contributor", None),
    }
    for (body, author, cross), expected in cases.items():
        got = receipts.ownership(body, author, cross, OPERATOR)
        check((got.kind, got.role) == expected, f"ownership of {body[:40]!r} by {author}: {(got.kind, got.role)}")


def main() -> int:
    for script in (ASSEMBLE, BUILD, COLLECT, GH_STUB / "gh", GH_STUB / "sleep"):
        check(script.is_file(), f"missing script: {script}")
        check(script.is_file() and os.access(script, os.X_OK), f"script must be executable: {script}")
    check((SCRIPTS / "round_schema.py").is_file(), f"missing schema module: {SCRIPTS / 'round_schema.py'}")
    check(RECEIPTS.is_file(), f"missing receipt parser: {RECEIPTS}")
    scratch_round(check_valid_round)
    check_block_refusals()
    check_prior_verdicts()
    scratch_round(check_results)
    check_build_and_state()
    if COLLECT.is_file() and RECEIPTS.is_file():
        check_receipts()
        scratch_collection(check_stub_denies_writes)
        scratch_collection(check_refused_runs)
        scratch_collection(check_reader_path_collisions)
        scratch_collection(check_collected_round)
        scratch_collection(check_no_state_file)
        scratch_collection(check_limited_round)
        scratch_collection(check_incomplete_audits)
        scratch_collection(check_merged_list_cut_short)
        check_rate_limit()
    check_post()
    check_post_standing()
    check_post_after_hold()
    if failures:
        for failure in failures:
            print(f"FAIL {failure}")
        return 1
    print("reviewing-prs round scripts: all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
