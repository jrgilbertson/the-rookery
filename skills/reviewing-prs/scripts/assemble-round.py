#!/usr/bin/env python3
"""Assemble a Review Round's round.json from collected facts and reader blocks.

This is the only writer of round data. Identity and status come from
collected.json, and everything a reader judged comes from that pull request's
block. round_schema.py documents every file shape named here.

Inputs
    collected.json   the collection script's facts for the round
    blocks_dir       a directory holding one `*.json` file per collected pull
                     request: a reader block, a reduced block for an in-flight
                     pull request, or a failure marker
    --results FILE   optional results.json from the posting script. Each card
                     whose head a comment posted by that apply names gets that
                     verdict as its standing prior verdict, so a page can be
                     rebuilt after posting without collecting again. A card
                     whose identical verdict apply found already posted keeps
                     its prior verdict. Either way the prior verdict records
                     when apply confirmed it, so the page drops a saved choice
                     that confirmation acknowledged. Nothing else in the round
                     changes.

Output
    round.json       written with mode 0600 only when nothing is refused

States
    Written: every block was accepted. A failure marker becomes a "Your call"
    card with the reason "No reader finished this pull request", or an
    in-flight row marked as not checked. A card's prior verdict stands only
    when no later hold supersedes it, its reader finished and judged that it
    stands, and it names the card's head or asks for changes. A merge verdict
    covers only the commit it names, so one at an earlier head never stands.
    Every other prior verdict needs a fresh decision.
    Refused: every refusal is printed to stderr, one line each, naming the
    pull request and the field, and no file is written. Refused are an
    unknown key, a block read at another head than the collected one, a `call`
    outside the three exact strings, "Ready to merge" against checks that are
    not passing or a conflict, a suggested note on "Ready to merge", no
    suggested note on "Not ready", no priorFeedback on a card with a prior
    verdict or one on a card without, a field that only collection may set, an
    in-flight block that carries more than its scores and sensitive kind, a
    pull request with no block or with two, and a block for a pull request
    that was not collected. Never edit a refused block by hand: run its reader
    once more, and pass a failure marker if it is refused again.

Exit codes
    0   round.json written
    1   refused or could not finish the output; any previous round is preserved
    2   wrong command-line arguments
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True  # keep the installed skill directory free of caches

import round_schema as schema  # noqa: E402


class AssembleError(Exception):
    """Raised with every refusal found, one per line."""


def reject_non_finite(value: str) -> None:
    raise ValueError(f"non-finite JSON constant is not allowed: {value}")


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_bytes().decode("utf-8"), parse_constant=reject_non_finite)
    except (OSError, UnicodeDecodeError, ValueError) as error:
        raise AssembleError(f"{path}: could not read JSON: {error}") from error


def read_blocks(blocks_dir: Path, prs: dict[str, dict[str, Any]], refusals: list[str]) -> dict[str, dict[str, Any]]:
    """Each collected pull request's accepted block, keyed by ref."""
    if not blocks_dir.is_dir():
        raise AssembleError(f"{blocks_dir}: blocks directory not found")
    blocks: dict[str, dict[str, Any]] = {}
    for path in sorted(blocks_dir.glob("*.json")):
        try:
            block = read_json(path)
        except AssembleError as error:
            refusals.append(str(error))
            continue
        ref = block.get("ref") if isinstance(block, dict) else None
        if not isinstance(ref, str) or ref not in prs:
            refusals.append(f"{ref if isinstance(ref, str) else path.name}: ref: {path.name} names no collected pull request")
        elif ref in blocks:
            refusals.append(f"{ref}: ref: {path.name} is a second block for this pull request")
        else:
            blocks[ref] = block
            refusals.extend(schema.validate_block(block, prs[ref]))
    for ref in prs:
        if ref not in blocks:
            refusals.append(f"{ref}: no block or failure marker in {blocks_dir}")
    return blocks


SUPERSEDED = "A hold receipt posted after this verdict returned the pull request to you."
UNJUDGED = "No reader finished this pull request, so nothing shows whether this verdict still stands."
MERGE_MOVED = "A merge verdict covers only the commit it names, and this pull request has moved since."
POSTED_THIS_ROUND = "You posted this verdict from this round."


def stands(prior: dict[str, Any], feedback: dict[str, Any] | None, head: str) -> tuple[bool, str]:
    """Whether a prior verdict still stands, and one sentence saying why or why not."""
    if prior["superseded"]:
        return False, SUPERSEDED
    if feedback is None:
        return False, UNJUDGED
    if not feedback["stands"]:
        return False, feedback["why"]
    if prior["head"] != head and prior["verdict"] != "request changes":
        return False, MERGE_MOVED
    return True, feedback["why"]


def assemble_entry(pr: dict[str, Any], block: dict[str, Any]) -> dict[str, Any]:
    """One card or in-flight row: the collected facts, then what the reader's block adds."""
    failed = schema.is_failure_marker(block)
    feedback = None if failed else block.get("priorFeedback")
    entry = {**pr, "sensitiveKind": [], **block, "readerFailed": failed}
    entry.pop("priorFeedback", None)
    if failed:
        entry["scores"] = None
        if pr["bucket"] != schema.ROW_BUCKET:
            entry.update(does="", eli5="", call="Your call", reason=schema.READER_FAILED_REASON,
                         scopeNote="", notChecked="")
    if "priorVerdict" in pr:
        standing, why = stands(pr["priorVerdict"], feedback, pr["head"])
        entry["priorVerdict"] = {**pr["priorVerdict"], "stands": standing, "why": why}
    return entry


def collected_ref(pr: dict[str, Any]) -> str:
    ref = schema.ref_of(pr)
    if ref is None:
        raise AssembleError("collected pull request has no valid repository and number")
    return ref


def mark_posted(cards: list[dict[str, Any]], results: dict[str, Any]) -> int:
    """Make a confirmed posted comment the standing prior verdict of the card whose head it names.

    Nothing was collected after the comment, so no reader judgment is needed.
    """
    posted: dict[tuple[str, str], dict[str, Any]] = {}
    confirmed: dict[tuple[str, str], dict[str, Any]] = {}
    for entry in results["results"]:
        if not entry["posted"] or entry["verdict"] not in schema.POSTED_VERDICTS:
            continue
        key = (entry["ref"], entry["head"])
        notes = " ".join(str(entry.get("notes") or "").split())
        confirmed[key] = {"verdict": entry["verdict"], "notes": notes, "at": entry.get("confirmedAt")}
        # An identical verdict skipped as already posted changes nothing, so the card keeps its collected state.
        if entry.get("comment") == "posted":
            posted[key] = {"verdict": entry["verdict"], "head": entry["head"], **({"notes": notes} if notes else {}),
                           "superseded": False, "stands": True, "why": POSTED_THIS_ROUND}
    marked = 0
    for card in cards:
        key = (collected_ref(card), card["head"])
        if key in posted:
            card["priorVerdict"] = posted[key]
            marked += 1
        prior, last = card.get("priorVerdict"), confirmed.get(key)
        if prior and last and last["at"] and prior["head"] == card["head"] and prior["verdict"] == last["verdict"] \
                and " ".join(str(prior.get("notes") or "").split()) == last["notes"]:
            prior["confirmedAt"] = last["at"]
    return marked


def assemble(collected_path: Path, blocks_dir: Path, output_path: Path, results_path: Path | None) -> str:
    collected = read_json(collected_path)
    refusals = schema.validate_collected(collected)
    if refusals:
        raise AssembleError("\n".join(refusals))
    results = read_json(results_path) if results_path is not None else None
    if results is not None:
        refusals.extend(schema.validate_results(results))

    prs = {collected_ref(pr): pr for pr in collected["prs"]}
    blocks = read_blocks(blocks_dir, prs, refusals)
    if refusals:
        raise AssembleError("\n".join(refusals))

    entries = [assemble_entry(pr, blocks[ref]) for ref, pr in prs.items()]
    cards = [entry for entry in entries if entry["bucket"] != schema.ROW_BUCKET]
    rows = [entry for entry in entries if entry["bucket"] == schema.ROW_BUCKET]
    marked = mark_posted(cards, results) if results is not None else 0
    round_data = {
        "scope": collected["scope"],
        "generated": collected["generated"],
        "notices": collected["notices"],
        "prs": [{key: card[key] for key in schema.CARD_KEYS if key in card} for card in cards],
        "inFlight": [{key: row[key] for key in schema.ROW_KEYS} for row in rows],
        "merged": collected["merged"],
    }
    refusals = schema.validate_round(round_data)
    if refusals:
        raise AssembleError("\n".join(refusals))

    text = json.dumps(round_data, indent=2, ensure_ascii=False) + "\n"
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output_path.parent,
                                         prefix=".round-", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(text)
        os.replace(temporary, output_path)
    except (OSError, UnicodeError) as error:
        raise AssembleError(f"{output_path}: could not write round data: {error}") from error
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    failed = sum(1 for entry in entries if entry["readerFailed"])
    return (f"Assembled {output_path}: {len(cards)} cards, {len(rows)} in-flight rows, "
            f"{failed} with no finished reader, {marked} posted verdicts marked")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Assemble a reviewing-prs round.json from collected.json and reader blocks."
    )
    parser.add_argument("collected_json", type=Path, help="Path to the collection script's collected.json")
    parser.add_argument("blocks_dir", type=Path, help="Directory of reader blocks and failure markers, one *.json per pull request")
    parser.add_argument("round_json", type=Path, help="Path to write round.json")
    parser.add_argument("--results", type=Path, default=None,
                        help="Optional results.json from the posting script, to mark posted verdicts")
    args = parser.parse_args(argv)
    try:
        summary = assemble(args.collected_json, args.blocks_dir, args.round_json, args.results)
    except AssembleError as error:
        for line in str(error).splitlines():
            print(f"assemble-round: {line}", file=sys.stderr)
        return 1
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
