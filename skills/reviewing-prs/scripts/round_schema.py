"""The shapes of a Review Round's data files, and the one validator for them.

assemble-round.py and build-review-page.py both import this module, so round
data that skipped assembly is refused by the same rules that assembly applies.
Every validator returns a list of refusals, one line each, in the form
`<owner>/<repo>#<number>: <field>: <what is wrong>`, and an empty list when the
data is accepted. Unknown keys are refused everywhere except in results.json.

A pull request's ref is `<owner>/<repo>#<number>`, a head is its 40-character
lowercase hexadecimal commit, and a time is UTC as `YYYY-MM-DDTHH:MM:SSZ`.
The page's saved-choice key for a card is `reviewing-prs:<ref>@<head>`, which
`ref_of(card)` and `card["head"]` give.

collected.json: written by the collection script, read by assemble
    scope       one line naming the count, the owners, and that nothing has
                been written to GitHub
    generated   when the facts were collected, in the operator's time zone
    notices     list of strings, anything that makes the round incomplete
    prs         list, one entry per open pull request in the round:
        repo, number, url, title, head
        owner     short ownership phrase, such as "owned by repo-captain"
        bucket    "held", "unclassified" or "bot" (a card), or "in-flight"
                  (a row: a trusted owner, not held, whatever its checks)
        status    one line of checks and conflict state for display
        checks    "pass", "fail" or "pending"
        conflict  true when it conflicts with its base
        size      {additions, deletions, files}
        priorVerdict    on a card only, when the operator has posted a verdict
                  on it at any head: the newest one, as {verdict: "merge" |
                  "request changes", head, notes?, postedAt, superseded}.
                  `head` is the head the verdict names, `notes` is left out
                  when blank, and `superseded` is true when an operator hold
                  receipt was posted after it.
    merged      list, one entry per repository whose merges were audited:
        repo
        windowStart, windowEnd   the audit window, as times
        windowSource   "last audit" (the window starts where the audit state
                  file says the last shown audit ended), "7-day default" (the
                  repository had no entry), or "operator" (a period the
                  operator named)
        complete  true only when every merge in the window was read and
                  tested, with no unreadable-repository notice and no dropped
                  entry
        checked   how many merges were tested for merge authority
        failing   the merges that fail it: [{number, url, title, reason}]

heads.json: written by the collection script, read by the build's --heads
    {"<ref>": "<head>"} for every pull request in collected.json. Assembly
    does not read it; collected.json carries the same heads. The build checks
    every card's head against it.

A reader block: one JSON file per pull request, written by its reader
    For a card (bucket held, unclassified or bot):
        ref, head       which pull request and commit the reader read; a head
                        that differs from the collected head is a stale block
        does            what it does, two or three plain sentences
        eli5            the same for a five-year-old, with no identifiers
        call            "Ready to merge", "Not ready" or "Your call"
        reason          one sentence
        suggestedNote   an instruction to the owning agent: required on "Not
                        ready", optional on "Your call", refused on "Ready to
                        merge"
        scopeNote       drift from the linked issue, or complexity the goal
                        does not need; may be empty
        notChecked      what the reader did not check; may be empty
        scores          {verify, undo}, each 1 to 3
        sensitiveKind   optional list of the sensitive kinds it touches
        priorFeedback   {stands, why}, required exactly when the collected
                        card has a priorVerdict and refused otherwise.
                        `stands` is true when the reader judged that nothing
                        since the verdict acted on it; `why` is one sentence
      What it changes (all optional):
        situations      {rows: [{situation, before, after, described: "yes" |
                        "no" | "unchanged"}], source?, sourceNote?}
        text            {before?, after?, none?, source?, sourceNote?}
        screenshots     {before?, after?, sourceNote?}, addresses of real
                        screenshots
        code            [{title, file, why, lines: [diff line]}]
        rest            one line for the rest of the diff
      Evidence (all optional):
        proof           what shows the change works
        testsNote       one line, only when something is off with the tests
        weakenedTests   list, one line per weakened or removed test
        feedback        open or declined review feedback
        asked           what the linked issue asked for
      Risk (optional, with scores and sensitiveKind above):
        ifWrong         what goes wrong, and whether a revert undoes it
      `source` is "diff", "tests" or "screenshot". The checks line comes from
      the collected `checks` and `status`, never from a block.
    For an in-flight row, the reduced block: only ref, head, scores and the
        optional sensitiveKind. Any other key, `call` included, is refused.
    The failure marker, when a reader failed or its block was refused twice:
        exactly {"ref": "<ref>", "failed": true}
    A block never sets a field that collected.json owns.

results.json: optional, written by the posting script's apply step
    {"results": [{ref, head, verdict, posted, notes?}]}, one entry per pull
    request it handled. `head` is the head the posted comment names and
    `posted` is true once the comment is confirmed on GitHub, and `comment`
    is "posted" when that apply posted it or "already posted" when an
    identical verdict was already in effect. `confirmedAt` is the time apply
    confirmed either. Assembly sets the card's priorVerdict to that verdict,
    standing, only for an entry with `posted` true, `comment` "posted", a
    verdict of "merge" or "request changes", and a head equal to the card's.
    For either comment value it then copies `confirmedAt` onto a priorVerdict
    with the same verdict, head and notes. Other keys in an entry are ignored.

round.json: written only by assemble, read by the build and the page
    scope, generated, notices, merged   as in collected.json
    prs         the cards, in collected order: every collected field, every
                block field but priorFeedback, `sensitiveKind` always a list,
                and `readerFailed`. A card's priorVerdict adds `stands` and a
                one-sentence `why`, decided by assembly, and has no
                `postedAt` when it was marked from results.json. Its
                optional `confirmedAt` is when the posting script last
                confirmed that verdict, from results.json.
    inFlight    the rows, in collected order: every collected field, `scores`,
                `sensitiveKind` and `readerFailed`
    A card whose reader failed has `readerFailed` true, `call` "Your call",
    `reason` "No reader finished this pull request", empty `does`, `eli5`,
    `scopeNote` and `notChecked`, and `scores` null. A row whose reader failed
    has `readerFailed` true and `scores` null: its hold tests were not
    checked. A row meets a hold test when it names a sensitive kind or its
    verify times undo is 3 or more.

The audit state file: read by the collection script, advanced only by the build
    ${XDG_STATE_HOME:-$HOME/.local/state}/reviewing-prs/audit-state.json
    {"auditedThrough": {"<owner>/<repo>": "<time>"}}, the end of the last
    audit window shown for each repository. `read_audit_state` is its one
    reader.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Callable

HEAD_RE = re.compile(r"^[0-9a-f]{40}$")
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
TIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

CALLS = ("Ready to merge", "Not ready", "Your call")
CARD_BUCKETS = ("held", "unclassified", "bot")
ROW_BUCKET = "in-flight"
POSTED_VERDICTS = ("merge", "request changes")
READER_FAILED_REASON = "No reader finished this pull request"


class Obj:
    """A JSON object with these required and optional fields and no others."""

    def __init__(self, required: dict[str, Any], optional: dict[str, Any] | None = None) -> None:
        self.required = required
        self.optional = optional or {}


class ListOf:
    def __init__(self, item: Any) -> None:
        self.item = item


def _text(value: Any) -> str | None:
    return None if isinstance(value, str) else "must be a string"


def _words(value: Any) -> str | None:
    return None if isinstance(value, str) and value.strip() else "must be a non-empty string"


def _boolean(value: Any) -> str | None:
    return None if isinstance(value, bool) else "must be true or false"


def _count(value: Any) -> str | None:
    is_count = isinstance(value, int) and not isinstance(value, bool) and value >= 0
    return None if is_count else "must be a whole number, 0 or more"


def _number(value: Any) -> str | None:
    is_number = isinstance(value, int) and not isinstance(value, bool) and value >= 1
    return None if is_number else "must be a pull request number"


def _score(value: Any) -> str | None:
    is_score = isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 3
    return None if is_score else "must be 1, 2 or 3"


def _matching(pattern: re.Pattern[str], described: str) -> Callable[[Any], str | None]:
    def check(value: Any) -> str | None:
        if isinstance(value, str) and pattern.fullmatch(value):
            return None
        return f"must be {described}, got {value!r}"
    return check


def _one_of(*allowed: Any) -> Callable[[Any], str | None]:
    def check(value: Any) -> str | None:
        if any(value is choice or (type(value) is type(choice) and value == choice) for choice in allowed):
            return None
        return f"must be {' or '.join(json.dumps(choice) for choice in allowed)}, got {json.dumps(value)}"
    return check


_head = _matching(HEAD_RE, "a 40-character lowercase hex SHA")
_repo = _matching(REPO_RE, "<owner>/<repo>")
_time = _matching(TIME_RE, "a UTC time as YYYY-MM-DDTHH:MM:SSZ")
_source = _one_of("diff", "tests", "screenshot")

SCORES = Obj({"verify": _score, "undo": _score})
SENSITIVE_KIND = ListOf(_words)

COLLECTED_REQUIRED = {
    "repo": _repo,
    "number": _number,
    "url": _words,
    "title": _text,
    "head": _head,
    "owner": _words,
    "bucket": _one_of(*CARD_BUCKETS, ROW_BUCKET),
    "status": _text,
    "checks": _one_of("pass", "fail", "pending"),
    "conflict": _boolean,
    "size": Obj({"additions": _count, "deletions": _count, "files": _count}),
}
PRIOR_FACTS = {"verdict": _one_of(*POSTED_VERDICTS), "head": _head, "superseded": _boolean}
COLLECTED_OPTIONAL = {
    "priorVerdict": Obj({**PRIOR_FACTS, "postedAt": _time}, {"notes": _words}),
}
ROUND_CARD_OPTIONAL = {
    "priorVerdict": Obj({**PRIOR_FACTS, "stands": _boolean, "why": _words},
                        {"notes": _words, "postedAt": _time, "confirmedAt": _time}),
}
COLLECTED_PR = Obj(COLLECTED_REQUIRED, COLLECTED_OPTIONAL)

READER_REQUIRED = {
    "does": _words,
    "eli5": _words,
    "call": _one_of(*CALLS),
    "reason": _words,
    "scopeNote": _text,
    "notChecked": _text,
    "scores": SCORES,
}
READER_OPTIONAL = {
    "suggestedNote": _words,
    "sensitiveKind": SENSITIVE_KIND,
    "situations": Obj(
        {"rows": ListOf(Obj({"situation": _text, "before": _text, "after": _text,
                             "described": _one_of("yes", "no", "unchanged")}))},
        {"source": _source, "sourceNote": _text},
    ),
    "text": Obj({}, {"before": _text, "after": _text, "none": _text, "source": _source, "sourceNote": _text}),
    "screenshots": Obj({}, {"before": _words, "after": _words, "sourceNote": _text}),
    "code": ListOf(Obj({"title": _text, "file": _text, "why": _words, "lines": ListOf(_text)})),
    "rest": _text,
    "proof": _text,
    "testsNote": _text,
    "weakenedTests": ListOf(_words),
    "feedback": _text,
    "asked": _text,
    "ifWrong": _text,
}
BLOCK = Obj({"ref": _text, "head": _head, **READER_REQUIRED},
            {**READER_OPTIONAL, "priorFeedback": Obj({"stands": _boolean, "why": _words})})
REDUCED_BLOCK = Obj({"ref": _text, "head": _head, "scores": SCORES}, {"sensitiveKind": SENSITIVE_KIND})
REDUCED_BLOCK_KEYS = "ref, head, scores and sensitiveKind"

CARD = Obj(
    {**COLLECTED_REQUIRED, **READER_REQUIRED, "sensitiveKind": SENSITIVE_KIND, "readerFailed": _one_of(False)},
    {**ROUND_CARD_OPTIONAL, **{key: spec for key, spec in READER_OPTIONAL.items() if key != "sensitiveKind"}},
)
FAILED_CARD = Obj(
    {**COLLECTED_REQUIRED, "does": _one_of(""), "eli5": _one_of(""), "call": _one_of("Your call"),
     "reason": _one_of(READER_FAILED_REASON), "scopeNote": _one_of(""), "notChecked": _one_of(""),
     "scores": _one_of(None), "sensitiveKind": _one_of([]), "readerFailed": _one_of(True)},
    ROUND_CARD_OPTIONAL,
)
ROW = Obj({**COLLECTED_REQUIRED, "scores": SCORES, "sensitiveKind": SENSITIVE_KIND,
           "readerFailed": _one_of(False)})
FAILED_ROW = Obj({**COLLECTED_REQUIRED, "scores": _one_of(None), "sensitiveKind": _one_of([]),
                  "readerFailed": _one_of(True)})

MERGED = ListOf(Obj({
    "repo": _repo,
    "windowStart": _time,
    "windowEnd": _time,
    "windowSource": _one_of("last audit", "7-day default", "operator"),
    "complete": _boolean,
    "checked": _count,
    "failing": ListOf(Obj({"number": _number, "url": _words, "title": _text, "reason": _words})),
}))
# The top-level fields collected.json and round.json share, beside their pull request lists.
ROUND_HEADER = Obj({"scope": _text, "generated": _text, "notices": ListOf(_text), "merged": MERGED})

# The order assemble writes a card's and a row's keys in.
CARD_KEYS = [*COLLECTED_REQUIRED, *COLLECTED_OPTIONAL, *READER_REQUIRED, *READER_OPTIONAL, "readerFailed"]
ROW_KEYS = [*COLLECTED_REQUIRED, "scores", "sensitiveKind", "readerFailed"]


def _walk(spec: Any, value: Any, label: str, where: str, out: list[str]) -> None:
    if isinstance(spec, Obj):
        if not isinstance(value, dict):
            out.append(f"{label}: {where or 'value'}: must be a JSON object")
            return
        prefix = f"{where}." if where else ""
        fields = {**spec.required, **spec.optional}
        missing = [prefix + key for key in spec.required if key not in value]
        unknown = [prefix + str(key) for key in value if key not in fields]
        if missing:
            out.append(f"{label}: missing fields: {', '.join(missing)}")
        if unknown:
            out.append(f"{label}: unknown fields: {', '.join(unknown)}")
        for key, field_spec in fields.items():
            if key in value:
                _walk(field_spec, value[key], label, prefix + key, out)
    elif isinstance(spec, ListOf):
        if not isinstance(value, list):
            out.append(f"{label}: {where}: must be a JSON array")
            return
        for index, item in enumerate(value):
            _walk(spec.item, item, label, f"{where}[{index}]", out)
    else:
        message = spec(value)
        if message:
            out.append(f"{label}: {where}: {message}")


def ref_of(entry: Any) -> str | None:
    """`<owner>/<repo>#<number>` for a collected entry, card or row, or None when it has no valid one."""
    if not isinstance(entry, dict):
        return None
    repo, number = entry.get("repo"), entry.get("number")
    if _repo(repo) is None and _number(number) is None:
        return f"{repo}#{number}"
    return None


def _call_rules(label: str, entry: dict[str, Any], checks: Any, conflict: Any, out: list[str]) -> None:
    call = entry.get("call")
    if call == "Ready to merge":
        if checks != "pass":
            out.append(f'{label}: call: "Ready to merge" needs passing checks, and the collected checks are "{checks}"')
        if conflict is not False:
            out.append(f'{label}: call: "Ready to merge" is refused on a pull request that conflicts with its base')
        if "suggestedNote" in entry:
            out.append(f'{label}: suggestedNote: a "Ready to merge" card never carries one')
    if call == "Not ready" and "suggestedNote" not in entry:
        out.append(f'{label}: suggestedNote: a "Not ready" card needs one')


def _duplicate_refs(entries: list[Any], out: list[str]) -> None:
    seen: set[str] = set()
    for entry in entries:
        ref = ref_of(entry)
        if ref is not None and ref in seen:
            out.append(f"{ref}: appears more than once in the round")
        if ref is not None:
            seen.add(ref)


def _top_level(data: dict[str, Any], name: str, lists: tuple[str, ...], out: list[str]) -> list[list[Any]]:
    """Check the shared header, and return each named pull request list (empty when it is unusable)."""
    _walk(ROUND_HEADER, {key: value for key, value in data.items() if key not in lists}, name, "", out)
    found = []
    for key in lists:
        if key not in data:
            out.append(f"{name}: missing fields: {key}")
        elif not isinstance(data[key], list):
            out.append(f"{name}: {key}: must be a JSON array")
        found.append(data[key] if isinstance(data.get(key), list) else [])
    return found


def validate_collected(data: Any) -> list[str]:
    out: list[str] = []
    if not isinstance(data, dict):
        return ["collected.json: must contain a top-level JSON object"]
    (prs,) = _top_level(data, "collected.json", ("prs",), out)
    for index, pr in enumerate(prs):
        _walk(COLLECTED_PR, pr, ref_of(pr) or f"prs[{index}]", "", out)
    _duplicate_refs(prs, out)
    return out


def is_failure_marker(block: Any) -> bool:
    return isinstance(block, dict) and "failed" in block


def validate_block(block: Any, pr: dict[str, Any]) -> list[str]:
    """Refusals for one reader block or failure marker against its collected pull request."""
    label = ref_of(pr) or "block"
    out: list[str] = []
    if not isinstance(block, dict):
        return [f"{label}: block: must be a JSON object"]
    if is_failure_marker(block):
        if set(block) != {"ref", "failed"} or block.get("ref") != label or block["failed"] is not True:
            out.append(f'{label}: failed: a failure marker is exactly {{"ref": "{label}", "failed": true}}')
        return out
    reduced = pr.get("bucket") == ROW_BUCKET
    spec = REDUCED_BLOCK if reduced else BLOCK
    checked = dict(block)
    for key in block:
        if key in COLLECTED_REQUIRED and key != "head" or key in COLLECTED_OPTIONAL:
            out.append(f"{label}: {key}: comes only from collection; a reader block may not set it")
            del checked[key]
        elif reduced and key not in spec.required and key not in spec.optional:
            out.append(f"{label}: {key}: an in-flight block carries only {REDUCED_BLOCK_KEYS}")
            del checked[key]
    _walk(spec, checked, label, "", out)
    head = block.get("head")
    if _head(head) is None and head != pr.get("head"):
        out.append(f"{label}: head: the block was read at {head}, and the collected head is {pr.get('head')} (stale block)")
    if not reduced:
        _call_rules(label, block, pr.get("checks"), pr.get("conflict"), out)
        if "priorVerdict" in pr and "priorFeedback" not in block:
            out.append(f"{label}: priorFeedback: required, because the operator posted a verdict on this pull request")
        elif "priorVerdict" not in pr and "priorFeedback" in block:
            out.append(f"{label}: priorFeedback: refused, because the operator has posted no verdict on this pull request")
    return out


def validate_round(data: Any) -> list[str]:
    """Refusals for round.json. The build refuses any round this refuses."""
    out: list[str] = []
    if not isinstance(data, dict):
        return ["round.json: must contain a top-level JSON object"]
    cards, rows = _top_level(data, "round.json", ("prs", "inFlight"), out)
    for index, card in enumerate(cards):
        label = ref_of(card) or f"prs[{index}]"
        failed = isinstance(card, dict) and card.get("readerFailed") is True
        _walk(FAILED_CARD if failed else CARD, card, label, "", out)
        if isinstance(card, dict):
            if card.get("bucket") == ROW_BUCKET:
                out.append(f"{label}: bucket: an in-flight pull request belongs in inFlight, not prs")
            _call_rules(label, card, card.get("checks"), card.get("conflict"), out)
    for index, row in enumerate(rows):
        label = ref_of(row) or f"inFlight[{index}]"
        failed = isinstance(row, dict) and row.get("readerFailed") is True
        _walk(FAILED_ROW if failed else ROW, row, label, "", out)
        if isinstance(row, dict) and row.get("bucket") in CARD_BUCKETS:
            out.append(f"{label}: bucket: only an in-flight pull request belongs in inFlight")
    _duplicate_refs([*cards, *rows], out)
    return out


def validate_results(data: Any) -> list[str]:
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        return ['results.json: must be {"results": [...]}']
    out: list[str] = []
    entry_spec = {"ref": _words, "head": _head, "verdict": _words, "posted": _boolean}
    for index, entry in enumerate(data["results"]):
        label = f"results.json: results[{index}]"
        if not isinstance(entry, dict):
            out.append(f"{label}: must be a JSON object")
            continue
        missing = [key for key in entry_spec if key not in entry]
        if missing:
            out.append(f"{label}: missing fields: {', '.join(missing)}")
        for key, check in {**entry_spec, "notes": _text, "confirmedAt": _time}.items():
            if key in entry and check(entry[key]):
                out.append(f"{label}: {key}: {check(entry[key])}")
    return out


def audit_state_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "reviewing-prs" / "audit-state.json"


def read_audit_state(path: Path) -> dict[str, str]:
    """The recorded end time per repository; empty when the file does not exist yet.

    Raises ValueError when the file exists and is not a readable audit state.
    """
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"could not read the audit state file {path}: {error}") from error
    times = data.get("auditedThrough") if isinstance(data, dict) else None
    if not isinstance(times, dict) or set(data) != {"auditedThrough"} or any(
        _repo(repo) or _time(time) for repo, time in times.items()
    ):
        raise ValueError(
            f'the audit state file {path} must be {{"auditedThrough": {{"<owner>/<repo>": "<time>"}}}}'
        )
    return dict(times)
