"""The one parser of the review contract's comment and ownership formats.

references/review-contract.md owns these formats and the rules applied to
them. This module reads them and applies those rules; it defines none of its
own. Every script that reads a verdict, a receipt or an ownership line imports
it, so two scripts never disagree about the same comment.

Inputs
    A comment is GitHub's own shape for a top-level pull request comment:
    {"author": {"login": ...} or null, "createdAt": "<time>", "body": "..."}.
    Only comments whose author login equals the operator's exactly are read.

What it reads
    parse_verdict(body)   the three-line verdict, as a Verdict, or None. The
                          whole comment must be those three lines.
    parse_receipt(body)   a receipt in the four-line form or the legacy
                          single-line middle-dot form, as a Receipt, or None.
                          The whole comment must be the receipt.
    operator_events(comments, operator)
                          the operator's verdicts and receipts, oldest first
    posted_verdict(comments, operator, head)
                          the operator's newest verdict whose Head: is `head`
    newest_verdict(comments, operator)
                          the operator's newest verdict at any head
    prior_verdict(comments, operator)
                          a Prior: the operator's newest verdict at any head,
                          and whether an operator hold receipt posted after it
                          supersedes it; None when there is no verdict
    held_by_receipt(comments, operator)
                          True when the operator's newest receipt is a hold
    ownership(body, author, is_cross_repository, operator)
                          an Ownership by the contract's ownership test
    merge_authority(comments, operator, final_head)
                          an Authority: whether a merged pull request had
                          valid authority at its final head, and one sentence
                          of reason when it did not

A receipt's Head: is kept as written, 1 to 40 hexadecimal characters, because
the contract's merge-authority test is what refuses one shorter than 7.
`head_covers` applies that test. A score of `?` is read as None.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

VERDICT_RE = re.compile(r'Verdict: (merge|request changes)\nHead: ([0-9a-f]{40})\nNotes: "(.*)"')
RECEIPT_KINDS = "hold|auto-merge|verdict-delta"
RECEIPT_RE = re.compile(
    rf"Fleet: ({RECEIPT_KINDS})\nHead: ([0-9a-fA-F]{{1,40}})\nScores: V=([1-3?]) U=([1-3?])\nDetail: (.*)"
)
LEGACY_RECEIPT_RE = re.compile(
    rf"Fleet: ({RECEIPT_KINDS}) · Head: ([0-9a-fA-F]{{1,40}}) · V=([1-3?]) U=([1-3?]) · (.*)"
)
OWNER_LINE_RE = re.compile(r"Owner: (\S.*?) · Author: (\S.*?) · Operator: (\S+)")
MIN_HEAD_PREFIX = 7


@dataclass(frozen=True)
class Verdict:
    verdict: str  # "merge" or "request changes"
    head: str     # the reviewed head, 40 characters
    notes: str
    at: str = ""  # when the comment was posted


@dataclass(frozen=True)
class Receipt:
    kind: str           # "hold", "auto-merge" or "verdict-delta"
    head: str           # as written, lowercased
    verify: int | None  # None for `?`
    undo: int | None
    detail: str
    at: str = ""


@dataclass(frozen=True)
class Prior:
    verdict: Verdict
    superseded: bool  # an operator hold receipt was posted after it


@dataclass(frozen=True)
class Ownership:
    kind: str         # "external fork", "external contributor", "trusted", "ambiguous" or "none"
    role: str | None  # the owner role, for "trusted" only


@dataclass(frozen=True)
class Authority:
    passes: bool
    reason: str  # empty when it passes


def _whole(body: Any) -> str:
    return body.replace("\r\n", "\n").strip() if isinstance(body, str) else ""


def parse_verdict(body: Any, at: str = "") -> Verdict | None:
    match = VERDICT_RE.fullmatch(_whole(body))
    return Verdict(match.group(1), match.group(2), match.group(3), at) if match else None


def parse_receipt(body: Any, at: str = "") -> Receipt | None:
    text = _whole(body)
    match = RECEIPT_RE.fullmatch(text) or LEGACY_RECEIPT_RE.fullmatch(text)
    if not match:
        return None
    kind, head, verify, undo, detail = match.groups()
    return Receipt(kind, head.lower(), None if verify == "?" else int(verify),
                   None if undo == "?" else int(undo), detail, at)


def _by_operator(comments: list[dict[str, Any]], operator: str) -> list[dict[str, Any]]:
    mine = [c for c in comments if isinstance(c, dict) and (c.get("author") or {}).get("login") == operator]
    return sorted(mine, key=lambda c: str(c.get("createdAt") or ""))  # stable: equal times keep GitHub's order


def operator_events(comments: list[dict[str, Any]], operator: str) -> list[Verdict | Receipt]:
    events = []
    for comment in _by_operator(comments, operator):
        at = str(comment.get("createdAt") or "")
        event = parse_verdict(comment.get("body"), at) or parse_receipt(comment.get("body"), at)
        if event is not None:
            events.append(event)
    return events


def newest_verdict(comments: list[dict[str, Any]], operator: str) -> Verdict | None:
    verdicts = [e for e in operator_events(comments, operator) if isinstance(e, Verdict)]
    return verdicts[-1] if verdicts else None


def posted_verdict(comments: list[dict[str, Any]], operator: str, head: str) -> Verdict | None:
    verdicts = [e for e in operator_events(comments, operator) if isinstance(e, Verdict) and e.head == head]
    return verdicts[-1] if verdicts else None


def prior_verdict(comments: list[dict[str, Any]], operator: str) -> Prior | None:
    verdict, superseded = None, False
    for event in operator_events(comments, operator):
        if isinstance(event, Verdict):
            verdict, superseded = event, False
        elif event.kind == "hold":
            superseded = True
    return Prior(verdict, superseded) if verdict else None


def held_by_receipt(comments: list[dict[str, Any]], operator: str) -> bool:
    receipts = [e for e in operator_events(comments, operator) if isinstance(e, Receipt)]
    return bool(receipts) and receipts[-1].kind == "hold"


def head_covers(receipt_head: str, final_head: str) -> bool:
    """A receipt's Head: names the final head by at least a 7-character prefix."""
    return len(receipt_head) >= MIN_HEAD_PREFIX and final_head.startswith(receipt_head)


def ownership(body: Any, author: Any, is_cross_repository: bool, operator: str) -> Ownership:
    if is_cross_repository:
        return Ownership("external fork", None)
    if author != operator:
        return Ownership("external contributor", None)
    text = body.replace("\r\n", "\n") if isinstance(body, str) else ""
    lines = [line for line in text.split("\n") if line[:6].lower() == "owner:"]
    if not lines:
        return Ownership("none", None)
    match = OWNER_LINE_RE.fullmatch(lines[0]) if len(lines) == 1 else None
    if match and match.group(3) == operator:
        return Ownership("trusted", match.group(1))
    return Ownership("ambiguous", None)


def _routine(receipt: Receipt) -> bool:
    return receipt.verify is not None and receipt.undo is not None and receipt.verify * receipt.undo < 3


def _short(head: str) -> str:
    return head[:MIN_HEAD_PREFIX]


def _head_problem(receipt: Receipt, final_head: str) -> str:
    if len(receipt.head) < MIN_HEAD_PREFIX:
        return f"names a head shorter than {MIN_HEAD_PREFIX} characters ({receipt.head})"
    return f"names head {_short(receipt.head)}, not the final head {_short(final_head)}"


def merge_authority(comments: list[dict[str, Any]], operator: str, final_head: str) -> Authority:
    """The contract's merge-authority test for a merged pull request at its final head."""
    verdict = None
    later: list[Receipt] = []
    for event in operator_events(comments, operator):
        if isinstance(event, Verdict):
            verdict = event
            later.clear()
        else:
            later.append(event)
    newest = later[-1] if later else None

    if verdict is None:
        if newest is None:
            stray = any(_whole(c.get("body")).startswith("Fleet:") for c in _by_operator(comments, operator))
            return Authority(False, "Merged with no verdict and no auto-merge receipt."
                             + (" A comment that starts with Fleet: is not a receipt in either accepted form."
                                if stray else ""))
        if newest.kind != "auto-merge":
            return Authority(False, f"Merged with no verdict, and the newest receipt is a {newest.kind}, "
                                    "not an auto-merge.")
        if not head_covers(newest.head, final_head):
            return Authority(False, f"Merged with no verdict, and the auto-merge receipt {_head_problem(newest, final_head)}.")
        return Authority(True, "")

    if verdict.verdict == "request changes":
        return Authority(False, "Merged although the operator's newest verdict is request changes.")

    if verdict.head == final_head:
        holds = [i for i, e in enumerate(later) if e.kind == "hold"]
        if holds and not any(e.kind == "auto-merge" and head_covers(e.head, final_head) for e in later[holds[-1] + 1:]):
            return Authority(False, "A hold receipt was posted after the merge verdict, and no later auto-merge "
                                    "receipt covers the final head.")
        return Authority(True, "")

    earlier = f"The merge verdict names an earlier head ({_short(verdict.head)})"
    if newest is None:
        return Authority(False, f"{earlier}, and no receipt covers the change to the final head ({_short(final_head)}).")
    if newest.kind == "hold":
        return Authority(False, f"{earlier}, and the newest receipt after it is a hold.")
    if not head_covers(newest.head, final_head):
        return Authority(False, f"{earlier}, and the {newest.kind} receipt after it {_head_problem(newest, final_head)}.")
    if newest.kind == "verdict-delta" and not _routine(newest):
        scores = f"V={newest.verify or '?'} U={newest.undo or '?'}"
        return Authority(False, f"{earlier}, and the verdict-delta receipt's scores are not routine ({scores}).")
    return Authority(True, "")
