#!/usr/bin/env python3
"""Check the reviewing-prs round scripts: assembly, the round schema and the build's audit state.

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
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCRIPTS = ROOT / "skills/reviewing-prs/scripts"
ASSEMBLE = SCRIPTS / "assemble-round.py"
BUILD = SCRIPTS / "build-review-page.py"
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
        scratch.block("acme/ledger-app#409")["postedVerdict"] = {"verdict": "merge"}
        stderr = scratch.refused("blocks that set collected fields", "acme/ledger-app#421", "repo",
                                 "acme/ledger-app#418", "number", "acme/ledger-app#409", "postedVerdict")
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


def check_results(scratch: Round) -> None:
    first = scratch.assemble()
    check(first.returncode == 0, f"assembling before posting must succeed: {first.stderr.strip()!r}")
    if first.returncode != 0:
        return
    before = load(scratch.out)
    collected_bytes = (scratch.root / "collected.json").read_bytes()
    results = {"results": [
        {"ref": "acme/ledger-app#409", "head": scratch.pr("acme/ledger-app#409")["head"],
         "verdict": "merge", "notes": "", "posted": True},
        {"ref": "acme/ledger-app#421", "head": scratch.pr("acme/ledger-app#421")["head"],
         "verdict": "request changes", "notes": "Keep the old rounding.", "posted": True},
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
    posted = {f"{pr['repo']}#{pr['number']}": pr.get("postedVerdict") for pr in after["prs"]}
    check(posted["acme/ledger-app#409"] == {"verdict": "merge"},
          f"a posted merge with empty notes must be marked without notes: {posted['acme/ledger-app#409']}")
    check(posted["acme/ledger-app#421"] == {"verdict": "request changes", "notes": "Keep the old rounding."},
          f"a posted request for changes must be marked with its notes: {posted['acme/ledger-app#421']}")
    check(posted["acme/ledger-app#418"] is None, "a verdict posted at another head must not be marked")
    check(posted["acme/cli-kit#134"] is None, "a verdict that was not posted must not be marked")
    for pr in after["prs"]:
        if f"{pr['repo']}#{pr['number']}" in ("acme/ledger-app#409", "acme/ledger-app#421"):
            pr.pop("postedVerdict")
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


def main() -> int:
    for script in (ASSEMBLE, BUILD):
        check(script.is_file(), f"missing script: {script}")
        check(script.is_file() and os.access(script, os.X_OK), f"script must be executable: {script}")
    check((SCRIPTS / "round_schema.py").is_file(), f"missing schema module: {SCRIPTS / 'round_schema.py'}")
    scratch_round(check_valid_round)
    check_block_refusals()
    scratch_round(check_results)
    check_build_and_state()
    if failures:
        for failure in failures:
            print(f"FAIL {failure}")
        return 1
    print("reviewing-prs round scripts: all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
