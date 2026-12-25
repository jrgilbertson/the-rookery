#!/usr/bin/env python3
"""Deterministic read-only preparation helper for Sessions audit runs.

Moves deterministic run-history indexing, multi-harness session discovery,
Orca session-journal cross-checking, UTC window slicing, and signal-focused
batch bundling out of ad-hoc agent turns. Operational drift checks remain
with the audit agent directly.

Subcommands:
  history          Index shared run history (100% of decisions.md, recent
                   reports) into a compact stdout summary + JSON index.
  query-decisions  Query decisions-index.json by keyword, disposition, or
                   Loop card UUID(s) without loading decisions.md.
  prepare          Discover local sessions across harnesses, cross-check Orca's
                   session journal, slice transcripts to the UTC window, and
                   pack signal-focused batch bundles for 2-turn mining.
  check-card-reads Report which Impeccable Loop cards had their answer read by
                   a session on this host, and whether every store was searched.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import stat
from collections import Counter, defaultdict, deque
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, NamedTuple, TypeVar
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname


_T = TypeVar("_T")
SQLITE_BUSY_TIMEOUT_S = 2.0
UUID_RE = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
ISO_TS_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2}))\b")
RUN_FILE_TS_RE = re.compile(r"runs/(\d{4}-\d{2}-\d{2}-\d{6})-[^\s`)]+\.md")
DATE_PREFIX_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
AGY_EXIT_RE = re.compile(r"Command exited with code (\d+)")
AGY_STAMP_RE = re.compile(r"^(Created|Completed) At:")
CLAUDE_STRIP_BLOCK_RE = re.compile(
    r"<(?:task-notification|local-command-caveat|local-command-stdout|"
    r"local-command-stderr|system-reminder)[^>]*>.*?</(?:task-notification|"
    r"local-command-caveat|local-command-stdout|local-command-stderr|"
    r"system-reminder)>",
    re.S,
)
CLAUDE_STRIP_TAG_RE = re.compile(r"</?(?:command-message|command-name|command-args|user_query)[^>]*>")
ORCA_PREAMBLE_RE = re.compile(r"^You are working inside Orca, a multi-agent IDE\..*?===\s*TASK\s*===\s*", re.S)
ORCA_MAIL_FOOTER_RE = re.compile(r"\n*To answer an agent waiting on you,.*", re.S)
WAKE_ROUTINE_RE = re.compile(r"^Wake:\s*run the repo-captain wake routine\b", re.I)
DISPOSITION_WORDS = r"accepted|declined|deferred|already-fixed|superseded|reopened|closed"
DISPOSITION_BOLD_RE = re.compile(rf"\*\*({DISPOSITION_WORDS})([^*\n]{{0,60}})\*\*", re.I)
DISPOSITION_LABEL_RE = re.compile(
    rf"(?:^|[\s(\[-])[*_]*(?:disposition|status|outcome|decision)[*_]*\s*[:=-][*_]*\s*[`*_]*({DISPOSITION_WORDS})\b(?![A-Za-z0-9_-])([^.\n;`]{{0,60}})",
    re.I | re.M,
)
DISPOSITION_CODE_RE = re.compile(rf"`({DISPOSITION_WORDS})([^`\n]{{0,60}})`", re.I)
DISPOSITION_DELIM_RE = re.compile(
    rf"(?:^|[:;|—–\-\(\[,]\s*)({DISPOSITION_WORDS})\b(?![A-Za-z0-9_-])([^\n.;]{{0,60}})",
    re.I | re.M,
)
DECISION_ORDERED_RE = re.compile(r"^\d+[.)]\s+")
DECISION_LIST_PREFIX_RE = re.compile(r"^(?:[-*]|\d+[.)])\s+")
DECISION_SUBHEADING_RE = re.compile(r"^(#{3,6})\s+(.+)")
DECISION_FIELD_BULLET_RE = re.compile(
    r"^[-*]\s+(?:\*\*)?(?:date|run|run[_\s-]*timestamp|disposition|decision|status|outcome|"
    r"loop(?:\s+card)?(?:\s+id)?|card(?:\s+id)?|reason|rationale|notes?|evidence|owner|"
    r"repo(?:sitory)?|handoff|action|reopen(?:\s+bar|\s+condition)?|link|issue|pr|"
    r"covering\s+issue|context)(?:\*\*)?\s*:",
    re.I,
)
DECISION_HR_RE = re.compile(r"^[-*_]{3,}$")
DECISION_PREAMBLE_WORD_RE = re.compile(rf"\b(?:{DISPOSITION_WORDS}|approved|rejected)\b", re.I)
FENCE_LINE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
TABLE_SEP_CELL_RE = re.compile(r"^:?-{2,}:?$")
MAX_REPORT_UNREAD = 20
REPORT_UNREAD_KEYWORDS = ("unread", "carry-forward", "carried forward", "outstanding")
ASSISTANT_FRICTION_CLIP = 230
ASSISTANT_OUTCOME_CLIP = 150
REQUEST_CLIP = 90
# A closing message names unfinished work at its end, so more of the end is kept than of the opening.
CLOSING_HEAD_CLIP = 60
CLOSING_TAIL_CLIP = 140
AGY_NO_TRANSCRIPT_REASON = "no_jsonl_transcript_file"
AGY_STEP_TYPES = frozenset({"SYSTEM_MESSAGE", "USER_INPUT", "PLANNER_RESPONSE", "GENERIC"})
ASSISTANT_AUTH_OR_API_ERR_RE = re.compile(
    r"(?:OAuth token has expired|authentication_error|API Error:\s*40[13]|"
    r"Please run /login|Invalid API key|Failed to authenticate)",
    re.I,
)
FRICTION_RE = re.compile(
    r"\b(?:flak(?:e|y|ed|ing)|re-?run(?:s|ning)?|timeout(?:s)?|timed out|"
    r"stall(?:ed|ing|s)?|wake[- ]?loop|died|killed|sigterm|sigkill|"
    r"exit(?:\s+code)?\s*[1-9]\d*|workaround|oauth|401|403|429|50[023]|"
    r"quota|rate[- ]limit|env\.local|placeholder|bootstrap|"
    r"reverted|fixup|hotfix|held on|orphan(?:ed)?|purged|suppressed|"
    r"poll(?:ing|ed)?|hung|segfault|enospc|eaddrinuse|occupied|"
    r"unauthorized|unauthenticated|no progress|stopped without reporting|"
    r"systemd|disallowed|pre-commit|pre-push|2000\s*char|include_evidence|"
    r"db reset|reset(?:ting)? (?:the )?(?:slot|db)|reformatted|sha-?256)\b",
    re.I,
)
SIG_PREFIX_RE = re.compile(r"^\[[^\]]+\]\s*")
SIG_HEX_RE = re.compile(r"\b[0-9a-f]{7,}\b", re.I)
SIG_TS_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z?\b")
ERROR_LINE_RE = re.compile(
    r"(?:FAIL\b|ERROR\b|Error:|AssertionError|Timeout|exceeded|hook|rejected|"
    r"pre-push|pre-commit|disallowed|unauthorized|401|403|429|50[023]|"
    r"exit(?:ed)?(?:\s+with)?\s+code\s+[1-9]|\.(?:spec|test)\.[a-z]+)",
    re.I,
)
STATIC_INJECTION_PREFIXES = (
    "# AGENTS.md instructions for ",
    "<environment_context>",
    "<permissions instructions>",
    "<collaboration_mode>",
    "<skills_instructions>",
    "Base directory for this skill:",
)
SELF_OR_RETRO_MARKERS = (
    "Review AI sessions across the configured hosts and repositories",
    "You are reading a batch of a coding agent's session transcripts",
    "Sessions audit paired-host worker",
    "Paired-Host Sessions Audit",
    "Look back over an agent session in this repo",
)
SELF_OR_RETRO_MARKERS_LOWER = tuple(m.lower() for m in SELF_OR_RETRO_MARKERS)
PAIRED_AUDIT_HEADER_RE = re.compile(
    r"(?:\A(?:\[orca-worker(?:\s+[^\]]+)?\]\s*)*(?:#+\s*)?|\n[ \t]*#+\s+)"
    r"(?:"
    r"sessions[- ]audit(?:\s+(?:run\s+#?\d+|20\d{2}-\d{2}-\d{2}|\([^)\n]{1,40}\)))*"
    r"(?:\s*[:—–-]\s*|\s+)paired(?:[- ]host)?\s+worker"
    r"|paired[- ]host(?:\s+worker)?(?:\s*[:—–-]\s*|\s+)sessions[- ]audit"
    r")\b"
    r"|\A(?:\[orca-worker(?:\s+[^\]]+)?\]\s*)*"
    r"you\s+are\s+(?:the\s+)?(?:read[- ]only\s+)?paired(?:[- ]host)?\s+worker\s+for\s+sessions[- ]audit\b",
    re.I,
)
# A fenced block quotes a brief instead of opening a task. The clipped head can cut off its closing fence.
FENCED_BLOCK_RE = re.compile(
    r"^[ \t]*(?:\[orca-worker(?:\s+[^\]]+)?\]\s*)*(`{3,}|~{3,}).*?(?:^[ \t]*\1[`~]*[ \t]*$|\Z)", re.M | re.S
)
EXCLUSION_HEAD_CHARS = 1200
# Tags that Herdr and Claude Code put in front of a delivered message.
DELIVERY_TAGS_RE = re.compile(r"\A(?:\s*<(?:hc|pasted_content)\b[^>]*>)+\s*")
# Eval markers include a plain tool name, so they count only near the start of a prompt.
EVAL_HEAD_CHARS = 190
EVAL_MARKERS = ("You are grading a skill evaluation", "promptfoo", "SKILL_EVAL_HARNESS")
# Where each JSONL harness keeps sessions below an account root. Nothing else under a root is a transcript.
SessionSubdirs = Mapping[str, tuple[tuple[str, ...], ...]]
HARNESS_SESSION_SUBDIRS: SessionSubdirs = {
    "claude": (("projects",), (".claude", "projects")),
    "codex": (("sessions",),),
    "cursor": (("projects",),),
    "pi": (("agent", "sessions"), ("sessions",)),
    "omp": (("agent", "sessions"), ("sessions",)),
    "grok": (("sessions",),),
}
# A card's answer can also be in a session that Codex has since archived.
CARD_SEARCH_SUBDIRS = {**HARNESS_SESSION_SUBDIRS, "codex": (("sessions",), ("archived_sessions",))}
GROK_NON_SESSION_STEMS = frozenset({"prompt_history", "rewind_points", "events", "updates"})
GROK_TRANSCRIPT_STEM = "chat_history"
# Grok opens a tool result with its exit status or an error label. Anchoring to the
# start keeps file contents that only mention an exit code from counting as errors.
GROK_RESULT_EXIT_RE = re.compile(r"\s*(?:exit:|Exit code:|Process exited with code)\s*(-?\d+)")
GROK_RESULT_ERROR_RE = re.compile(r"\s*(?:Error|ERROR):")
# The tool's name, alone or behind a server prefix such as `mcp__impeccable__`.
LOOP_ANSWER_TOOL_RE = re.compile(r"(?:[\w:./-]*[._:/])?loop[._]answer")
# Tools that run an MCP tool for the agent take its name and its arguments under one of these keys.
WRAPPED_TOOL_NAME_KEYS = ("ToolName", "toolName", "tool_name", "tool")
WRAPPED_ARGUMENT_KEYS = ("Arguments", "arguments", "tool_input", "args")
LOOP_ITEMS_RE = re.compile(r'\{\s*"items"\s*:')
# A call can wait 25 seconds and still return a card posted meanwhile. The rest allows for clock differences.
LOOP_WAIT_ALLOWANCE = timedelta(seconds=60)
# How harnesses point to a tool result too large to keep in the transcript.
SAVED_RESULT_RE = re.compile(r"\b(?:saved to:?|in a file at)\s+((?:file://)?/[^\n<>\"]+)")
SAVED_RESULT_SIZE_RE = re.compile(r"\s*\([\d.,]+ ?[KMG]?B\)\Z", re.I)
MAX_SAVED_RESULT_BYTES = 32 * 1024 * 1024
LOOP_WAKE_PREFIX = "Impeccable Loop: "
# Every row that calls loop.answer or carries a wake contains one of these.
LOOP_ROW_MARKERS = (b"loop_answer", b"loop.answer", LOOP_WAKE_PREFIX.encode())
LOOP_WAKE_ANSWERED_RE = re.compile(rf"\bis answered \(id ({UUID_RE.pattern})\)", re.I)
# The Linux listener sends one text for answers and thread replies alike.
LOOP_WAKE_LISTENER_RE = re.compile(rf"(?:your )?card ({UUID_RE.pattern}) (?:was answered|has an answer)\b", re.I)
MAX_INCOMPLETE_REASONS = 20


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_utc_ms(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_timestamp(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        ts = float(value) / 1000.0 if float(value) > 1e12 else float(value)
        try:
            return datetime.fromtimestamp(ts, timezone.utc)
        except (OSError, OverflowError, ValueError):
            return None
    raw = str(value).strip()
    if not raw:
        return None
    if raw.isdigit():
        return parse_timestamp(int(raw))
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def clip(text: Any, cap: int) -> str:
    cleaned = " ".join(str(text or "").split())
    return cleaned if len(cleaned) <= cap else cleaned[:cap] + " ..."


def clip_middle(text: Any, head: int, tail: int) -> str:
    cleaned = " ".join(str(text or "").split())
    return cleaned if len(cleaned) <= head + tail + 5 else f"{cleaned[:head]} ... {cleaned[-tail:]}"


def _clip_exclusion_head(text: Any, cap: int = EXCLUSION_HEAD_CHARS) -> str:
    lines = [" ".join(ln.split()) for ln in str(text or "").splitlines()]
    cleaned = "\n".join(ln for ln in lines if ln)
    return cleaned if len(cleaned) <= cap else cleaned[:cap] + " ..."


def safe_real(path: Path | str) -> str:
    expanded = os.path.expanduser(str(path))
    try:
        return os.path.realpath(expanded)
    except OSError:
        return os.path.normpath(expanded)


def file_uri_to_path(uri: str) -> str:
    parsed = urlparse(uri)
    if os.name != "nt":
        return unquote(parsed.path)
    host = parsed.netloc if parsed.netloc not in ("", "localhost") else ""
    return url2pathname(f"//{host}{parsed.path}" if host else parsed.path)


def shorten_path_tokens(text: str) -> str:
    def _repl(m: re.Match[str]) -> str:
        parts = [p for p in m.group(0).split("/") if p]
        return m.group(0) if len(parts) <= 2 else ".../" + "/".join(parts[-2:])

    return re.sub(r"(?:/[A-Za-z0-9_.@-]+){3,}", _repl, text)


def extract_error_excerpt(text: Any, cap: int = 165) -> str:
    matched: list[str] = []
    fallback: list[str] = []
    for raw in reversed(str(text or "").splitlines()):
        if AGY_STAMP_RE.match(raw) or not (s := raw.strip()):
            continue
        if len(fallback) < 2:
            fallback.append(s)
        if ERROR_LINE_RE.search(s):
            matched.append(s)
            if len(matched) == 2:
                break
    chosen = matched or fallback
    return clip(" | ".join(reversed(chosen)), cap) if chosen else ""


def is_static_harness_injection(text: str) -> bool:
    s = text.lstrip()
    return any(s.startswith(p) for p in STATIC_INJECTION_PREFIXES)


def clean_user_message(text: str) -> str:
    body = text.strip()
    if body.startswith("You are working inside Orca, a multi-agent IDE."):
        task_m = re.search(r"Your task ID is:\s*(\S+)", body)
        stripped = ORCA_PREAMBLE_RE.sub("", body, count=1).strip()
        if stripped != body:
            body = (f"[orca-worker {task_m.group(1)}] " if task_m else "[orca-worker] ") + stripped
    if body.startswith("──── From:") or "Subject:" in body[:240]:
        body = ORCA_MAIL_FOOTER_RE.sub("", body).strip()
        subj_m = re.search(r"Subject:\s*([^\n]+)", body)
        if subj_m:
            from_m = re.search(r"From:\s*([^\n(]+)", body)
            sender = clip(from_m.group(1), 28) if from_m else "agent"
            body = f"[mail {sender}] {clip(subj_m.group(1), 90)} — {clip(body[subj_m.end():].strip(), 170)}"
    return body


KNOWN_OUT_ENTRIES = frozenset(
    {"decisions-index.json", "history-brief.json", "inventory.json", "batches", "miners", "paired-result.txt"}
)


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _fail_json(message: str) -> int:
    print(json.dumps({"error": message}))
    return 1


def _next_line_is_table_sep(lines: list[str], idx: int) -> bool:
    if idx + 1 >= len(lines):
        return False
    nxt_cells = _split_table_row(lines[idx + 1].strip())
    return nxt_cells is not None and _is_table_separator(nxt_cells)


def _open_private_out_dir(raw_path: str | Path) -> tuple[Path, int]:
    p = Path(raw_path).expanduser()
    if not p.is_absolute():
        p = Path.cwd() / p
    created = False
    try:
        os.mkdir(p, 0o700)
        created = True
    except FileExistsError:
        pass
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    dir_fd = os.open(p, flags)
    try:
        st = os.fstat(dir_fd)
        if not stat.S_ISDIR(st.st_mode):
            raise OSError(f"output path is not a directory: {p}")
        if not created:
            if hasattr(os, "geteuid") and st.st_uid != os.geteuid():
                raise ValueError(f"refusing output directory owned by another user: {p}")
            if stat.S_IMODE(st.st_mode) & 0o077:
                entries = set(os.listdir(dir_fd))
                if entries - KNOWN_OUT_ENTRIES:
                    raise ValueError(f"refusing to chmod unrelated non-empty directory: {p}")
                os.fchmod(dir_fd, 0o700)
        else:
            os.fchmod(dir_fd, 0o700)
    except BaseException:
        os.close(dir_fd)
        raise
    return p.resolve(), dir_fd


def _open_private_subdir(parent_fd: int, name: str) -> int:
    if "/" in name or "\\" in name or name in ("", ".", ".."):
        raise ValueError(f"invalid output subdirectory name: {name!r}")
    try:
        os.mkdir(name, 0o700, dir_fd=parent_fd)
    except FileExistsError:
        pass
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    sub_fd = os.open(name, flags, dir_fd=parent_fd)
    try:
        st = os.fstat(sub_fd)
        if not stat.S_ISDIR(st.st_mode):
            raise OSError(f"output subdirectory is not a directory: {name}")
        os.fchmod(sub_fd, 0o700)
    except BaseException:
        os.close(sub_fd)
        raise
    return sub_fd


def _write_private_bytes(dir_fd: int, filename: str, data: bytes) -> None:
    if "/" in filename or "\\" in filename or filename in ("", ".", ".."):
        raise ValueError(f"invalid output filename: {filename!r}")
    flags = os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(filename, flags, 0o600, dir_fd=dir_fd)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise OSError(f"refusing non-regular output file: {filename}")
        if st.st_nlink > 1:
            raise OSError(f"refusing hard-linked output file: {filename}")
        os.fchmod(fd, 0o600)
        os.ftruncate(fd, 0)

        view = memoryview(data)
        written = 0
        while written < len(view):
            n = os.write(fd, view[written:])
            if n <= 0:
                raise OSError(f"short write to output file: {filename}")
            written += n
    finally:
        os.close(fd)


def _write_private_text(dir_fd: int, filename: str, text: str) -> None:
    _write_private_bytes(dir_fd, filename, text.encode("utf-8"))


def _query_sqlite_ro(real_db: Path, reader: Callable[[sqlite3.Connection], _T], extra_params: str = "") -> _T:
    con = sqlite3.connect(f"{real_db.as_uri()}?mode=ro{extra_params}", uri=True, timeout=SQLITE_BUSY_TIMEOUT_S)
    try:
        con.execute("PRAGMA query_only = ON")
        con.execute("BEGIN")  # one transaction, so every query in reader sees the same commit
        return reader(con)
    finally:
        con.close()


def _with_sqlite_ro(db_path: Path, reader: Callable[[sqlite3.Connection], _T]) -> _T:
    """Return reader(connection) from db_path in place, never copying it.

    A closed database gains no files. If the last writer of a live one closes just as it is opened or read,
    SQLite may leave -wal and -shm beside it until the next writer closes.

    reader may run twice, so it must not change outside state. Raises sqlite3.Error or OSError when
    the database is locked, corrupt, unreadable, changed mid-read, or has only one of its two WAL sidecars.
    """
    real_db = db_path.resolve()
    with real_db.open("rb") as fh:
        header = fh.read(20)
    if header[:16] != b"SQLite format 3\x00" or header[18:] != b"\x02\x02":
        return _query_sqlite_ro(real_db, reader)  # not in WAL mode, so there are no sidecars to protect

    def count_sidecars() -> int:
        return sum(os.path.lexists(f"{real_db}{suffix}") for suffix in ("-wal", "-shm"))

    def file_stamp() -> tuple[int, int, int, int]:
        st = real_db.stat()
        return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns

    before = file_stamp()
    sidecars = count_sidecars()
    if sidecars == 0:
        # A plain mode=ro open would create both sidecars and leave them behind. immutable=1 does not,
        # but it ignores locks and the WAL, so its answer counts only if no writer ran meanwhile. A
        # writer still open has sidecars; one that already closed has changed the file.
        try:
            result = _query_sqlite_ro(real_db, reader, "&immutable=1")
        except sqlite3.DatabaseError:
            if (sidecars := count_sidecars()) == 0 and file_stamp() == before:
                raise
        else:
            if (sidecars := count_sidecars()) == 0 and file_stamp() == before:
                return result
        if sidecars == 0:
            raise sqlite3.OperationalError("database changed while it was being read")
    if sidecars == 1:
        # mode=ro would create the missing file, and immutable=1 would silently skip rows in the WAL.
        raise sqlite3.OperationalError("incomplete WAL: only one of -wal and -shm exists")
    return _query_sqlite_ro(real_db, reader)


def _split_table_row(line: str) -> list[str] | None:
    s = line.strip()
    if "|" not in s:
        return None
    inner = s.removeprefix("|").removesuffix("|")
    cells = [c.strip() for c in inner.split("|")]
    return cells if len(cells) >= 2 else None


def _is_table_separator(cells: list[str]) -> bool:
    return bool(cells) and all(TABLE_SEP_CELL_RE.fullmatch(c.replace(" ", "")) for c in cells if c) and any(
        "-" in c for c in cells
    )


def _match_disposition(text: str, *, allow_delim: bool = True) -> tuple[str, str] | None:
    patterns = (DISPOSITION_LABEL_RE, DISPOSITION_BOLD_RE, DISPOSITION_CODE_RE)
    if allow_delim:
        patterns = (*patterns, DISPOSITION_DELIM_RE)
    for rx in patterns:
        m = rx.search(text)
        if m:
            disp = m.group(1).lower()
            detail = clip((m.group(1) + m.group(2)).strip(), 80)
            return disp, detail
    return None


def _pick_table_title_cell(cells: list[str]) -> tuple[int, str]:
    for idx, raw in enumerate(cells):
        c = raw.strip().strip("*_` ")
        if not c or c.isdigit():
            continue
        if DATE_PREFIX_RE.fullmatch(c) or RUN_FILE_TS_RE.fullmatch(c) or UUID_RE.fullmatch(c):
            continue
        if re.fullmatch(rf"(?:{DISPOSITION_WORDS})", c, re.I):
            continue
        return idx, c
    for idx, raw in enumerate(cells):
        c = raw.strip().strip("*_` ")
        if c:
            return idx, c
    return 0, ""


def _iter_markdown_body_lines(lines: list[str]) -> Iterator[tuple[int, str, str, bool, str]]:
    in_fence = False
    in_comment = False
    for idx, line in enumerate(lines):
        s = line.strip()
        if in_comment:
            if "-->" in s:
                in_comment = False
            continue
        if not s:
            yield idx, line, s, in_fence, "blank"
            continue
        if not in_fence and s.startswith("<!--"):
            if "-->" not in s:
                in_comment = True
            continue
        if FENCE_LINE_RE.match(line):
            in_fence = not in_fence
            yield idx, line, s, in_fence, "fence"
            continue
        yield idx, line, s, in_fence, ("fenced" if in_fence else "line")


def parse_decisions_markdown_with_diagnostics(text: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    records: list[dict[str, Any]] = []
    unparsed_lines: list[str] = []
    heading = date_cur = run_cur = ""
    sub_date = sub_run = ""
    seen_section = False

    def append_record(
        rec_heading: str, rec_date: str, rec_run: str, title: str,
        disp_pair: tuple[str, str] | None, flat: str, summary: str, full_text: str,
    ) -> None:
        run_m, date_m = RUN_FILE_TS_RE.search(flat), DATE_PREFIX_RE.search(flat)
        records.append(
            {
                "date": date_m.group(1) if date_m else rec_date,
                "heading": rec_heading,
                "run_timestamp": run_m.group(1) if run_m else rec_run,
                "title": title,
                "disposition": disp_pair[0] if disp_pair else "recorded",
                "disposition_detail": disp_pair[1] if disp_pair else "",
                "loop_card_ids": sorted(set(UUID_RE.findall(flat))),
                "summary": summary,
                "text": full_text,
            }
        )

    def emit_record(
        raw_lines: list[str], *, rec_heading: str, rec_date: str, rec_run: str, explicit_title: str | None = None
    ) -> None:
        cleaned = [p.strip() for p in raw_lines if p.strip()]
        if not cleaned:
            return
        full_text, flat = "\n".join(cleaned), " ".join(cleaned)
        if explicit_title is not None:
            title = clip(explicit_title.strip().strip("*"), 140)
            body = "\n".join(cleaned[1:]).strip()
            disp_pair = (_match_disposition(body, allow_delim=True) if body else None) or _match_disposition(
                explicit_title, allow_delim=True
            )
            summary = clip(flat, 220)
        else:
            first_clean = DECISION_LIST_PREFIX_RE.sub("", cleaned[0])
            bold_m = re.match(r"^\*\*(.+?)\*\*", first_clean)
            if bold_m:
                title = clip(bold_m.group(1).strip(), 140)
                body = "\n".join([first_clean[bold_m.end() :].strip()] + cleaned[1:]).strip()
                disp_pair = _match_disposition(body, allow_delim=True) or _match_disposition(full_text, allow_delim=False)
            else:
                title = clip(first_clean, 140)
                sub_body = "\n".join(cleaned[1:]).strip()
                disp_pair = (_match_disposition(sub_body, allow_delim=True) if sub_body else None) or _match_disposition(
                    full_text, allow_delim=True
                )
            summary = clip(DECISION_LIST_PREFIX_RE.sub("", flat), 220)
        append_record(rec_heading, rec_date, rec_run, title, disp_pair, flat, summary, full_text)

    def emit_table_row(raw_line: str, cells: list[str], *, rec_heading: str, rec_date: str, rec_run: str) -> None:
        title_idx, title = _pick_table_title_cell(cells)
        flat = " | ".join(c.strip() for c in cells)
        other_cells = " | ".join(c.strip() for idx, c in enumerate(cells) if idx != title_idx)
        disp_pair = (_match_disposition(other_cells, allow_delim=True) if other_cells else None) or _match_disposition(
            flat, allow_delim=True
        )
        append_record(rec_heading, rec_date, rec_run, clip(title, 140), disp_pair, flat, clip(flat, 220), raw_line.strip())

    def parse_body_lines(
        body_lines: list[str],
        *,
        rec_heading: str,
        rec_date: str,
        rec_run: str,
        allow_preamble: bool,
    ) -> None:
        buf: list[str] = []
        pending_blank = False

        def flush_buf() -> None:
            nonlocal buf, pending_blank
            if buf:
                emit_record(buf, rec_heading=rec_heading, rec_date=rec_date, rec_run=rec_run)
                buf = []
            pending_blank = False

        for idx, line, s, in_fence, kind in _iter_markdown_body_lines(body_lines):
            if kind == "blank":
                if buf and not in_fence:
                    pending_blank = True
                continue
            if kind in ("fence", "fenced"):
                if buf:
                    buf.append(s)
                    pending_blank = False
                else:
                    unparsed_lines.append(clip(s, 140))
                continue
            if DECISION_HR_RE.match(s):
                flush_buf()
                continue
            indent = len(line) - len(line.lstrip(" \t"))
            cells = _split_table_row(s)
            if indent == 0 and cells is not None:
                flush_buf()
                if not _is_table_separator(cells) and not _next_line_is_table_sep(body_lines, idx):
                    emit_table_row(s, cells, rec_heading=rec_heading, rec_date=rec_date, rec_run=rec_run)
                continue
            if indent == 0 and (s.startswith(("- ", "* ")) or DECISION_ORDERED_RE.match(s)):
                flush_buf()
                buf = [s]
                pending_blank = False
                continue
            if buf:
                if indent > 0 or not pending_blank:
                    buf.append(s)
                    if indent > 0:
                        pending_blank = False
                    continue
                flush_buf()
            if (
                allow_preamble
                and not records
                and not UUID_RE.search(s)
                and not DATE_PREFIX_RE.search(s)
                and not RUN_FILE_TS_RE.search(s)
                and not DECISION_PREAMBLE_WORD_RE.search(s)
            ):
                continue
            unparsed_lines.append(clip(s, 140))
        flush_buf()

    def process_subheading(level: int, title_text: str, body_lines: list[str]) -> None:
        nonlocal sub_date, sub_run
        dm = DATE_PREFIX_RE.search(title_text)
        rm = RUN_FILE_TS_RE.search(title_text)
        eff_date = dm.group(1) if dm else (sub_date if level > 3 and sub_date else date_cur)
        eff_run = rm.group(1) if rm else (sub_run if level > 3 and sub_run else run_cur)
        eff_heading = f"{heading} / {title_text}".strip(" /") if heading else title_text

        table_data_rows = 0
        ordered_items = 0
        top_bullets: list[str] = []
        meaningful_lines: list[str] = []

        for idx, line, s, _in_fence, kind in _iter_markdown_body_lines(body_lines):
            if kind == "blank":
                continue
            if kind in ("fence", "fenced"):
                meaningful_lines.append(s)
                continue
            if DECISION_HR_RE.match(s):
                continue
            meaningful_lines.append(s)
            indent = len(line) - len(line.lstrip(" \t"))
            if indent != 0:
                continue
            cells = _split_table_row(s)
            if cells is not None:
                if not _is_table_separator(cells) and not _next_line_is_table_sep(body_lines, idx):
                    table_data_rows += 1
            elif DECISION_ORDERED_RE.match(s):
                ordered_items += 1
            elif s.startswith(("- ", "* ")):
                top_bullets.append(s)

        if not meaningful_lines:
            if UUID_RE.search(title_text) or _match_disposition(title_text, allow_delim=True):
                emit_record([title_text], rec_heading=heading, rec_date=eff_date, rec_run=eff_run, explicit_title=title_text)
            elif level == 3:
                if dm:
                    sub_date = dm.group(1)
                if rm:
                    sub_run = rm.group(1)
            return

        if table_data_rows > 0 or ordered_items > 0 or any(not DECISION_FIELD_BULLET_RE.match(b) for b in top_bullets):
            parse_body_lines(body_lines, rec_heading=eff_heading, rec_date=eff_date, rec_run=eff_run, allow_preamble=False)
            return

        emit_record(
            [title_text, *meaningful_lines],
            rec_heading=heading,
            rec_date=eff_date,
            rec_run=eff_run,
            explicit_title=title_text,
        )

    section_lines: list[str] = []
    pending_sub: tuple[int, str, list[str]] | None = None
    top_in_fence = False
    top_in_comment = False

    def append_line(line: str) -> None:
        if pending_sub is not None:
            pending_sub[2].append(line)
        else:
            section_lines.append(line)

    def flush_section() -> None:
        nonlocal section_lines, pending_sub
        if pending_sub is not None:
            lvl, title_t, b_lines = pending_sub
            pending_sub = None
            process_subheading(lvl, title_t, b_lines)
        if section_lines:
            parse_body_lines(
                section_lines,
                rec_heading=heading,
                rec_date=date_cur,
                rec_run=run_cur,
                allow_preamble=not seen_section,
            )
            section_lines = []

    for line in text.splitlines():
        s = line.strip()
        if top_in_comment:
            append_line(line)
            if "-->" in s:
                top_in_comment = False
            continue
        if not top_in_fence and s.startswith("<!--"):
            append_line(line)
            if "-->" not in s:
                top_in_comment = True
            continue
        if FENCE_LINE_RE.match(line):
            top_in_fence = not top_in_fence
            append_line(line)
            continue
        if not top_in_fence:
            if s.startswith("## "):
                flush_section()
                seen_section = True
                heading = s[3:].strip()
                dm = DATE_PREFIX_RE.search(heading)
                date_cur = dm.group(1) if dm else date_cur
                rm = RUN_FILE_TS_RE.search(heading)
                run_cur = rm.group(1) if rm else ""
                sub_date = sub_run = ""
                continue
            if s.startswith("# "):
                flush_section()
                sub_date = sub_run = ""
                continue
            sub_m = DECISION_SUBHEADING_RE.match(s)
            if sub_m:
                flush_section()
                seen_section = True
                pending_sub = (len(sub_m.group(1)), sub_m.group(2).strip(), [])
                continue
        append_line(line)
    flush_section()

    raw_uuids = set(UUID_RE.findall(text))
    parsed_uuids = {cid for rec in records for cid in rec["loop_card_ids"]}
    unparsed_uuids = sorted(raw_uuids - parsed_uuids)
    diag = {
        "unparsed_line_count": len(unparsed_lines),
        "unparsed_lines_sample": unparsed_lines[:10],
        "unparsed_uuid_count": len(unparsed_uuids),
        "needs_raw_decisions_read": bool(unparsed_lines or unparsed_uuids),
    }
    return records, diag


def parse_report_summary(path: Path) -> dict[str, Any]:
    raw_bytes = path.read_bytes()
    text = raw_bytes.decode("utf-8", errors="replace")
    lines = text.splitlines()
    m_name = re.match(r"(\d{4}-\d{2}-\d{2}-\d{6})-(.+)\.md$", path.name)
    host_windows: list[str] = []
    drift_checks: list[str] = []
    unread_lines: list[str] = []
    findings: list[str] = []

    section_kind = "header"
    in_dedicated_unread = False
    in_coverage = False
    in_choices = False

    for idx, raw_line in enumerate(lines):
        s = raw_line.strip()
        if not s:
            continue
        low = s.lower()
        if low.startswith("## "):
            in_dedicated_unread = any(k in low for k in REPORT_UNREAD_KEYWORDS)
            in_coverage = any(k in low for k in ("window", "coverage", "host"))
            in_choices = any(k in low for k in ("choice", "approval list", "recommendation"))
            if "drift" in low:
                section_kind = "drift"
            elif in_coverage:
                section_kind = "window"
            elif in_dedicated_unread:
                section_kind = "unread"
            else:
                section_kind = "other"
            continue
        if low.startswith("### "):
            if any(k in low for k in REPORT_UNREAD_KEYWORDS):
                in_dedicated_unread = True
            elif "drift" in low:
                section_kind = "drift"
                in_dedicated_unread = False
            else:
                in_dedicated_unread = False
            continue

        cells = _split_table_row(s)
        is_table_row = cells is not None and not _is_table_separator(cells)
        if is_table_row and _next_line_is_table_sep(lines, idx):
            continue
        is_bullet = s.startswith(("- ", "* "))

        if in_dedicated_unread:
            if (is_bullet or is_table_row) and not re.match(r"^[-*]\s+none\.?$", low):
                unread_lines.append(s)
            continue

        if in_coverage and (is_bullet or is_table_row) and any(k in low for k in (*REPORT_UNREAD_KEYWORDS, "purged")):
            unread_lines.append(s)
            continue

        if section_kind == "window":
            if (
                is_table_row
                or ISO_TS_RE.search(s)
                or (
                    (is_bullet or "window" in low)
                    and any(k in low for k in ("window", "complete", "partial", "offline", "skipped", "missed", "read", "utc"))
                )
            ):
                host_windows.append(clip(s, 180))
        elif section_kind == "drift":
            if is_bullet or is_table_row:
                drift_checks.append(clip(s, 180))

        if in_choices:
            m = re.match(r"^(?:\*\*\d+\.\s+|####\s+\d+\.\s+|\d+\.\s+\*\*)(.+)", s)
            if m:
                findings.append(clip(m.group(1).replace("**", ""), 110))

    unread_truncated = len(unread_lines) > MAX_REPORT_UNREAD
    needs_raw_report_read = (not host_windows) or (not drift_checks) or unread_truncated
    return {
        "file": path.name,
        "run_timestamp": m_name.group(1) if m_name else "",
        "host": m_name.group(2) if m_name else "",
        "title": clip(lines[0].lstrip("# ").strip() if lines else path.name, 110),
        "bytes": len(raw_bytes),
        "header_timestamps": ISO_TS_RE.findall(text[:6000])[:6],
        "host_windows": host_windows[:12],
        "drift_checks": drift_checks[:15],
        "unread_mentions": unread_lines[:MAX_REPORT_UNREAD],
        "unread_truncated": unread_truncated,
        "needs_raw_report_read": needs_raw_report_read,
        "finding_titles": findings[:15],
    }


def _compact_decision_entry(r: dict[str, Any]) -> dict[str, str]:
    return {
        "date": r["date"],
        "title": clip(r["title"], 90),
        "disposition": r["disposition_detail"] or r["disposition"],
        "run_ts": r["run_timestamp"],
    }


def cmd_history(args: argparse.Namespace) -> int:
    history_dir = Path(args.history_dir).expanduser().resolve()
    try:
        out_dir, out_fd = _open_private_out_dir(args.out)
    except (OSError, ValueError) as exc:
        return _fail_json(f"invalid --out directory: {exc}")

    try:
        slug_dir = history_dir / args.slug
        dec_p, runs_dir = slug_dir / "decisions.md", slug_dir / "runs"

        try:
            d_raw = dec_p.read_bytes()
        except FileNotFoundError:
            d_raw = None
        dec_bytes = len(d_raw) if d_raw is not None else 0
        decisions, dec_diag = (
            parse_decisions_markdown_with_diagnostics(d_raw.decode("utf-8", errors="replace"))
            if d_raw is not None
            else ([], {"unparsed_line_count": 0, "unparsed_lines_sample": [], "unparsed_uuid_count": 0, "needs_raw_decisions_read": False})
        )

        now = utc_now()
        now_iso = iso_utc(now)
        all_card_ids = sorted({cid for rec in decisions for cid in rec["loop_card_ids"]})
        cutoff = (now - timedelta(days=args.recent_days)).strftime("%Y-%m-%d")
        if args.max_brief_decisions > 0:
            recent_raw = [r for r in decisions if r["date"] and r["date"] >= cutoff]
            recent_entries = [_compact_decision_entry(r) for r in recent_raw[-args.max_brief_decisions :]]
        else:
            recent_entries = []

        guards_raw = [r for r in decisions if r["disposition"] in ("declined", "deferred")]
        reopen_guards_truncated = args.max_reopen_guards > 0 and len(guards_raw) > args.max_reopen_guards
        kept_guards = guards_raw[-args.max_reopen_guards :] if args.max_reopen_guards > 0 else guards_raw
        reopen_guard_entries = [_compact_decision_entry(r) for r in kept_guards]

        run_files = sorted(runs_dir.glob("*.md")) if runs_dir.is_dir() else []
        newest_reports = [parse_report_summary(p) for p in reversed(run_files[-args.recent_reports :])]

        index_path = out_dir / "decisions-index.json"
        _write_private_text(
            out_fd,
            "decisions-index.json",
            json.dumps(
                {
                    "generated_at_utc": now_iso,
                    "decisions_file": str(dec_p),
                    "decisions_bytes": dec_bytes,
                    "total_decisions": len(decisions),
                    "recorded_loop_card_ids": all_card_ids,
                    "needs_raw_decisions_read": dec_diag["needs_raw_decisions_read"],
                    "unparsed_line_count": dec_diag["unparsed_line_count"],
                    "unparsed_uuid_count": dec_diag["unparsed_uuid_count"],
                    "unparsed_lines_sample": dec_diag["unparsed_lines_sample"],
                    "records": decisions,
                },
                indent=2,
            ),
        )

        brief = {
            "generated_at_utc": now_iso,
            "default_24h_since_utc": iso_utc(now - timedelta(hours=24)),
            "decisions_summary": {
                "source_bytes": dec_bytes,
                "total_parsed": len(decisions),
                "by_disposition": dict(Counter(r["disposition"] for r in decisions)),
                "recorded_loop_card_id_count": len(all_card_ids),
                "full_index_path": str(index_path),
                "recent_entries": recent_entries,
                "reopen_guard_entries": reopen_guard_entries,
                "reopen_guards_truncated": reopen_guards_truncated,
                "needs_raw_decisions_read": dec_diag["needs_raw_decisions_read"],
                "unparsed_line_count": dec_diag["unparsed_line_count"],
                "unparsed_uuid_count": dec_diag["unparsed_uuid_count"],
            },
            "newest_reports": newest_reports,
            "total_report_count": len(run_files),
        }
        brief_path = out_dir / "history-brief.json"
        _write_private_text(out_fd, "history-brief.json", json.dumps(brief, indent=2))
        brief["brief_path"] = str(brief_path)
        print(json.dumps(brief, separators=(",", ":")))
        return 0
    except (OSError, ValueError) as exc:
        return _fail_json(str(exc))
    finally:
        os.close(out_fd)


def cmd_query_decisions(args: argparse.Namespace) -> int:
    index_path = Path(args.index).expanduser().resolve()
    try:
        data = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return _fail_json(f"index unreadable: {index_path} ({exc})")

    if args.check_card_ids:
        rec_set = {c.lower() for c in (data.get("recorded_loop_card_ids") or [])}
        wanted = [c.strip() for c in args.check_card_ids.split(",") if c.strip()]
        print(
            json.dumps(
                {
                    "checked": len(wanted),
                    "recorded": [c for c in wanted if c.lower() in rec_set],
                    "unrecorded": [c for c in wanted if c.lower() not in rec_set],
                },
                separators=(",", ":"),
            )
        )
        return 0

    q_low, card_low, disp_low = (args.query or "").lower(), (args.card_id or "").lower(), (args.disposition or "").lower()
    total_matches = 0
    bounded = args.limit > 0
    window: deque[dict[str, Any]] = deque(maxlen=args.limit if bounded else None)
    for r in data.get("records") or []:
        if card_low and not any(c.lower() == card_low for c in r.get("loop_card_ids", [])):
            continue
        if disp_low and r.get("disposition", "").lower() != disp_low:
            continue
        if q_low:
            haystack = " ".join(
                f"{r.get('title', '')} {r.get('text') or r.get('summary', '')} {r.get('heading', '')}".split()
            ).lower()
            if q_low not in haystack:
                continue
        total_matches += 1
        window.append(r)
    shown = list(window)
    print(json.dumps({"total_matches": total_matches, "shown": len(shown), "matches": shown}, separators=(",", ":")))
    return 0


def _list_dir(path: Path, errors: dict[str, OSError]) -> list[str]:
    """Sorted names in path, or none when it is missing. A folder that cannot be read goes in errors."""
    try:
        return sorted(os.listdir(path))
    except (FileNotFoundError, NotADirectoryError):
        return []
    except OSError as exc:
        errors.setdefault(safe_real(path), exc)
        return []


def _is_dir(path: Path) -> bool:
    """False when path is missing. Raises OSError when it cannot be checked."""
    try:
        return stat.S_ISDIR(os.stat(path).st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return False


def _unique_dirs(paths: Iterable[Path], errors: dict[str, OSError] | None = None) -> list[Path]:
    """Existing directories, one per real path. Paths that cannot be checked go in errors, or raise without it."""
    by_real: dict[str, Path] = {}
    for p in paths:
        try:
            if _is_dir(p):
                by_real.setdefault(safe_real(p), p)
        except OSError as exc:
            if errors is None:
                raise
            errors.setdefault(safe_real(p), exc)
    return list(by_real.values())


def _expand_account_root(
    harness: str, root: Path, errors: dict[str, OSError], subdirs: SessionSubdirs = HARNESS_SESSION_SUBDIRS
) -> list[Path]:
    """The harness's session folders under root, never root itself. Errors are keyed by the folder that blocked."""
    found: list[Path] = []
    for rel in subdirs[harness]:
        cur = root
        try:
            for part in rel:
                cur = cur / part
                if not _is_dir(cur):
                    break
            else:
                found.append(cur)
        except OSError as exc:
            blocked = cur.parent if isinstance(exc, PermissionError) else cur
            errors.setdefault(safe_real(blocked), exc)
    return found


def _is_account_root(root: Path, home: Path) -> bool:
    """False for the home directory and a filesystem root, whose projects or sessions folders are not a harness's."""
    real = safe_real(root)
    return real != safe_real(home) and real != os.path.dirname(real)


def _orca_data_dirs(home: Path) -> list[Path]:
    """Orca's Linux and macOS data directories. Both are checked on every host."""
    return _unique_dirs((home / ".config" / "orca", home / "Library" / "Application Support" / "orca"))


def default_harness_stores(
    home: Path,
    discovery_errors: defaultdict[str, dict[str, OSError]] | None = None,
    subdirs: SessionSubdirs = HARNESS_SESSION_SUBDIRS,
) -> dict[str, list[Path]]:
    errors = defaultdict(dict) if discovery_errors is None else discovery_errors
    stores: dict[str, list[Path]] = {h: [] for h in ("claude", "codex", "antigravity", "cursor", "pi", "omp", "grok")}
    for h, rel in (
        ("claude", (".claude", "projects")),
        *(("codex", (".codex", *rel)) for rel in subdirs["codex"]),
        ("antigravity", (".gemini", "antigravity-cli")),
        ("antigravity", (".gemini", "antigravity")),
        ("cursor", (".cursor", "projects")),
        ("pi", (".pi", "agent", "sessions")),
        ("omp", (".omp", "agent", "sessions")),
        ("grok", (".grok", "sessions")),
    ):
        stores[h].append(home.joinpath(*rel))
    for orca in _orca_data_dirs(home):
        codex_home = orca / "codex-runtime-home"
        for root in (codex_home / "home", codex_home):
            stores["codex"] += _expand_account_root("codex", root, errors["codex"], subdirs)
        for prof in _list_dir(orca / "claude-profiles", errors["claude"]):
            stores["claude"] += _expand_account_root("claude", orca / "claude-profiles" / prof / "home", errors["claude"], subdirs)
        for name in _list_dir(orca / "agy-sessions", errors["antigravity"]):
            child = orca / "agy-sessions" / name
            if {"conversation_summaries.db", "brain"} & set(_list_dir(child, errors["antigravity"])):
                stores["antigravity"].append(child)
    for h in HARNESS_SESSION_SUBDIRS:
        accounts = home / ".accounts" / h
        for name in _list_dir(accounts, errors[h]):
            if not name.startswith(".") and _is_account_root(accounts / name, home):
                stores[h] += _expand_account_root(h, accounts / name, errors[h], subdirs)
    return _unique_stores(stores, errors)


def _unique_stores(
    stores: dict[str, list[Path]], errors: defaultdict[str, dict[str, OSError]]
) -> dict[str, list[Path]]:
    return {h: _unique_dirs(dirs, errors[h]) for h, dirs in stores.items()}


def detect_exclusion_reason(
    session_id: str, first_user_text: str, exclude_ids: set[str], exclude_paths: set[str], file_real: str
) -> str | None:
    if session_id in exclude_ids or file_real in exclude_paths:
        return "excluded_self_or_worker"
    delivered = DELIVERY_TAGS_RE.sub("", first_user_text or "")
    head = ORCA_PREAMBLE_RE.sub("", delivered.lstrip(), count=1)[:EXCLUSION_HEAD_CHARS]
    head_norm = " ".join(head.split())
    unquoted = FENCED_BLOCK_RE.sub("", head)
    unquoted_lower = " ".join(unquoted.split()).lower()
    if any(m in unquoted_lower for m in SELF_OR_RETRO_MARKERS_LOWER) or PAIRED_AUDIT_HEADER_RE.search(unquoted):
        return "excluded_audit_or_miner"
    if any(m in head_norm[:EVAL_HEAD_CHARS] for m in EVAL_MARKERS):
        return "excluded_synthetic_eval"
    return None


def _flush_tools(pending: list[str], events: list[tuple[str, str, bool]]) -> None:
    if len(pending) >= 20:
        counts = Counter(n for n in pending if n != "update_steps")
        if counts:
            parts = [f"{c}x {n}" if c > 1 else n for n, c in counts.most_common(5)]
            events.append(("tools", f"[tools {sum(counts.values())}] " + ", ".join(parts), True))
    pending.clear()


def _clip_assistant(text: str) -> tuple[str, bool]:
    is_fric = bool(FRICTION_RE.search(text))
    cap = ASSISTANT_FRICTION_CLIP if is_fric else ASSISTANT_OUTCOME_CLIP
    return clip(text, cap), is_fric


def _format_agy_exit_error(content: str, cap: int) -> str | None:
    m = AGY_EXIT_RE.search(content)
    if m and m.group(1) != "0":
        tail = content[m.end() :].partition("Command output:")[2]
        return f"exit {m.group(1)}: {extract_error_excerpt(tail, cap)}"
    return None


def _normalize_sig(line: str) -> str:
    sig = SIG_PREFIX_RE.sub("", line)
    sig = SIG_HEX_RE.sub("<id>", sig)
    return SIG_TS_RE.sub("<ts>", sig)[:110]


def _truncate_mega_session(lines: list[str], max_chars: int) -> str:
    h_buf: list[str] = []
    t_buf: list[str] = []
    f_buf: list[str] = []
    h_len = t_len = f_len = 0
    third = max_chars // 3
    for ln in lines:
        if h_len + len(ln) + 1 > third:
            break
        h_buf.append(ln)
        h_len += len(ln) + 1
    for ln in reversed(lines[len(h_buf) :]):
        if t_len + len(ln) + 1 > third:
            break
        t_buf.append(ln)
        t_len += len(ln) + 1
    t_buf.reverse()
    mid = lines[len(h_buf) : len(lines) - len(t_buf)]
    for ln in mid:
        if "[FAILED" in ln and f_len + len(ln) + 1 <= max_chars - 2 * third:
            f_buf.append(ln)
            f_len += len(ln) + 1
    marker = f"[... condensed {len(mid) - len(f_buf)} middle lines; keeping {len(f_buf)} middle failures ...]"
    return "\n".join(h_buf + [marker] + f_buf + t_buf)


def distill_events(
    events: list[tuple[str, str, bool]], pre_window: int, since_dt: datetime, max_chars: int = 24000
) -> tuple[str, int]:
    if not events:
        return (f"[omitted {pre_window} pre-window steps before {iso_utc(since_dt)}]" if pre_window else ""), 0

    n = len(events)
    keep = [False] * n
    last_asst = -1
    friction_hits = 0
    for i, (kind, _ln, is_sig) in enumerate(events):
        if kind == "user":
            keep[i] = True
        elif kind == "assistant":
            last_asst = i
            if is_sig:
                friction_hits += 1
                keep[i] = True
        elif kind == "failed":
            friction_hits += 1
            keep[i] = True
            if i + 1 < n and events[i + 1][0] in ("assistant", "user"):
                keep[i + 1] = True
        elif is_sig:
            friction_hits += 1
            keep[i] = True
    if last_asst >= 0:
        keep[last_asst] = True

    clean_wakes = sum(1 for i, (k, _, _) in enumerate(events) if k == "wake" and not keep[i])
    kept = [ln for i, (_, ln, _) in enumerate(events) if keep[i]]

    stripped_kept = [SIG_PREFIX_RE.sub("", ln) for ln in kept]
    consec: list[str] = []
    i = 0
    while i < len(kept):
        sig = stripped_kept[i]
        j = i + 1
        while j < len(kept) and stripped_kept[j] == sig:
            j += 1
        consec.extend(kept[i:j] if j - i <= 2 else [f"{kept[i]}  [repeated {j - i}x consecutively]"])
        i = j

    normed = [(_normalize_sig(ln), ln) for ln in consec]
    totals = Counter(ns for ns, _ in normed)
    seen: Counter[str] = Counter()
    deduped: list[str] = []
    for ns, ln in normed:
        seen[ns] += 1
        if totals[ns] <= 4 or seen[ns] <= 2:
            deduped.append(ln)
        elif seen[ns] == totals[ns]:
            deduped.append(f"{ln}  [pattern occurred {totals[ns]}x total in window]")

    notes = ([f"[omitted {pre_window} pre-window steps before {iso_utc(since_dt)}]"] if pre_window else []) + (
        [f"[collapsed {clean_wakes} clean wake-routine ticks]"] if clean_wakes else []
    )
    final = notes + deduped
    text = "\n".join(final)
    if len(text) <= max_chars:
        return text, friction_hits
    return _truncate_mega_session(final, max_chars), friction_hits


def _lookup_agy_full_steps(full_path: Path, wanted: set[int]) -> dict[int, dict[str, Any]]:
    found: dict[int, dict[str, Any]] = {}
    if not wanted:
        return found
    wanted_re = re.compile(r'"step_index"\s*:\s*(?:' + "|".join(str(i) for i in sorted(wanted)) + r")(?!\d)")
    try:
        fh = full_path.open("r", encoding="utf-8", errors="replace")
    except OSError:
        return found
    with fh:
        for raw in fh:
            if not raw.strip():
                continue
            if "\\u" not in raw and not wanted_re.search(raw):
                continue
            try:
                step = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(step, dict):
                continue
            idx = step.get("step_index")
            if not isinstance(idx, int) or isinstance(idx, bool) or idx not in wanted:
                continue
            found[idx] = step
            if len(found) == len(wanted):
                break
    return found


def _lookup_agy_full_errors(full_path: Path, wanted: set[int]) -> dict[int, str]:
    found: dict[int, str] = {}
    for idx, step in _lookup_agy_full_steps(full_path, wanted).items():
        content = str(step.get("error") or step.get("content") or "")
        found[idx] = _format_agy_exit_error(content, 200) or extract_error_excerpt(content, 200)
    return found


def _iter_jsonl_dicts(path: Path) -> Iterator[dict[str, Any]]:
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            if not raw.strip():
                continue
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                yield obj


class _WindowedExtractState:
    __slots__ = (
        "pre_win", "in_win", "error_count", "user_steps", "assistant_steps",
        "total_lines", "parsed_records", "malformed_lines",
        "timed_total", "timed_in_win", "untimed_steps", "events", "error_sigs", "tool_counts", "pending", "closing",
    )

    def __init__(self) -> None:
        self.pre_win = self.in_win = self.error_count = self.user_steps = self.assistant_steps = 0
        self.total_lines = self.parsed_records = self.malformed_lines = 0
        self.timed_total = self.timed_in_win = self.untimed_steps = 0
        self.events: list[tuple[str, str, bool]] = []
        self.error_sigs: Counter[str] = Counter()
        self.tool_counts: Counter[str] = Counter()
        self.pending: list[str] = []
        self.closing = ""

    def iter_records(self, transcript_path: Path) -> Iterator[dict[str, Any]]:
        with transcript_path.open("r", encoding="utf-8", errors="replace") as fh:
            for raw in fh:
                if not raw.strip():
                    continue
                self.total_lines += 1
                try:
                    obj = json.loads(raw)
                except json.JSONDecodeError:
                    self.malformed_lines += 1
                    continue
                if not isinstance(obj, dict):
                    self.malformed_lines += 1
                    continue
                self.parsed_records += 1
                yield obj

    def accept_timestamp(self, ts: datetime | None, since_dt: datetime, until_dt: datetime, allow_untimed: bool) -> bool:
        if ts is None:
            if not allow_untimed:
                return False
            self.untimed_steps += 1
        else:
            self.timed_total += 1
            if ts < since_dt:
                self.pre_win += 1
                return False
            if ts > until_dt:
                return False
            self.timed_in_win += 1
        self.in_win += 1
        return True

    def flush_tools(self) -> None:
        _flush_tools(self.pending, self.events)

    def add_tool(self, name: str) -> None:
        self.tool_counts[name] += 1
        self.pending.append(name)

    def add_user(self, prefix: str, body: str) -> None:
        self.flush_tools()
        self.user_steps += 1
        kind = "wake" if WAKE_ROUTINE_RE.match(body) else "user"
        self.events.append((kind, f"{prefix} {clip(body, 90 if kind == 'wake' else 220)}", kind == "user"))

    def add_assistant(self, prefix: str, raw_text: str) -> None:
        txt = raw_text.strip()
        if txt:
            self.flush_tools()
            self.assistant_steps += 1
            self.closing = txt
            clipped, is_fric = _clip_assistant(txt)
            self.events.append(("assistant", f"{prefix} {clipped}", is_fric))

    def record_error(self, prefix: str, detail: str) -> int:
        self.flush_tools()
        sig = clip(detail, 160)
        self.error_count += 1
        ev_idx = len(self.events)
        self.events.append(("failed", f"{prefix} {sig}", True))
        self.error_sigs[sig[:90]] += 1
        return ev_idx

    def flush_and_prune(self) -> bool:
        self.flush_tools()
        if self.timed_total > 0 and self.timed_in_win == 0:
            self.in_win = 0
            self.error_count = 0
            self.user_steps = 0
            self.assistant_steps = 0
            self.events = []
            self.closing = ""
            self.error_sigs.clear()
            self.tool_counts.clear()
            return True
        return False

    def build_result(self, since_dt: datetime, extras: dict[str, Any]) -> dict[str, Any]:
        skel, friction_hits = distill_events(self.events, self.pre_win, since_dt)
        time_cov = (
            "event_timestamps"
            if self.timed_in_win > 0
            else ("file_mtime_only" if self.untimed_steps > 0 and self.in_win > 0 else "none")
        )
        unanswered = (
            self.in_win > 0
            and self.user_steps > 0
            and self.assistant_steps == 0
            and not self.tool_counts
            and self.error_count == 0
        )
        return {
            **extras,
            "closing_preview": clip_middle(self.closing, CLOSING_HEAD_CLIP, CLOSING_TAIL_CLIP),
            "total_lines": self.total_lines,
            "parsed_records": self.parsed_records,
            "malformed_lines": self.malformed_lines,
            "timed_total": self.timed_total,
            "timed_in_window_steps": self.timed_in_win,
            "untimed_steps": self.untimed_steps,
            "time_coverage": time_cov,
            "pre_window_steps": self.pre_win,
            "in_window_steps": self.in_win,
            "error_count": self.error_count,
            "unanswered_user_input": unanswered,
            "friction_hits": friction_hits,
            "high_tools": [(k, v) for k, v in self.tool_counts.most_common(5) if v >= 15],
            "top_errors": self.error_sigs.most_common(6),
            "skeleton_text": skel,
        }


def _extract_agy_user_body(step: dict[str, Any]) -> str | None:
    c = _extract_text_blocks(step.get("content"))
    _, sep, tail = c.partition("<USER_REQUEST>")
    raw_b = (tail.partition("</USER_REQUEST>")[0] if sep else c).strip()
    if raw_b and not is_static_harness_injection(raw_b):
        return clean_user_message(raw_b)
    return None


def _resolve_agy_first_user_body(step: dict[str, Any], full_path: Path | None) -> str | None:
    compact_body = _extract_agy_user_body(step)
    if not compact_body:
        return None
    sidx = step.get("step_index")
    if full_path is not None and step.get("truncated_fields") and isinstance(sidx, int) and not isinstance(sidx, bool):
        full_step = _lookup_agy_full_steps(full_path, {sidx}).get(sidx)
        if full_step is not None:
            return _extract_agy_user_body(full_step) or compact_body
    return compact_body


def _probe_antigravity_header(transcript_path: Path) -> tuple[int, str, str]:
    parsed = 0
    first_ts: datetime | None = None
    first_head = ""
    full_path: Path | None = None
    full_checked = False
    for step in _iter_jsonl_dicts(transcript_path):
        parsed += 1
        if first_ts is None:
            first_ts = parse_timestamp(step.get("created_at"))
        if not first_head and step.get("type") == "USER_INPUT":
            if not full_checked and step.get("truncated_fields"):
                full_checked = True
                sib_full = transcript_path.with_name("transcript_full.jsonl")
                if _stat_reg_mtime(sib_full) is not None and safe_real(sib_full) != safe_real(transcript_path):
                    full_path = sib_full
            if body := _resolve_agy_first_user_body(step, full_path):
                first_head = _clip_exclusion_head(body)
        if first_ts is not None and first_head:
            break
    return parsed, (iso_utc(first_ts) if first_ts else ""), first_head


def extract_antigravity_windowed(
    transcript_path: Path,
    since_dt: datetime,
    until_dt: datetime,
    full_path: Path | None,
    *,
    allow_untimed: bool = True,
) -> dict[str, Any]:
    state = _WindowedExtractState()
    first_head = ""
    first_ts: datetime | None = None
    trunc_refs: list[tuple[int, int, str]] = []

    def agy_failure(step: dict[str, Any]) -> str | None:
        if step.get("error") or step.get("status") in ("ERROR", "INVALID"):
            return extract_error_excerpt(step.get("error") or step.get("content") or "", 165)
        if step.get("type") != "GENERIC":
            return None
        return _format_agy_exit_error(str(step.get("content") or ""), 155)

    for step in state.iter_records(transcript_path):
        ts = parse_timestamp(step.get("created_at"))
        if ts is not None and first_ts is None:
            first_ts = ts
        kind = step.get("type")
        in_range = allow_untimed if ts is None else (since_dt <= ts <= until_dt)

        user_body: str | None = None
        if kind == "USER_INPUT" and (not first_head or in_range):
            if not first_head:
                user_body = _resolve_agy_first_user_body(step, full_path)
                if user_body:
                    first_head = _clip_exclusion_head(user_body)
            else:
                user_body = _extract_agy_user_body(step)

        if not state.accept_timestamp(ts, since_dt, until_dt, allow_untimed):
            continue

        sidx = step.get("step_index")
        failed = agy_failure(step)
        need_ts = (kind == "USER_INPUT" and bool(user_body)) or (kind == "PLANNER_RESPONSE" and bool(step.get("content"))) or failed is not None
        ts_val = (iso_utc(ts) if ts else "") if need_ts else ""
        if kind == "USER_INPUT" and user_body:
            state.add_user(f"[user step {sidx} {ts_val}]", user_body)
        if isinstance(tool_calls := step.get("tool_calls"), list):
            for tc in tool_calls:
                if isinstance(tc, dict):
                    state.add_tool(str(tc.get("name") or "?"))
        if kind == "PLANNER_RESPONSE" and step.get("content"):
            state.add_assistant(f"[assistant {ts_val}]", str(step["content"]))
        if failed is not None:
            ev_idx = state.record_error(f"[FAILED step {sidx} {ts_val}]", failed)
            if step.get("truncated_fields") and isinstance(sidx, int) and not isinstance(sidx, bool):
                trunc_refs.append((ev_idx, sidx, ts_val))

    if state.flush_and_prune():
        trunc_refs = []

    if trunc_refs and full_path is not None:
        capped_refs = trunc_refs[:15]
        try:
            resolved = _lookup_agy_full_errors(full_path, {sidx for _, sidx, _ in capped_refs})
        except OSError:
            resolved = {}
        for ev_idx, sidx, ts_val in capped_refs:
            if sidx in resolved:
                state.events[ev_idx] = ("failed", f"[FAILED step {sidx} {ts_val}] {resolved[sidx]}", True)

    return state.build_result(
        since_dt,
        {
            "first_user_head": first_head,
            "first_user_preview": clip(first_head, 190),
            "first_ts": iso_utc(first_ts) if first_ts else "",
            "truncated_error_steps": [sidx for _, sidx, _ in trunc_refs[:15]],
            "full_transcript_path": str(full_path) if full_path is not None else None,
        },
    )


def _clean_claude_text(text: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", CLAUDE_STRIP_TAG_RE.sub("", CLAUDE_STRIP_BLOCK_RE.sub("", text))).strip()


def _clean_generic_user_text(raw_text: str) -> str:
    cl = _clean_claude_text(raw_text)
    if not cl or is_static_harness_injection(cl):
        return ""
    return clean_user_message(cl)


def _extract_text_blocks(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for blk in content:
            if isinstance(blk, dict) and blk.get("type") == "text":
                txt = str(blk.get("text") or "")
                if txt.strip() and txt.strip() != "[REDACTED]":
                    parts.append(txt)
        return " ".join(parts)
    return ""


def _join_response_item_text(content: Any) -> str:
    if not isinstance(content, list):
        return ""
    return " ".join(c.get("text", "") for c in content if isinstance(c, dict) and isinstance(c.get("text"), str)).strip()


def _file_session_id(transcript_path: Path) -> str:
    """Session ID implied by a transcript's path. Grok names the directory, not the file."""
    return transcript_path.parent.name if transcript_path.stem == GROK_TRANSCRIPT_STEM else transcript_path.stem


def _load_grok_summary_meta(transcript_path: Path) -> tuple[str, str, str, datetime | None]:
    """Session ID, cwd, branch, and last activity from the `summary.json` beside a Grok transcript."""
    if transcript_path.stem != GROK_TRANSCRIPT_STEM:
        return "", "", "", None
    try:
        raw = _as_dict(json.loads(transcript_path.with_name("summary.json").read_text(encoding="utf-8", errors="replace")))
    except (OSError, ValueError):
        raw = {}
    info = _as_dict(raw.get("info"))

    def first_text(*values: Any) -> str:
        return next((v for v in values if isinstance(v, str) and v), "")

    activity = (parse_timestamp(raw.get(k)) for k in ("last_active_at", "updated_at", "created_at"))
    return (
        first_text(info.get("id"), raw.get("session_id"), raw.get("id"), _file_session_id(transcript_path)),
        first_text(info.get("cwd"), raw.get("git_root_dir"), raw.get("cwd")),
        first_text(raw.get("head_branch"), raw.get("branch")),
        next((ts for ts in activity if ts is not None), None),
    )


def _is_grok_row(obj: dict[str, Any], otype: Any) -> bool:
    """Grok keeps `content` on the row itself, where Claude nests it under `message`."""
    return otype in ("user", "assistant", "tool_result") and "message" not in obj


def _grok_user_text(obj: dict[str, Any]) -> str:
    """Text the user typed, or "" for context Grok injects as a user row."""
    text = "" if obj.get("synthetic_reason") else _extract_text_blocks(obj.get("content"))
    return "" if text.lstrip().startswith("<user_info>") else text


def _iter_generic_user_preview_texts(
    obj: dict[str, Any], otype: Any, msg_dict: dict[str, Any], pl_dict: dict[str, Any]
) -> Iterator[str]:
    if _is_grok_row(obj, otype):
        if otype == "user":
            yield _grok_user_text(obj)
    elif otype == "user":
        mc = msg_dict.get("content")
        if isinstance(mc, str):
            yield mc
        elif isinstance(mc, list):
            for blk in mc:
                if isinstance(blk, dict) and blk.get("type") == "text":
                    yield str(blk.get("text") or "")
    elif otype == "message" and msg_dict.get("role") == "user":
        u_txt = _extract_text_blocks(msg_dict.get("content"))
        if u_txt:
            yield u_txt
    elif otype == "response_item" and pl_dict.get("role") == "user":
        joined = _join_response_item_text(pl_dict.get("content"))
        if joined:
            yield joined
    elif otype == "event_msg" and pl_dict.get("type") == "user_message":
        yield str(pl_dict.get("message") or "")
    elif obj.get("role") == "user":
        if isinstance(obj.get("content"), str) and obj["content"].strip():
            yield obj["content"]
        elif msg_dict:
            u_txt = _extract_text_blocks(msg_dict.get("content"))
            if u_txt:
                yield u_txt


def _extract_generic_session_meta(
    obj: dict[str, Any], otype: Any
) -> tuple[str, str, str, str]:
    canonical_id = cwd_found = branch_found = meta_parent_id = ""
    if otype == "session" and isinstance(obj.get("id"), str):
        canonical_id = obj["id"]
    if otype == "session_meta" and isinstance(obj.get("payload"), dict):
        pl = obj["payload"]
        if isinstance(pl.get("id"), str):
            canonical_id = pl["id"]
        if isinstance(pl.get("cwd"), str):
            cwd_found = pl["cwd"]
        git_i = pl.get("git")
        if isinstance(git_i, dict) and git_i.get("branch"):
            branch_found = str(git_i["branch"])
        src = pl.get("source")
        if isinstance(src, dict) and isinstance(src.get("subagent"), dict):
            ts_sp = src["subagent"].get("thread_spawn")
            if isinstance(ts_sp, dict) and isinstance(ts_sp.get("parent_thread_id"), str):
                meta_parent_id = ts_sp["parent_thread_id"]
    if not cwd_found and isinstance(obj.get("cwd"), str):
        cwd_found = obj["cwd"]
    if not branch_found and isinstance(obj.get("gitBranch"), str):
        branch_found = obj["gitBranch"]
    return canonical_id, cwd_found, branch_found, meta_parent_id


def _probe_generic_header(transcript_path: Path) -> tuple[str, str, str]:
    canonical_id = meta_parent_id = first_head = ""
    with transcript_path.open("r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            if not raw.strip():
                continue
            if first_head and "session" not in raw and "\\u" not in raw:
                continue
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            otype = obj.get("type")
            cid, _, _, mpid = _extract_generic_session_meta(obj, otype)
            canonical_id = canonical_id or cid
            meta_parent_id = meta_parent_id or mpid
            if not first_head:
                for cand in _iter_generic_user_preview_texts(obj, otype, _as_dict(obj.get("message")), _as_dict(obj.get("payload"))):
                    body = _clean_generic_user_text(cand)
                    if body:
                        first_head = _clip_exclusion_head(body)
                        break
            if canonical_id and meta_parent_id and first_head:
                break
    return canonical_id, meta_parent_id, first_head


def _consume_assistant_blocks(
    state: _WindowedExtractState,
    blocks: list[Any],
    ts_s: str,
    *,
    tool_type: str,
    is_api_err: bool = False,
    check_api_err: bool = False,
    skip_redacted: bool = False,
) -> None:
    for blk in blocks:
        if not isinstance(blk, dict):
            continue
        btype = blk.get("type")
        if btype == "text":
            txt = str(blk.get("text") or "").strip()
            if not txt or (skip_redacted and txt == "[REDACTED]"):
                continue
            if check_api_err and (is_api_err or ASSISTANT_AUTH_OR_API_ERR_RE.search(txt)):
                state.record_error(f"[{ts_s}] [FAILED]", f"assistant-error: {txt}")
            else:
                state.add_assistant(f"[{ts_s}] [assistant]", txt)
        elif btype == tool_type:
            state.add_tool(str(blk.get("name") or "?"))


def _handle_generic_event(
    state: _WindowedExtractState,
    obj: dict[str, Any],
    otype: Any,
    msg_dict: dict[str, Any],
    pl_dict: dict[str, Any],
    ts_s: str,
) -> None:
    def add_user(raw_text: str) -> None:
        body = _clean_generic_user_text(raw_text)
        if body:
            state.add_user(f"[{ts_s}] [user]", body)

    def add_asst(raw_text: str) -> None:
        state.add_assistant(f"[{ts_s}] [assistant]", raw_text)

    def rec_err(detail: str) -> None:
        state.record_error(f"[{ts_s}] [FAILED]", detail)

    if _is_grok_row(obj, otype):
        if otype == "user":
            add_user(_grok_user_text(obj))
            return
        text = _extract_text_blocks(obj.get("content"))
        if otype == "assistant":
            add_asst(text)
            calls = obj.get("tool_calls")
            for call in calls if isinstance(calls, list) else []:
                if isinstance(call, dict):
                    state.add_tool(str(call.get("name") or "?"))
            return
        exit_m = GROK_RESULT_EXIT_RE.match(text)
        if exit_m and int(exit_m.group(1)) != 0:
            rec_err(f"exit={exit_m.group(1)}: {extract_error_excerpt(text, 155)}")
        elif obj.get("is_error") or GROK_RESULT_ERROR_RE.match(text):
            rec_err(extract_error_excerpt(text or "tool_result error"))
    elif otype == "user":
        mc = msg_dict.get("content")
        if isinstance(mc, str):
            add_user(mc)
        elif isinstance(mc, list):
            for blk in mc:
                if not isinstance(blk, dict):
                    continue
                if blk.get("type") == "text":
                    add_user(str(blk.get("text") or ""))
                elif blk.get("type") == "tool_result" and blk.get("is_error"):
                    rec_err(extract_error_excerpt(blk.get("content") or "tool_result error"))
    elif otype == "assistant":
        mc = msg_dict.get("content")
        if isinstance(mc, list):
            _consume_assistant_blocks(
                state, mc, ts_s, tool_type="tool_use", is_api_err=bool(obj.get("isApiErrorMessage")), check_api_err=True
            )
    elif otype == "event_msg":
        pt = pl_dict.get("type")
        if pt == "user_message" and pl_dict.get("message"):
            add_user(str(pl_dict["message"]))
        elif pt == "agent_message" and pl_dict.get("message"):
            add_asst(str(pl_dict["message"]))
        elif pt == "exec_command_end":
            state.tool_counts["exec"] += 1
            out, stderr = str(pl_dict.get("aggregated_output") or ""), str(pl_dict.get("stderr") or "")
            cmd = pl_dict.get("command") or []
            cmd_s = cmd[-1] if isinstance(cmd, list) and cmd else str(cmd)
            code = pl_dict.get("exit_code")
            if code is None and "Process exited with code " in out:
                m = re.search(r"Process exited with code (\d+)", out)
                code = int(m.group(1)) if m else None
            if (isinstance(code, int) and code != 0) or (stderr and code not in (0, None)):
                rec_err(f"exit={code} cmd={clip(cmd_s, 70)}: {extract_error_excerpt(stderr or out, 145)}")
            else:
                state.pending.append("exec")
        elif pt == "item_completed":
            item = _as_dict(pl_dict.get("item"))
            it = item.get("type")
            if it in ("CommandExecution", "McpToolCall"):
                tname = str(item.get("tool") or it)
                state.tool_counts[tname] += 1
                code = item.get("exit_code")
                if (isinstance(code, int) and code != 0) or item.get("status") == "failed":
                    if it == "McpToolCall":
                        detail = f"mcp {item.get('server', '')}.{item.get('tool', '')}: {extract_error_excerpt(item.get('error') or item.get('result'), 145)}"
                    else:
                        cmd = item.get("command")
                        cmd_s = cmd[-1] if isinstance(cmd, list) and cmd else str(cmd or "")
                        detail = f"exit={code} cmd={clip(cmd_s, 70)}: {extract_error_excerpt(item.get('aggregated_output'), 145)}"
                    rec_err(detail)
                else:
                    state.pending.append(tname)
    elif otype == "response_item":
        pt = pl_dict.get("type")
        if pt == "message":
            role = pl_dict.get("role")
            joined = _join_response_item_text(pl_dict.get("content"))
            if joined and role == "user":
                add_user(joined)
            elif joined and role == "assistant":
                add_asst(joined)
        elif pt == "function_call":
            state.add_tool(str(pl_dict.get("name") or "fn"))
        elif pt == "function_call_output":
            out = str(pl_dict.get("output") or "")
            m = re.search(r"(?:Process exited with code|Exit code:)\s*(\d+)", out)
            if m and m.group(1) != "0":
                rec_err(f"exit={m.group(1)}: {extract_error_excerpt(out, 155)}")
    elif otype == "message" and msg_dict:
        mrole = msg_dict.get("role")
        mcontent = msg_dict.get("content")
        if mrole == "user":
            u_txt = _extract_text_blocks(mcontent)
            if u_txt:
                add_user(u_txt)
        elif mrole == "assistant":
            if isinstance(mcontent, str):
                add_asst(mcontent)
            elif isinstance(mcontent, list):
                _consume_assistant_blocks(state, mcontent, ts_s, tool_type="toolCall")
        elif mrole == "bashExecution":
            state.tool_counts["bash"] += 1
            code = msg_dict.get("exitCode")
            cancelled = bool(msg_dict.get("cancelled"))
            if cancelled or (isinstance(code, int) and code != 0):
                status_s = "cancelled" if cancelled else f"exit={code}"
                cmd_s = clip(msg_dict.get("command") or "", 70)
                rec_err(f"{status_s} cmd={cmd_s}: {extract_error_excerpt(msg_dict.get('output') or '', 145)}")
            else:
                state.pending.append("bash")
        elif mrole == "toolResult":
            is_err = bool(msg_dict.get("isError")) or (
                isinstance(mcontent, list)
                and any(isinstance(b, dict) and b.get("type") == "toolError" for b in mcontent)
            )
            if is_err:
                tname = str(msg_dict.get("toolName") or "tool")
                err_txt = _extract_text_blocks(mcontent)
                if not err_txt and isinstance(mcontent, list):
                    err_txt = " ".join(
                        str(b.get("error") or b.get("text") or b.get("message") or "")
                        for b in mcontent
                        if isinstance(b, dict)
                    )
                rec_err(f"tool={tname}: {extract_error_excerpt(err_txt or 'tool error', 145)}")
    elif obj.get("role") in ("user", "assistant"):
        if isinstance(obj.get("content"), str) and obj["content"].strip():
            if obj["role"] == "user":
                add_user(obj["content"])
            else:
                add_asst(obj["content"])
        elif msg_dict:
            mc = msg_dict.get("content")
            if obj["role"] == "user":
                u_txt = _extract_text_blocks(mc)
                if u_txt:
                    add_user(u_txt)
            elif isinstance(mc, str):
                add_asst(mc)
            elif isinstance(mc, list):
                _consume_assistant_blocks(state, mc, ts_s, tool_type="tool_use", skip_redacted=True)


def extract_generic_jsonl_windowed(
    transcript_path: Path, since_dt: datetime, until_dt: datetime, *, allow_untimed: bool = True
) -> dict[str, Any]:
    state = _WindowedExtractState()
    first_head = cwd_found = branch_found = canonical_id = meta_parent_id = ""

    for obj in state.iter_records(transcript_path):
        otype = obj.get("type")
        cid, cwd, branch, mpid = _extract_generic_session_meta(obj, otype)
        canonical_id = canonical_id or cid
        cwd_found = cwd_found or cwd
        branch_found = branch_found or branch
        meta_parent_id = meta_parent_id or mpid

        ts = parse_timestamp(obj.get("timestamp") or obj.get("created_at") or obj.get("time"))
        msg_dict: dict[str, Any] | None = None
        pl_dict: dict[str, Any] | None = None
        if not first_head:
            msg_dict, pl_dict = _as_dict(obj.get("message")), _as_dict(obj.get("payload"))
            for cand in _iter_generic_user_preview_texts(obj, otype, msg_dict, pl_dict):
                if body := _clean_generic_user_text(cand):
                    first_head = _clip_exclusion_head(body)
                    break

        if not state.accept_timestamp(ts, since_dt, until_dt, allow_untimed):
            continue

        if msg_dict is None or pl_dict is None:
            msg_dict, pl_dict = _as_dict(obj.get("message")), _as_dict(obj.get("payload"))
        _handle_generic_event(state, obj, otype, msg_dict, pl_dict, iso_utc(ts) if ts else "")

    state.flush_and_prune()
    return state.build_result(
        since_dt,
        {
            "canonical_id": canonical_id,
            "meta_parent_id": meta_parent_id,
            "first_user_head": first_head,
            "first_user_preview": clip(first_head, 190),
            "cwd": cwd_found,
            "branch": branch_found,
            "truncated_error_steps": [],
            "full_transcript_path": None,
        },
    )


JOURNAL_ITEMS_REQUIRED_COLS = frozenset(
    {"session_id", "epoch", "item_id", "queue_failed_outcome", "hidden", "turn_completed_at"}
)
JOURNAL_QUERY_CHUNK_SIZE = 500


def _extract_orca_handles(sid: str, rec: dict[str, Any]) -> set[str]:
    handles = {sid}
    for item in rec.get("providerHandleChain") or []:
        h = item.get("handle") if isinstance(item, dict) else None
        if isinstance(h, str) and h:
            handles.add(h)
        elif isinstance(h, dict):
            handles.update(
                v
                for k in ("nativeId", "sessionId", "threadId", "conversationId", "id")
                if isinstance(v := h.get(k), str) and v
            )
    return handles


def _as_epoch_ms(value: Any) -> int | float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value if value > 0 else None
    if isinstance(value, str):
        raw = value.strip()
        if raw.isdigit():
            parsed = int(raw)
            return parsed if parsed > 0 else None
    return None


def _journal_failed_turn_ts_ms(completed_at: Any, payload_raw: Any) -> int | float | None:
    ts_ms = _as_epoch_ms(completed_at)
    if ts_ms is not None:
        return ts_ms
    if not isinstance(payload_raw, str) or not payload_raw.strip():
        return None
    try:
        payload = json.loads(payload_raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    body = _as_dict(payload.get("body"))
    for cand in (body.get("completedAt"), payload.get("observedAt"), body.get("startedAt"), body.get("requestedAt")):
        ts_ms = _as_epoch_ms(cand)
        if ts_ms is not None:
            return ts_ms
    return None


def _index_eligible_entries(eligible_sessions: Sequence[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    by_handle: dict[str, dict[str, Any]] = {}
    all_entries: list[dict[str, Any]] = []
    for sess in eligible_sessions:
        all_entries.append(sess)
        all_entries.extend(sess.get("children", []))
    for entry in all_entries:
        if sid := entry.get("session_id"):
            by_handle[sid] = entry
    for entry in all_entries:
        if entry.get("harness") != "antigravity" and (fpath := entry.get("file")):
            file_sid = _file_session_id(Path(fpath))
            if file_sid and file_sid != entry.get("session_id"):
                by_handle.setdefault(file_sid, entry)
    return by_handle


def _collect_db_failed_turns(
    con: sqlite3.Connection,
    local_cands: list[str],
    since_ms: int,
    until_ms: int,
    failed_turns_by_sid: dict[str, dict[tuple[Any, Any], int | float]],
) -> None:
    if not local_cands:
        return
    ji_cols = {r[1] for r in con.execute("PRAGMA table_info(journal_items)")}
    if not JOURNAL_ITEMS_REQUIRED_COLS.issubset(ji_cols):
        return
    payload_expr = (
        "CASE WHEN typeof(turn_completed_at) IN ('integer', 'real') AND turn_completed_at > 0 "
        "THEN NULL ELSE payload_json END"
        if "payload_json" in ji_cols
        else "NULL"
    )
    for start in range(0, len(local_cands), JOURNAL_QUERY_CHUNK_SIZE):
        chunk = local_cands[start : start + JOURNAL_QUERY_CHUNK_SIZE]
        placeholders = ",".join("?" for _ in chunk)
        j_cur = con.execute(
            f"SELECT session_id, epoch, item_id, turn_completed_at, {payload_expr} "
            f"FROM journal_items "
            f"WHERE session_id IN ({placeholders}) AND queue_failed_outcome = 1 AND hidden = 0 "
            f"AND (turn_completed_at IS NULL OR typeof(turn_completed_at) NOT IN ('integer', 'real') "
            f"OR turn_completed_at <= 0 OR turn_completed_at BETWEEN ? AND ?)",
            (*chunk, since_ms, until_ms),
        )
        for jsid, epoch, item_id, completed_at, payload_raw in j_cur:
            ts_ms = _journal_failed_turn_ts_ms(completed_at, payload_raw)
            if ts_ms is None or not (since_ms <= ts_ms <= until_ms):
                continue
            turn_key = (epoch, item_id)
            prev_ts = failed_turns_by_sid[jsid].get(turn_key)
            if prev_ts is None or ts_ms > prev_ts:
                failed_turns_by_sid[jsid][turn_key] = ts_ms


def _attach_journal_failed_turns(
    failed_turns_by_sid: dict[str, dict[tuple[Any, Any], int | float]],
    session_handles: dict[str, set[str]],
    session_meta: dict[str, dict[str, Any]],
    excluded_sids: set[str],
    exclude_ids: set[str],
    eligible_sessions: Sequence[dict[str, Any]],
) -> tuple[int, int, list[dict[str, Any]]]:
    active_sids = [
        sid
        for sid in sorted(failed_turns_by_sid)
        if sid not in excluded_sids and not (session_handles.get(sid, {sid}) & exclude_ids)
    ]
    if not active_sids:
        return 0, 0, []
    entry_by_handle = _index_eligible_entries(eligible_sessions)
    failed_turns_count = 0
    unattached_failed: list[dict[str, Any]] = []
    for sid in active_sids:
        turns = failed_turns_by_sid[sid]
        turn_count = len(turns)
        latest_utc = iso_utc(parse_timestamp(max(turns.values())) or utc_now())
        failed_turns_count += turn_count

        matched_entries: list[dict[str, Any]] = []
        seen_entry_ids: set[int] = set()
        for h in sorted(session_handles.get(sid, {sid})):
            ent = entry_by_handle.get(h)
            if ent is not None and id(ent) not in seen_entry_ids:
                seen_entry_ids.add(id(ent))
                matched_entries.append(ent)
        if matched_entries:
            for ent in matched_entries:
                ent["journal_failed_turns"] = ent.get("journal_failed_turns", 0) + turn_count
                prev_utc = ent.get("journal_failed_latest_utc") or ""
                if latest_utc > prev_utc:
                    ent["journal_failed_latest_utc"] = latest_utc
        else:
            meta = session_meta.get(sid, {})
            unattached_failed.append(
                {
                    "orca_session_id": sid,
                    "provider": meta.get("provider"),
                    "workspace_id": meta.get("workspace_id"),
                    "failed_turns": turn_count,
                    "latest_failed_at_utc": latest_utc,
                }
            )
    return len(active_sids), failed_turns_count, unattached_failed


class _JournalRead(NamedTuple):
    records: list[tuple[str, dict[str, Any], Any, set[str]]]
    failed_turns: dict[str, dict[tuple[Any, Any], int | float]]
    account_homes: set[tuple[str, str]]


class _OrcaJournal(NamedTuple):
    found: bool
    reads: list[_JournalRead]
    errors: list[str]

    def account_homes(self) -> list[tuple[str, Path]]:
        return [(h, Path(p)) for h, p in sorted(set().union(*(r.account_homes for r in self.reads)))]


def _parse_local_record(raw: Any) -> dict[str, Any] | None:
    """A session record, or None when it is malformed or belongs to another host."""
    try:
        rec = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(rec, dict) or _as_dict(rec.get("location")).get("executionHostId") not in (None, "local"):
        return None
    return rec


def _read_account_homes(con: sqlite3.Connection) -> set[tuple[str, str]]:
    """(harness, account folder) from sessions of any age, since a session run outside Orca can use an older account."""
    homes: set[tuple[str, str]] = set()
    for (raw,) in con.execute("SELECT record_json FROM agent_session_records WHERE record_json LIKE '%accountHome%'"):
        rec = _parse_local_record(raw) or {}
        harness, path = rec.get("provider"), _as_dict(rec.get("accountHome")).get("path")
        if not isinstance(harness, str) or harness not in HARNESS_SESSION_SUBDIRS:
            continue
        if isinstance(path, str) and "\x00" not in path and Path(path).is_absolute():
            homes.add((harness, path))
    return homes


def _read_orca_journal(con: sqlite3.Connection, since_ms: int, until_ms: int) -> _JournalRead:
    cursor = con.execute(
        "SELECT r.session_id, r.record_json, c.last_activity_at "
        "FROM agent_session_records r LEFT JOIN journal_chat_state c ON c.session_id = r.session_id "
        "WHERE c.last_activity_at IS NULL OR c.last_activity_at = 0 "
        "OR (typeof(c.last_activity_at) IN ('integer', 'real') AND c.last_activity_at >= ?)",
        (since_ms,),
    )
    records: list[tuple[str, dict[str, Any], Any, set[str]]] = []
    for sid, rec_raw, last_act in cursor:
        rec = _parse_local_record(rec_raw)
        if rec is None:
            continue
        meta = {"provider": rec.get("provider"), "workspace_id": _as_dict(rec.get("location")).get("workspaceId")}
        updated = last_act or rec.get("updatedAt") or rec.get("createdAt")
        records.append((sid, meta, updated, _extract_orca_handles(sid, rec)))
    failed_turns: dict[str, dict[tuple[Any, Any], int | float]] = defaultdict(dict)
    _collect_db_failed_turns(con, [sid for sid, *_ in records], since_ms, until_ms, failed_turns)
    return _JournalRead(records, failed_turns, _read_account_homes(con))


def _load_orca_journal(orca_dirs: Path | Sequence[Path], since_dt: datetime, until_dt: datetime) -> _OrcaJournal:
    roots = [orca_dirs] if isinstance(orca_dirs, Path) else orca_dirs
    db_paths = {safe_real(db): db for r in roots if (db := r / "agent-session-domain.db").is_file()}
    since_ms, until_ms = int(since_dt.timestamp() * 1000), int(until_dt.timestamp() * 1000)
    reads: list[_JournalRead] = []
    errors: list[str] = []
    for db_path in db_paths.values():
        try:
            reads.append(_with_sqlite_ro(db_path, lambda con: _read_orca_journal(con, since_ms, until_ms)))
        except (sqlite3.Error, OSError) as exc:
            errors.append(str(exc))
    return _OrcaJournal(bool(db_paths), reads, errors)


def cross_check_orca_journal(
    orca_dirs: Path | Sequence[Path],
    since_dt: datetime,
    until_dt: datetime,
    discovered: set[str],
    exclude_ids: set[str],
    *,
    eligible_sessions: Sequence[dict[str, Any]] = (),
    preloaded: _OrcaJournal | None = None,
) -> dict[str, Any]:
    journal = preloaded or _load_orca_journal(orca_dirs, since_dt, until_dt)
    since_ms, until_ms = int(since_dt.timestamp() * 1000), int(until_dt.timestamp() * 1000)
    # Keyed by Orca session ID, so a session listed in two journals counts once with all its handles.
    in_window: dict[str, tuple[set[str], dict[str, Any]]] = {}
    session_handles: dict[str, set[str]] = {}
    session_meta: dict[str, dict[str, Any]] = {}
    excluded_sids: set[str] = set()
    failed_turns_by_sid: dict[str, dict[tuple[Any, Any], int | float]] = defaultdict(dict)
    for records, failed_turns, _ in journal.reads:
        for sid, meta, updated, rec_handles in records:
            if sid in excluded_sids or rec_handles & exclude_ids:
                excluded_sids.add(sid)
                continue
            session_handles.setdefault(sid, set()).update(rec_handles)
            session_meta.setdefault(sid, meta)
            if not isinstance(updated, (int, float)) or isinstance(updated, bool) or not (since_ms <= updated <= until_ms):
                continue
            handles, _ = in_window.setdefault(
                sid,
                (
                    set(),
                    {
                        "orca_session_id": sid,
                        **meta,
                        "updated_at_utc": iso_utc(parse_timestamp(updated) or utc_now()),
                        "reason": "in_orca_journal_but_no_matching_local_transcript",
                    },
                ),
            )
            handles.update(rec_handles)
        for sid, turns in failed_turns.items():
            merged = failed_turns_by_sid[sid]
            for turn_key, ts_ms in turns.items():
                merged[turn_key] = max(ts_ms, merged.get(turn_key, ts_ms))

    eligible = [
        (handles, row)
        for sid, (handles, row) in in_window.items()
        if sid not in excluded_sids and not (handles & exclude_ids)
    ]
    unmatched = [row for handles, row in eligible if not handles & discovered]
    failed_turn_sessions, failed_turns_count, unattached_failed = _attach_journal_failed_turns(
        failed_turns_by_sid, session_handles, session_meta, excluded_sids, exclude_ids, eligible_sessions
    )

    if journal.errors:
        status = f"error: {'; '.join(journal.errors)}"
    else:
        status = "checked" if journal.found else "absent"
    return {
        "status": status,
        "in_window_sessions": len(eligible),
        "matched": len(eligible) - len(unmatched),
        "unmatched_count": len(unmatched),
        "unmatched": unmatched,
        "failed_turn_sessions": failed_turn_sessions,
        "failed_turns_count": failed_turns_count,
        "unattached_failed_count": len(unattached_failed),
        "unattached_failed": unattached_failed,
    }


def _iter_jsonl_entries(
    root: Path, errors: list[tuple[str, OSError]] | None = None
) -> Iterator[tuple[Path, str, os.stat_result]]:
    try:
        root_st = os.stat(root)
    except OSError as exc:
        if errors is not None:
            errors.append((str(root), exc))
        return
    if not stat.S_ISDIR(root_st.st_mode):
        return
    visited_dirs: set[tuple[int, int] | str] = {
        (root_st.st_dev, root_st.st_ino) if root_st.st_ino else safe_real(root)
    }
    stack: list[Path] = [root]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError as exc:
            if errors is not None:
                errors.append((str(cur), exc))
            continue
        real_dir = safe_real(cur)
        subdirs: list[Path] = []
        for entry in entries:
            try:
                est = entry.stat(follow_symlinks=True)
            except PermissionError as exc:
                # A link's target can be off limits on its own. For anything else, cur lists its names
                # but cannot be entered, which blocks every entry in it.
                is_link = entry.is_symlink()
                if errors is not None:
                    errors.append((entry.path if is_link else str(cur), exc))
                if is_link:
                    continue
                break
            except OSError:
                continue
            if stat.S_ISDIR(est.st_mode):
                cand = Path(entry.path)
                key: tuple[int, int] | str = (est.st_dev, est.st_ino) if est.st_ino else safe_real(cand)
                if key not in visited_dirs:
                    visited_dirs.add(key)
                    subdirs.append(cand)
            elif entry.name.endswith(".jsonl") and stat.S_ISREG(est.st_mode):
                real_f = safe_real(entry.path) if entry.is_symlink() else os.path.join(real_dir, entry.name)
                yield Path(entry.path), real_f, est
        stack.extend(reversed(subdirs))


def _is_antigravity_jsonl(path: Path) -> bool:
    try:
        for checked, obj in enumerate(_iter_jsonl_dicts(path), start=1):
            otype = obj.get("type")
            if (isinstance(obj.get("step_index"), int) and isinstance(otype, str)) or (
                isinstance(otype, str) and otype in AGY_STEP_TYPES
            ):
                return True
            if checked >= 20:
                break
    except OSError:
        return False
    return False


def _entry_has_signal(entry: dict[str, Any]) -> bool:
    if (
        entry["error_count"] > 0
        or entry.get("journal_failed_turns", 0) > 0
        or entry.get("unanswered_user_input")
        or entry.get("friction_hits", 0) >= 2
    ):
        return True
    return any(cnt >= 25 for _, cnt in (entry.get("high_tools") or []))


def _session_journal_failed_turns(sess: dict[str, Any]) -> int:
    return sess.get("journal_failed_turns", 0) + sum(
        c.get("journal_failed_turns", 0) for c in sess.get("children", [])
    )


def session_has_signal(sess: dict[str, Any]) -> bool:
    if _entry_has_signal(sess):
        return True
    return any(_entry_has_signal(c) for c in sess.get("children", []))


def _code_fence_block(text: str, info: str = "text") -> str:
    max_run = max((len(m.group(0)) for m in re.finditer(r"`+", text)), default=0)
    fence = "`" * max(3, max_run + 1)
    return f"{fence}{info}\n{text}\n{fence}"


def _format_entry_meta(entry: dict[str, Any]) -> list[str]:
    meta: list[str] = []
    if jfail := entry.get("journal_failed_turns", 0):
        latest = entry.get("journal_failed_latest_utc") or ""
        meta.append(f"journal_failed={jfail} ({latest})" if latest else f"journal_failed={jfail}")
    if entry.get("unanswered_user_input"):
        meta.append("signal=unanswered-user-input")
    if entry.get("high_tools"):
        meta.append("tools=" + ",".join(f"{n}:{c}x" for n, c in entry["high_tools"]))
    if entry.get("top_errors"):
        meta.append("top_err=" + "; ".join(f"{c}x `{s}`" for s, c in entry["top_errors"][:4]))
    return meta


def _request_preview(entry: dict[str, Any]) -> str:
    return clip(entry.get("first_user_preview") or "-", REQUEST_CLIP)


def _clean_table_rows(sess: dict[str, Any]) -> list[str]:
    """Table rows for an error-free session and each of its children."""

    def row(entry: dict[str, Any], label: str, kids: int) -> str:
        cells = (
            f"{label}`{entry['session_id']}`",
            entry["harness"],
            str(kids),
            str(entry["in_window_steps"]),
            f"`{clip(shorten_path_tokens(entry.get('cwd') or 'unknown'), 42)}`",
            _request_preview(entry),
            entry.get("closing_preview") or "-",
        )
        return "| " + " | ".join(c.replace("|", "/") for c in cells) + " |"

    return [row(sess, "", sess["child_count"]), *(row(k, "child ", 0) for k in sess.get("children", []))]


def render_session_block(sess: dict[str, Any]) -> str:
    cwd_s = shorten_path_tokens(sess.get("cwd") or "unknown")
    br = f" ({sess['branch']})" if sess.get("branch") else ""
    hdr = [
        f"## `{sess['session_id']}` ({sess['harness']}) `{cwd_s}`{br} | "
        f"kids={sess['child_count']} ev={sess['in_window_steps']}(-{sess['pre_window_steps']}) err={sess['error_count']}"
    ]
    meta = (["timing=file-mtime-only"] if sess.get("time_coverage") == "file_mtime_only" else []) + _format_entry_meta(sess)
    if meta:
        hdr.append("- " + " | ".join(meta))
    if sess.get("truncated_error_steps") and sess.get("full_transcript_path"):
        hdr.append(f"- trunc_err_steps={sess['truncated_error_steps']} full=`{sess['full_transcript_path']}`")
    parts = ["\n".join(hdr)]
    if sess["skeleton_text"]:
        parts.append(_code_fence_block(sess["skeleton_text"]))

    clean_kids: list[dict[str, Any]] = []
    for child in sess.get("children", []):
        if not _entry_has_signal(child):
            clean_kids.append(child)
            continue
        fric = child.get("friction_hits", 0)
        fric_s = f", fric={fric}" if fric > 0 else ""
        cp = [f"### Child `{child['session_id']}` (ev={child['in_window_steps']}, err={child['error_count']}{fric_s})"]
        cp.extend(f"- {item}" for item in _format_entry_meta(child))
        if child["skeleton_text"]:
            cp.append(_code_fence_block(child["skeleton_text"]))
        parts.append("\n".join(cp))
    if clean_kids:
        parts.append(
            "\n".join(
                f"- Clean child `{k['session_id']}` ({k['in_window_steps']}ev, 0err): "
                f"{_request_preview(k)} | closing: {k.get('closing_preview') or '-'}"
                for k in clean_kids
            )
        )
    return "\n\n".join(parts)


def _split_line_utf8_bytes(raw_bytes: bytes, max_bytes: int) -> list[bytes]:
    if len(raw_bytes) <= max_bytes:
        return [raw_bytes]
    has_nl = raw_bytes.endswith(b"\n")
    body = raw_bytes[:-1] if has_nl else raw_bytes
    cap = max_bytes - 1
    out: list[bytes] = []
    pos = 0
    n = len(body)
    while pos < n:
        end = min(pos + cap, n)
        if end < n:
            while end > pos and (body[end] & 0xC0) == 0x80:
                end -= 1
        chunk = body[pos:end]
        pos = end
        out.append(chunk + (b"\n" if (pos < n or has_nl) else b""))
    return out


def write_batch_bundles(
    sessions: list[dict[str, Any]], out_dir: Path, out_fd: int, max_batch_chars: int, chunk_bytes: int, chunk_lines: int
) -> list[dict[str, Any]]:
    bundles_dir = out_dir / "batches"
    bundles_fd = _open_private_subdir(out_fd, "batches")
    try:
        def _signal_sort_key(s: dict[str, Any]) -> tuple[bool, int, int, str]:
            total_failures = s["error_count"] + _session_journal_failed_turns(s)
            return (total_failures == 0, -total_failures, -len(s["rendered"]), s["session_id"])

        sig_list = sorted([s for s in sessions if s["has_signal"]], key=_signal_sort_key)
        clean_list = [s for s in sessions if not s["has_signal"]]

        batches: list[list[dict[str, Any]]] = []
        cur: list[dict[str, Any]] = []
        cur_len = 0
        for s in sig_list:
            if cur and cur_len + len(s["rendered"]) > max_batch_chars:
                batches.append(cur)
                cur, cur_len = [], 0
            cur.append(s)
            cur_len += len(s["rendered"])
        if cur or (not batches and clean_list):
            batches.append(cur)

        manifest: list[dict[str, Any]] = []
        for idx, grp in enumerate(batches, start=1):
            inc_clean = clean_list if idx == len(batches) else []
            all_grp = grp + inc_clean
            hdr = [
                f"# Mining Batch {idx:02d} ({len(all_grp)} parents: {len(grp)} signal, {len(inc_clean)} clean)",
                "",
                "| Session ID | Harness | Kids | Events | Errors | Repo/CWD |",
                "|---|---|---:|---:|---:|---|",
                *[
                    f"| `{s['session_id']}` | {s['harness']} | {s['child_count']} | {s['in_window_steps']} | "
                    f"{s['error_count']} | `{clip(shorten_path_tokens(s.get('cwd') or 'unknown'), 52)}` |"
                    for s in grp
                ],
                "",
            ]
            body = [s["rendered"] for s in grp]
            if inc_clean:
                c_rows = [
                    f"## Clean Zero-Signal Sessions ({len(inc_clean)} parents, 0 errors)",
                    "",
                    "| Session ID | Harness | Kids | Events | Repo/CWD | Request | Closing message |",
                    "|---|---|---:|---:|---|---|---|",
                    *[ln for s in sorted(inc_clean, key=lambda x: x["session_id"]) for ln in _clean_table_rows(s)],
                ]
                body.append("\n".join(c_rows))
            full_text = "\n".join(hdr) + "\n" + "\n\n---\n\n".join(body) + "\n"

            chunk_paths: list[str] = []
            buf: list[bytes] = []
            buf_b = 0
            for raw_ln in full_text.splitlines(keepends=True):
                for ln_b in _split_line_utf8_bytes(raw_ln.encode("utf-8"), chunk_bytes):
                    lb = len(ln_b)
                    if buf and (buf_b + lb > chunk_bytes or len(buf) >= chunk_lines):
                        fname = f"batch-{idx:02d}-p{len(chunk_paths) + 1:02d}.md"
                        _write_private_bytes(bundles_fd, fname, b"".join(buf))
                        chunk_paths.append(str(bundles_dir / fname))
                        buf, buf_b = [], 0
                    buf.append(ln_b)
                    buf_b += lb
            if buf:
                suf = f"-p{len(chunk_paths) + 1:02d}" if chunk_paths else ""
                fname = f"batch-{idx:02d}{suf}.md"
                _write_private_bytes(bundles_fd, fname, b"".join(buf))
                chunk_paths.append(str(bundles_dir / fname))

            manifest.append(
                {
                    "batch": idx,
                    "parent_sessions": len(all_grp),
                    "signal_sessions": len(grp),
                    "clean_sessions": len(inc_clean),
                    "total_children": sum(s["child_count"] for s in all_grp),
                    "sessions_with_errors": sum(1 for s in all_grp if s["error_count"] > 0),
                    "total_errors": sum(s["error_count"] for s in all_grp),
                    "total_chars": len(full_text),
                    "chunk_count": len(chunk_paths),
                    "files": chunk_paths,
                    "harnesses": sorted({s["harness"] for s in all_grp}),
                }
            )
        return manifest
    finally:
        os.close(bundles_fd)


def cmd_prepare(args: argparse.Namespace) -> int:
    home = Path(args.home_dir).expanduser().resolve() if args.home_dir else Path.home()
    since_dt = parse_timestamp(args.since)
    until_dt = parse_timestamp(args.until) if args.until else utc_now()
    if since_dt is None:
        return _fail_json(f"invalid --since timestamp: {args.since}")
    if until_dt is None:
        return _fail_json(f"invalid --until timestamp: {args.until}")
    if args.chunk_bytes < 8:
        return _fail_json(f"--chunk-bytes must be >= 8 (got {args.chunk_bytes})")
    if args.chunk_lines < 1:
        return _fail_json(f"--chunk-lines must be >= 1 (got {args.chunk_lines})")
    try:
        out_dir, out_fd = _open_private_out_dir(args.out)
    except (OSError, ValueError) as exc:
        return _fail_json(f"invalid --out directory: {exc}")
    try:
        return _run_prepare(args, home, out_dir, out_fd, since_dt, until_dt)
    except (OSError, ValueError) as exc:
        return _fail_json(str(exc))
    finally:
        os.close(out_fd)


class _PrepareState:
    __slots__ = (
        "since_dt", "until_dt", "since_ts", "until_ts", "unbounded_since",
        "exclude_ids", "exclude_paths", "inherited_raw", "inherited",
        "harness_status", "discovered", "seen_files", "excluded", "excluded_aliases", "present_unread",
        "raw_sessions", "children_by_parent", "extra_parent_of", "read_antigravity_ids",
    )

    def __init__(
        self, since_dt: datetime, until_dt: datetime, exclude_ids: set[str],
        exclude_paths: set[str], inherited_raw: list[tuple[str, str]], inherited: set[str],
    ) -> None:
        self.since_dt, self.until_dt = since_dt, until_dt
        self.since_ts, self.until_ts = since_dt.timestamp(), until_dt.timestamp()
        self.unbounded_since = datetime.min.replace(tzinfo=timezone.utc)
        self.exclude_ids, self.exclude_paths = exclude_ids, exclude_paths
        self.inherited_raw, self.inherited = inherited_raw, inherited
        self.harness_status: dict[str, dict[str, Any]] = {}
        self.discovered: set[str] = set()
        self.seen_files: set[str] = set()
        self.excluded: list[dict[str, str]] = []
        self.excluded_aliases: set[str] = set()
        self.present_unread: list[dict[str, str]] = []
        self.raw_sessions: dict[str, dict[str, Any]] = {}
        self.children_by_parent: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.extra_parent_of: dict[str, str] = {}
        self.read_antigravity_ids: set[str] = set()

    def is_excluded(
        self, sid: str, harness: str, first_user_head: str, real_file: str, *, alias_id: str | None = None
    ) -> bool:
        ex_r = detect_exclusion_reason(sid, first_user_head, self.exclude_ids, self.exclude_paths, real_file)
        if not ex_r and alias_id and alias_id in self.exclude_ids:
            ex_r = "excluded_self_or_worker"
        if ex_r:
            self.excluded.append({"session_id": sid, "harness": harness, "reason": ex_r})
            if alias_id and alias_id != sid and harness != "antigravity":
                self.excluded_aliases.add(alias_id)
            return True
        return False

    def place_session(self, entry: dict[str, Any]) -> None:
        if pid := entry.get("parent_id"):
            self.children_by_parent[pid].append(entry)
        else:
            self.raw_sessions[entry["session_id"]] = entry


def _resolve_stores(
    home: Path,
    store_specs: list[str] | None,
    account_homes: Iterable[tuple[str, Path]],
    discovery_errors: defaultdict[str, dict[str, OSError]],
    session_subdirs: SessionSubdirs = HARNESS_SESSION_SUBDIRS,
) -> tuple[dict[str, list[Path]] | None, str | None]:
    stores = default_harness_stores(home, discovery_errors, session_subdirs)
    for h, root in account_homes:
        if _is_account_root(root, home):
            stores[h] += _expand_account_root(h, root, discovery_errors[h], session_subdirs)
    for spec in store_specs or []:
        if "=" not in spec:
            return None, f"invalid --store spec (expected harness=dir): {spec}"
        h, d = spec.split("=", 1)
        h_key = h.strip().lower()
        p = Path(d).expanduser()
        if not h_key or not p.is_dir():
            return None, f"invalid or missing --store directory: {spec}"
        resolved = p.resolve()
        dirs = [resolved]
        subdirs = session_subdirs.get(h_key, ())
        named = next((q for rel in subdirs for q in (p, resolved) if q.parts[-len(rel):] == rel), None)
        if named:
            # The spec names one session folder. Others the harness keeps beside it count too.
            dirs += [named.with_name(rel[-1]) for rel in subdirs]
        elif subdirs:
            probe_errors: dict[str, OSError] = {}
            found = _expand_account_root(h_key, resolved, probe_errors, session_subdirs)
            discovery_errors[h_key].update(probe_errors)
            if found or probe_errors:
                dirs = found
        stores.setdefault(h_key, []).extend(dirs)
    return _unique_stores(stores, discovery_errors), None


def _load_inherited_unread(unread_file: str | None) -> tuple[list[tuple[str, str]], set[str]]:
    inherited_raw: list[tuple[str, str]] = []
    inherited: set[str] = set()
    if unread_file:
        unread_text = Path(unread_file).expanduser().read_text(encoding="utf-8", errors="replace")
        for ln in unread_text.splitlines():
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            rp = safe_real(s)
            if rp not in inherited:
                inherited.add(rp)
                inherited_raw.append((s, rp))
    return inherited_raw, inherited


def _build_harness_status(store_count: int, found: int, error_count: int) -> dict[str, Any]:
    if store_count == 0 and error_count == 0:
        return {"status": "absent", "stores": 0, "found": 0}
    st_label = "searched" if error_count == 0 else ("partial" if found > 0 else "present_but_unread")
    return {"status": st_label, "stores": store_count, "found": found, **({"errors": error_count} if error_count else {})}


def _resolve_generic_parent_id(harness: str, fp: Path, ext_meta_parent: Any) -> str | None:
    if isinstance(ext_meta_parent, str) and ext_meta_parent:
        return ext_meta_parent
    if harness == "claude" and fp.parent.name == "subagents":
        return fp.parent.parent.name
    return None


def _record_if_unusable_transcript(
    ext: dict[str, Any], present_unread: list[dict[str, str]], *, path: str, harness: str,
    is_inherited: bool, record_malformed: bool, session_id: str | None = None,
) -> bool:
    if ext["total_lines"] == 0:
        reason = "empty_inherited_transcript" if is_inherited else None
    elif ext["parsed_records"] == 0:
        reason = "malformed_jsonl_transcript" if record_malformed else None
    else:
        return False
    if reason:
        row = {"path": path, "harness": harness, "reason": reason, **({"session_id": session_id} if session_id is not None else {})}
        present_unread.append(row)
    return True


def _make_session_entry(
    session_id: str, harness: str, real_file: str, parent_id: str | None, ext: dict[str, Any], **overrides: Any
) -> dict[str, Any]:
    return {"session_id": session_id, "harness": harness, "file": real_file, "parent_id": parent_id, "child_count": 0, "children": [], **ext, **overrides}


def _stat_reg_mtime(path: Path) -> float | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return st.st_mtime if stat.S_ISREG(st.st_mode) else None


def _read_agy_summaries(con: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    con.row_factory = sqlite3.Row
    cols = {r[1] for r in con.execute("PRAGMA table_info(conversation_summaries)")}
    want = [c for c in ("conversation_id", "last_modified_time", "workspace_uris", "parent_conversation_id") if c in cols]
    sel = ", ".join(want) if want else "*"
    rows = (dict(row) for row in con.execute(f"SELECT {sel} FROM conversation_summaries"))
    return {r["conversation_id"]: r for r in rows if isinstance(r.get("conversation_id"), str) and r["conversation_id"]}


def _collect_antigravity_sessions(
    state: _PrepareState, agy_stores: list[Path], discovery_errors: dict[str, OSError]
) -> None:
    for path, err in discovery_errors.items():
        state.present_unread.append({"path": path, "harness": "antigravity", "reason": f"read_error: {err}"})
    agy_found, agy_errors = 0, len(discovery_errors)
    for st in agy_stores:
        rows_meta: dict[str, dict[str, Any]] = {}
        db = st / "conversation_summaries.db"
        if db.is_file():
            try:
                rows_meta = _with_sqlite_ro(db, _read_agy_summaries)
            except (sqlite3.Error, OSError) as exc:
                agy_errors += 1
                state.present_unread.append({"path": str(db), "harness": "antigravity", "reason": f"sqlite_error: {exc}"})

        brain = st / "brain"
        brain_cids: set[str] = set()
        brain_listed = True
        if brain.is_dir():
            try:
                brain_cids = {d.name for d in brain.iterdir() if d.is_dir()}
            except OSError as exc:
                brain_listed = False
                agy_errors += 1
                state.present_unread.append({"path": str(brain), "harness": "antigravity", "reason": f"read_error: {exc}"})

        cids = set(rows_meta) | brain_cids
        store_entries: list[dict[str, Any]] = []
        root_candidates: list[tuple[str, str]] = []
        skipped_agy: list[tuple[str, Path, dict[str, Any]]] = []
        excluded_in_store = 0
        for cid in sorted(cids):
            rm = rows_meta.get(cid, {})
            tpath: Path | None = None
            t_mtime: float | None = None
            logs = brain / cid / ".system_generated" / "logs"
            full_p = logs / "transcript_full.jsonl"
            if not brain_listed or cid in brain_cids:
                for cand in (logs / "transcript.jsonl", full_p):
                    if (mtime := _stat_reg_mtime(cand)) is not None:
                        tpath, t_mtime = cand, mtime
                        break
            last_dt = parse_timestamp(rm.get("last_modified_time"))
            if t_mtime is not None:
                mt = datetime.fromtimestamp(t_mtime, timezone.utc)
                last_dt = mt if last_dt is None or mt > last_dt else last_dt
            real_t = safe_real(tpath) if (tpath and state.inherited) else ""
            is_inh = bool(real_t and real_t in state.inherited)
            if not is_inh and (last_dt is None or last_dt < state.since_dt):
                if tpath is not None:
                    skipped_agy.append((cid, tpath, rm))
                continue
            state.discovered.add(cid)
            if tpath is None:
                if last_dt is None or last_dt <= state.until_dt:
                    state.present_unread.append(
                        {"path": str(st / "conversations" / f"{cid}.db"), "harness": "antigravity", "session_id": cid, "reason": AGY_NO_TRANSCRIPT_REASON}
                    )
                continue
            if not real_t:
                real_t = safe_real(tpath)
            if real_t in state.seen_files:
                continue
            state.seen_files.add(real_t)

            cwd = ""
            if isinstance(rm.get("workspace_uris"), str):
                try:
                    uris = json.loads(rm["workspace_uris"])
                    if isinstance(uris, list) and uris:
                        u0 = str(uris[0])
                        cwd = file_uri_to_path(u0) if u0.startswith("file://") else u0
                except json.JSONDecodeError:
                    pass
            eff_since = state.unbounded_since if is_inh else state.since_dt
            full_arg = full_p if (tpath != full_p and _stat_reg_mtime(full_p) is not None) else None
            allow_untimed = is_inh or (last_dt is not None and state.since_dt <= last_dt <= state.until_dt)
            try:
                ext = extract_antigravity_windowed(tpath, eff_since, state.until_dt, full_arg, allow_untimed=allow_untimed)
            except OSError as exc:
                agy_errors += 1
                state.present_unread.append({"path": real_t, "harness": "antigravity", "session_id": cid, "reason": f"read_error: {exc}"})
                continue
            if _record_if_unusable_transcript(
                ext, state.present_unread, path=real_t, harness="antigravity", is_inherited=is_inh, record_malformed=allow_untimed, session_id=cid
            ):
                continue
            state.read_antigravity_ids.add(cid)
            if not rm.get("parent_conversation_id"):
                root_candidates.append((ext.get("first_ts") or "9999", cid))
            if state.is_excluded(cid, "antigravity", ext["first_user_head"], real_t):
                excluded_in_store += 1
                continue
            if not is_inh and ext["in_window_steps"] == 0:
                continue
            agy_found += 1
            store_entries.append(
                _make_session_entry(cid, "antigravity", real_t, rm.get("parent_conversation_id"), ext, cwd=cwd, branch="")
            )

        if store_entries and skipped_agy:
            skipped_by_cid = {scid: (stpath, srm) for scid, stpath, srm in skipped_agy}
            to_check = (
                [scid for scid, _, _ in skipped_agy]
                if st.parent.name == "agy-sessions"
                else [e["parent_id"] for e in store_entries if e.get("parent_id") in skipped_by_cid]
            )
            checked_sk: set[str] = set()
            while to_check:
                scid = to_check.pop()
                if scid in checked_sk or scid not in skipped_by_cid:
                    continue
                checked_sk.add(scid)
                stpath, srm = skipped_by_cid[scid]
                try:
                    sparsed, sfirst_ts, shead = _probe_antigravity_header(stpath)
                except OSError:
                    continue
                if sparsed == 0:
                    continue
                spid = srm.get("parent_conversation_id")
                if not spid:
                    root_candidates.append((sfirst_ts or "9999", scid))
                if state.is_excluded(scid, "antigravity", shead, safe_real(stpath)):
                    excluded_in_store += 1
                elif isinstance(spid, str) and spid:
                    state.extra_parent_of[scid] = spid
                    if spid in skipped_by_cid:
                        to_check.append(spid)

        root_id: str | None = None
        if st.parent.name == "agy-sessions" and (len(store_entries) + excluded_in_store) > 1 and root_candidates:
            root_id = min(root_candidates)[1]
        for e in store_entries:
            pid = e["parent_id"] or (root_id if root_id and e["session_id"] != root_id else None)
            e["parent_id"] = pid
            state.place_session(e)
    state.harness_status["antigravity"] = _build_harness_status(len(agy_stores), agy_found, agy_errors)


def _collect_generic_sessions(
    state: _PrepareState, stores: dict[str, list[Path]], discovery_errors: defaultdict[str, dict[str, OSError]]
) -> list[tuple[str, Path]]:
    extra_harnesses = sorted(k for k in stores if k not in HARNESS_SESSION_SUBDIRS and k != "antigravity")
    skipped_generic: list[tuple[str, Path]] = []
    for harness in (*HARNESS_SESSION_SUBDIRS, *extra_harnesses):
        h_stores = stores.get(harness, [])
        found = 0
        h_errors: list[tuple[str, OSError]] = list(discovery_errors[harness].items())
        for st in h_stores:
            for fp, real_f, fp_st in _iter_jsonl_entries(st, errors=h_errors):
                if harness == "grok" and fp.stem in GROK_NON_SESSION_STEMS:
                    continue
                if real_f in state.seen_files:
                    continue
                is_inh = real_f in state.inherited
                grok_id, grok_cwd, grok_branch, grok_active = _load_grok_summary_meta(fp)
                active_ts = grok_active.timestamp() if grok_active else fp_st.st_mtime
                if not is_inh and active_ts < state.since_ts:
                    skipped_generic.append((harness, fp))
                    continue
                state.seen_files.add(real_f)
                eff_since = state.unbounded_since if is_inh else state.since_dt
                allow_untimed = is_inh or (state.since_ts <= active_ts <= state.until_ts)
                try:
                    ext = extract_generic_jsonl_windowed(fp, eff_since, state.until_dt, allow_untimed=allow_untimed)
                except OSError as exc:
                    h_errors.append((real_f, exc))
                    continue
                file_sid = _file_session_id(fp)
                sid = grok_id or ext.get("canonical_id") or file_sid
                state.discovered.update((sid, file_sid))
                if _record_if_unusable_transcript(
                    ext, state.present_unread, path=real_f, harness=harness, is_inherited=is_inh, record_malformed=allow_untimed
                ):
                    continue
                if state.is_excluded(sid, harness, ext["first_user_head"], real_f, alias_id=file_sid):
                    continue
                if not is_inh and ext["in_window_steps"] == 0:
                    continue
                pid = _resolve_generic_parent_id(harness, fp, ext.get("meta_parent_id"))
                cwd, branch = grok_cwd or ext["cwd"], grok_branch or ext["branch"]
                state.place_session(_make_session_entry(sid, harness, real_f, pid, ext, cwd=cwd, branch=branch))
                found += 1
        for err_path, err_exc in h_errors:
            state.present_unread.append({"path": err_path, "harness": harness, "reason": f"read_error: {err_exc}"})
        state.harness_status[harness] = _build_harness_status(len(h_stores), found, len(h_errors))
    return skipped_generic


def _collect_inherited_sessions(state: _PrepareState) -> None:
    for raw_p, real_p in state.inherited_raw:
        if real_p in state.seen_files:
            continue
        p = Path(raw_p).expanduser()
        if _stat_reg_mtime(p) is None:
            state.present_unread.append({"path": raw_p, "harness": "inherited", "reason": "inherited_path_missing_or_purged"})
            continue
        if p.suffix.lower() != ".jsonl":
            state.present_unread.append({"path": raw_p, "harness": "inherited", "reason": "non_jsonl_inherited_path"})
            continue
        state.seen_files.add(real_p)
        try:
            if _is_antigravity_jsonl(p):
                sib_full = p.parent / "transcript_full.jsonl"
                full_arg = sib_full if sib_full.is_file() and safe_real(sib_full) != real_p else None
                ext = extract_antigravity_windowed(p, state.unbounded_since, state.until_dt, full_arg, allow_untimed=True)
                if p.parent.name == "logs" and p.parent.parent.name == ".system_generated" and p.parent.parent.parent.name:
                    sid = p.parent.parent.parent.name
                else:
                    sid = p.stem
                inh_harness = "antigravity"
                inh_cwd = inh_branch = ""
                inh_pid: str | None = None
            else:
                ext = extract_generic_jsonl_windowed(p, state.unbounded_since, state.until_dt, allow_untimed=True)
                grok_id, grok_cwd, grok_branch, _ = _load_grok_summary_meta(p)
                sid = grok_id or ext.get("canonical_id") or p.stem
                inh_harness = "inherited"
                inh_cwd = grok_cwd or ext["cwd"]
                inh_branch = grok_branch or ext["branch"]
                inh_pid = ext.get("meta_parent_id")
        except OSError as exc:
            state.present_unread.append({"path": raw_p, "harness": "inherited", "reason": f"read_error: {exc}"})
            continue
        state.discovered.update((sid, _file_session_id(p)))
        if _record_if_unusable_transcript(
            ext, state.present_unread, path=raw_p, harness=inh_harness, is_inherited=True, record_malformed=True
        ):
            continue
        if inh_harness == "antigravity":
            state.read_antigravity_ids.add(sid)
        inh_alias = None if inh_harness == "antigravity" else _file_session_id(p)
        if state.is_excluded(sid, inh_harness, ext["first_user_head"], real_p, alias_id=inh_alias):
            continue
        state.place_session(_make_session_entry(sid, inh_harness, real_p, inh_pid, ext, cwd=inh_cwd, branch=inh_branch))


def _prune_antigravity_stubs(state: _PrepareState) -> None:
    """Drop missing-transcript rows for conversations read elsewhere, and keep one row for each of the rest.

    Runs after every store and inherited path is read, so store order does not matter.
    """
    settled = set(state.read_antigravity_ids)
    kept: list[dict[str, str]] = []
    for row in state.present_unread:
        if row["harness"] == "antigravity" and row["reason"] == AGY_NO_TRANSCRIPT_REASON:
            if row["session_id"] in settled:
                continue
            settled.add(row["session_id"])
        kept.append(row)
    state.present_unread = kept


def _fold_session_ancestry(state: _PrepareState, skipped_generic: list[tuple[str, Path]]) -> None:
    base_excluded = state.exclude_ids | {e["session_id"] for e in state.excluded} | state.excluded_aliases
    all_children: list[dict[str, Any]] = []
    parent_of: dict[str, str] = dict(state.extra_parent_of)
    for pid, kids in state.children_by_parent.items():
        for k in kids:
            all_children.append(k)
            parent_of[k["session_id"]] = pid

    if skipped_generic and state.children_by_parent:
        skipped_entries = [(sh, sfp, _file_session_id(sfp)) for sh, sfp in skipped_generic]
        stem_index: dict[str, list[int]] = defaultdict(list)
        for idx, (_sh, _sfp, stem) in enumerate(skipped_entries):
            stem_index[stem].append(idx)
            for uid in UUID_RE.findall(stem):
                if uid != stem:
                    stem_index[uid].append(idx)

        pending_pids = [pid for pid in state.children_by_parent if pid not in state.raw_sessions and pid not in base_excluded]
        inspected_pids: set[str] = set()
        while pending_pids:
            want_pid = pending_pids.pop()
            if want_pid in inspected_pids or want_pid in state.raw_sessions or want_pid in base_excluded:
                continue
            inspected_pids.add(want_pid)
            cand_indices = stem_index.get(want_pid)
            if cand_indices is not None:
                candidates = [skipped_entries[i] for i in cand_indices]
            elif UUID_RE.fullmatch(want_pid):
                candidates = []
            else:
                candidates = [e for e in skipped_entries if want_pid in e[2]]
            for sh, sfp, stem in candidates:
                real_sf = safe_real(sfp)
                try:
                    scid, smpid, shead = _probe_generic_header(sfp)
                except OSError:
                    continue
                ssid = scid or stem
                if ssid != want_pid and stem != want_pid:
                    continue
                if state.is_excluded(ssid, sh, shead, real_sf, alias_id=stem):
                    base_excluded.update((ssid, stem, want_pid))
                else:
                    spid = _resolve_generic_parent_id(sh, sfp, smpid)
                    if spid and spid != want_pid:
                        parent_of[want_pid] = spid
                        if spid not in inspected_pids and spid not in state.raw_sessions and spid not in base_excluded:
                            pending_pids.append(spid)
                break

    def resolve_root(sid: str, direct_pid: str) -> tuple[str | None, bool]:
        visited: set[str] = {sid}
        cur = direct_pid
        while True:
            if cur in base_excluded:
                return None, True
            if cur in state.raw_sessions:
                return cur, False
            nxt = parent_of.get(cur)
            if nxt is None or nxt in visited:
                return cur, False
            visited.add(cur)
            cur = nxt

    orphans: list[dict[str, Any]] = []
    remaining_children: list[dict[str, Any]] = []
    for k in all_children:
        root, is_excl = resolve_root(k["session_id"], parent_of[k["session_id"]])
        if is_excl:
            state.excluded.append({"session_id": k["session_id"], "harness": k["harness"], "reason": "parent_excluded"})
            if k.get("harness") != "antigravity" and (kfile := k.get("file")):
                k_alias = _file_session_id(Path(kfile))
                if k_alias and k_alias != k["session_id"]:
                    state.excluded_aliases.add(k_alias)
        elif root is not None and root not in state.raw_sessions and parent_of[k["session_id"]] not in parent_of:
            orphans.append(k)
        else:
            remaining_children.append(k)

    for k in orphans:
        state.raw_sessions[k["session_id"]] = k

    for k in remaining_children:
        root, _ = resolve_root(k["session_id"], parent_of[k["session_id"]])
        if root is not None and root in state.raw_sessions:
            p = state.raw_sessions[root]
            p["children"].append(k)
            p["child_count"] = len(p["children"])
            p["error_count"] += k["error_count"]
            p["in_window_steps"] += k["in_window_steps"]
        else:
            state.raw_sessions[k["session_id"]] = k


def _run_prepare(
    args: argparse.Namespace, home: Path, out_dir: Path, out_fd: int, since_dt: datetime, until_dt: datetime
) -> int:
    orca_dirs = _orca_data_dirs(home)
    orca_journal = _load_orca_journal(orca_dirs, since_dt, until_dt)
    discovery_errors: defaultdict[str, dict[str, OSError]] = defaultdict(dict)
    stores, store_err = _resolve_stores(home, args.store, orca_journal.account_homes(), discovery_errors)
    if store_err is not None or stores is None:
        return _fail_json(store_err or "invalid --store configuration")

    inherited_raw, inherited = _load_inherited_unread(args.unread_file)
    state = _PrepareState(
        since_dt,
        until_dt,
        set(args.exclude_session or []),
        {safe_real(p) for p in (args.exclude_path or [])},
        inherited_raw,
        inherited,
    )

    _collect_antigravity_sessions(state, stores.get("antigravity", []), discovery_errors["antigravity"])
    skipped_generic = _collect_generic_sessions(state, stores, discovery_errors)
    _collect_inherited_sessions(state)
    _prune_antigravity_stubs(state)

    codex_arch = home / ".codex" / "archived_sessions"
    if codex_arch.is_dir():
        try:
            has_arch = any(codex_arch.iterdir())
        except OSError as exc:
            state.harness_status["codex_archived"] = {"status": "present_but_unread", "reason": f"read_error: {exc}"}
        else:
            if has_arch:
                state.harness_status["codex_archived"] = {"status": "present_but_unread", "reason": "archived_sessions directory non-empty"}

    _fold_session_ancestry(state, skipped_generic)

    excluded_ids = {e["session_id"] for e in state.excluded} | state.excluded_aliases
    eligible = list(state.raw_sessions.values())
    journal = cross_check_orca_journal(
        orca_dirs,
        since_dt,
        until_dt,
        state.discovered,
        state.exclude_ids | excluded_ids,
        eligible_sessions=eligible,
        preloaded=orca_journal,
    )
    for s in eligible:
        s["has_signal"] = session_has_signal(s)
        s["rendered"] = render_session_block(s) if s["has_signal"] else ""

    batches = write_batch_bundles(eligible, out_dir, out_fd, args.max_batch_chars, args.chunk_bytes, args.chunk_lines)

    counts = {
        "eligible_parent_sessions": len(eligible),
        "eligible_child_sessions": sum(s["child_count"] for s in eligible),
        "signal_parent_sessions": sum(1 for s in eligible if s["has_signal"]),
        "clean_parent_sessions": sum(1 for s in eligible if not s["has_signal"]),
        "sessions_with_errors": sum(1 for s in eligible if s["error_count"] > 0),
        "total_in_window_errors": sum(s["error_count"] for s in eligible),
        "excluded_count": len(state.excluded),
        "present_unread_count": len(state.present_unread),
        "batch_count": len(batches),
        "total_bundle_chars": sum(b["total_chars"] for b in batches),
    }
    window_info = {"since_utc": iso_utc(since_dt), "until_utc": iso_utc(until_dt)}
    excluded_summary = dict(Counter(e["reason"] for e in state.excluded))
    inv_path = out_dir / "inventory.json"
    _write_private_text(
        out_fd,
        "inventory.json",
        json.dumps(
            {
                "generated_at_utc": iso_utc(utc_now()),
                "window": window_info,
                "harness_status": state.harness_status,
                "counts": counts,
                "orca_journal_crosscheck": journal,
                "present_unread": state.present_unread,
                "untimed_only_sessions": sorted(s["session_id"] for s in eligible if s.get("time_coverage") == "file_mtime_only"),
                "excluded_summary": excluded_summary,
                "batches": batches,
            },
            indent=2,
        ),
    )
    print(
        json.dumps(
            {
                "inventory_path": str(inv_path),
                "window": window_info,
                "harness_status": state.harness_status,
                "counts": counts,
                "orca_journal_crosscheck": {
                    "status": journal["status"],
                    "in_window_sessions": journal["in_window_sessions"],
                    "matched": journal["matched"],
                    "unmatched_count": journal["unmatched_count"],
                    "unmatched_sample": journal["unmatched"][:10],
                    "unmatched_truncated": len(journal["unmatched"]) > 10,
                    "failed_turn_sessions": journal["failed_turn_sessions"],
                    "failed_turns_count": journal["failed_turns_count"],
                    "unattached_failed_count": journal["unattached_failed_count"],
                    "unattached_failed_sample": journal["unattached_failed"][:10],
                    "unattached_failed_truncated": len(journal["unattached_failed"]) > 10,
                },
                "present_unread_sample": state.present_unread[:10],
                "present_unread_truncated": len(state.present_unread) > 10,
                "excluded_summary": excluded_summary,
                "batches": batches,
            },
            separators=(",", ":"),
        )
    )
    return 0


class _Transcript(NamedTuple):
    harness: str
    session_id: str
    path: Path
    activity_ts: float
    parent_id: str | None = None


class _CardEvidence(NamedTuple):
    """What one transcript row shows about a card: its answer was `read`, it was still `open`, or it is `unclear`."""

    at: datetime
    order: int
    state: str
    via: str
    transcript: _Transcript


def _card_created_at(card_id: str) -> datetime | None:
    """Creation time from a version 7 UUID, whose first 48 bits are milliseconds since 1970. None for other versions."""
    return parse_timestamp(int(card_id.replace("-", "")[:12], 16) / 1000) if card_id[14] == "7" else None


def _agy_transcripts(store: Path, errors: list[tuple[str, OSError | sqlite3.Error]]) -> Iterator[_Transcript]:
    """Each conversation's fullest transcript. The compact one can cut a long tool result short."""
    summaries: dict[str, dict[str, Any]] = {}
    db = store / "conversation_summaries.db"
    try:
        if db.is_file():
            summaries = _with_sqlite_ro(db, _read_agy_summaries)
    except (sqlite3.Error, OSError) as exc:
        errors.append((str(db), exc))
    list_errors: dict[str, OSError] = {}
    for cid in _list_dir(store / "brain", list_errors):
        logs = store / "brain" / cid / ".system_generated" / "logs"
        for path in (logs / "transcript_full.jsonl", logs / "transcript.jsonl"):
            try:
                st = path.stat()
            except (FileNotFoundError, NotADirectoryError):
                continue
            except OSError as exc:
                errors.append((str(path), exc))
                break
            yield _Transcript("antigravity", cid, path, st.st_mtime, summaries.get(cid, {}).get("parent_conversation_id"))
            break
    errors.extend(list_errors.items())


def _all_transcripts(
    stores: dict[str, list[Path]], errors: list[tuple[str, OSError | sqlite3.Error]]
) -> Iterator[_Transcript]:
    seen: set[str] = set()
    for harness, dirs in stores.items():
        if harness == "antigravity":
            for store in dirs:
                yield from _agy_transcripts(store, errors)
            continue
        walk_errors: list[tuple[str, OSError]] = []
        for root in dirs:
            for path, real, st in _iter_jsonl_entries(root, walk_errors):
                if real in seen or (harness == "grok" and path.stem in GROK_NON_SESSION_STEMS):
                    continue
                seen.add(real)
                active = _load_grok_summary_meta(path)[3]
                yield _Transcript(harness, _file_session_id(path), path, max(st.st_mtime, active.timestamp() if active else 0))
        errors.extend(walk_errors)


def _tool_text(content: Any) -> str:
    if isinstance(content, dict):
        content = content.get("content")
    if isinstance(content, list):
        return "\n".join(str(b["text"]) for b in content if isinstance(b, dict) and isinstance(b.get("text"), str))
    return content if isinstance(content, str) else ""


def _message_blocks(obj: dict[str, Any], msg: dict[str, Any]) -> list[Any]:
    """Content blocks of a real message row. Claude also saves undated copies of messages under other row types."""
    blocks = msg.get("content")
    return blocks if isinstance(blocks, list) and obj.get("type") in ("user", "assistant", "message", None) else []


def _iter_tool_calls(obj: dict[str, Any], msg: dict[str, Any], payload: dict[str, Any]) -> Iterator[tuple[Any, Any, Any]]:
    """(call ID, tool name, arguments) for each tool call in a row of any supported harness.

    Antigravity's calls have no ID, but their results take the step numbers that follow the call's, in order.
    """
    for blk in _message_blocks(obj, msg):
        if isinstance(blk, dict) and blk.get("type") in ("tool_use", "toolCall"):
            yield blk.get("id"), blk.get("name"), blk.get("input") or blk.get("arguments")
    calls = obj.get("tool_calls")
    step = obj.get("step_index")
    for pos, call in enumerate(calls if isinstance(calls, list) else [], start=1):
        if isinstance(call, dict):
            call_id = step + pos if isinstance(step, int) else call.get("id")
            yield call_id, call.get("name"), call.get("args") or call.get("arguments")
    if payload.get("type") == "function_call":
        yield payload.get("call_id"), payload.get("name"), payload.get("arguments")
    item = _as_dict(payload.get("item"))
    if payload.get("type") == "item_completed" and item.get("type") == "McpToolCall":
        yield item.get("id"), item.get("tool"), item.get("arguments")


def _iter_tool_results(obj: dict[str, Any], msg: dict[str, Any], payload: dict[str, Any]) -> Iterator[tuple[Any, str]]:
    """(call ID, text) for each tool result in a row, with the IDs that _iter_tool_calls gives."""
    if msg.get("role") == "toolResult":
        yield msg.get("toolCallId"), _tool_text(msg.get("content"))
    for blk in _message_blocks(obj, msg):
        if isinstance(blk, dict) and blk.get("type") == "tool_result":
            yield blk.get("tool_use_id"), _tool_text(blk.get("content"))
    if obj.get("type") == "tool_result":
        yield obj.get("tool_call_id"), _tool_text(obj.get("content"))
    if payload.get("type") == "function_call_output":
        yield payload.get("call_id"), _tool_text(payload.get("output"))
    item = _as_dict(payload.get("item"))
    if payload.get("type") == "item_completed" and item.get("type") == "McpToolCall":
        yield item.get("id"), _tool_text(item.get("result"))
    if "step_index" in obj and obj.get("type") not in ("USER_INPUT", "PLANNER_RESPONSE", "SYSTEM_MESSAGE"):
        yield obj["step_index"], _tool_text(obj.get("content"))


def _json_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return {}
    return _as_dict(value)


def _loop_answer_arguments(name: Any, arguments: Any) -> dict[str, Any] | None:
    """Arguments of a loop.answer call, made directly or through a wrapper tool. None for any other call."""
    args = _json_dict(arguments)
    if isinstance(name, str) and LOOP_ANSWER_TOOL_RE.fullmatch(name):
        return args
    if any(isinstance(v := args.get(k), str) and LOOP_ANSWER_TOOL_RE.fullmatch(v) for k in WRAPPED_TOOL_NAME_KEYS):
        return next((inner for k in WRAPPED_ARGUMENT_KEYS if (inner := _json_dict(args.get(k)))), {})
    return None


def _loop_items(text: str) -> list[Any] | None:
    """Rows of a loop.answer result, or None when the text holds no complete one."""
    start = LOOP_ITEMS_RE.search(text)
    try:
        items = json.JSONDecoder().raw_decode(text, start.start())[0]["items"] if start else None
    except json.JSONDecodeError:
        return None
    return items if isinstance(items, list) else None


def _saved_results_dirs(transcript: _Transcript) -> list[str]:
    """Real folders where the harness saves this session's large tool results."""
    path = Path(os.path.realpath(transcript.path))
    if transcript.harness == "antigravity":
        return [str(path.parent.parent / "steps")]
    if transcript.harness == "claude":  # a subagent's results are saved with its parent session's
        sessions = [path.with_suffix(""), *(p.parent for p in path.parents if p.name == "subagents")]
        return [str(session / "tool-results") for session in sessions]
    return []


def _read_saved_result(target: str, allowed_dirs: Sequence[str]) -> str | None:
    """Text of a saved tool result, or None when it is gone, too large, or not a plain file in an allowed folder.

    The path comes from transcript text, so it is only a claim about where the result is.
    """
    target = target.rstrip(" .")
    named = file_uri_to_path(target) if target.startswith("file://") else target
    for candidate in dict.fromkeys((named, SAVED_RESULT_SIZE_RE.sub("", named))):
        try:
            folder = os.path.realpath(os.path.dirname(candidate))
            if not any(folder == d or folder.startswith(d + os.sep) for d in allowed_dirs):
                continue
            path = Path(folder, os.path.basename(candidate))
            before = path.lstat()
            if not stat.S_ISREG(before.st_mode):  # a link, or a pipe that would hang the open
                continue
            with path.open("rb") as fh:
                if not os.path.samestat(before, os.fstat(fh.fileno())):  # swapped since the check
                    continue
                data = fh.read(MAX_SAVED_RESULT_BYTES + 1)
        except (OSError, ValueError):
            continue
        return data.decode("utf-8", errors="replace") if len(data) <= MAX_SAVED_RESULT_BYTES else None
    return None


def _answer_result_states(
    text: str, wanted: set[str], could_return: set[str], saved_dirs: Sequence[str]
) -> Iterator[tuple[str, str]]:
    """(card ID, state) for each wanted card in one loop.answer result, given the wanted cards its call could return."""
    start = LOOP_ITEMS_RE.search(text)
    # Only a notice ahead of the rows is the harness's own. Any later one is part of a card.
    saved = SAVED_RESULT_RE.search(text[: start.start()] if start else text)
    items = _loop_items((_read_saved_result(saved.group(1), saved_dirs) or "") if saved else text)
    if items is None:
        # The answer may be in the part that is missing. Any other text is an error, which returned no answer.
        if saved or start:
            yield from ((cid, "unclear") for cid in sorted(could_return))
        return
    for row in items:
        card = _as_dict(_as_dict(row).get("item")) or _as_dict(row)
        cid = str(card.get("id")).lower()
        if cid in wanted:
            if card.get("state") == "answered" and card.get("answer"):
                yield cid, "read"
            elif card.get("state") == "open":
                yield cid, "open"


def _woken_for(text: str, wanted: set[str]) -> set[str]:
    if not text.startswith(LOOP_WAKE_PREFIX):
        return set()
    listener = LOOP_WAKE_LISTENER_RE.match(text, len(LOOP_WAKE_PREFIX))
    ids = [listener.group(1)] if listener else LOOP_WAKE_ANSWERED_RE.findall(text)
    return {c.lower() for c in ids} & wanted


def _unclear(at: datetime | None, cards: set[str]) -> Iterator[tuple[str, str, str, datetime | None]]:
    """Evidence from a loop.answer call whose result was never recorded: it may have returned any of these cards."""
    return ((cid, "unclear", "loop.answer", at) for cid in sorted(cards))


def _scan_card_evidence(transcript: _Transcript, wanted: set[str]) -> Iterator[tuple[str, str, str, datetime | None]]:
    """(card ID, state, how it arrived, time or None) for each row of a transcript that bears on a wanted card."""
    # loop.answer calls with no result yet: when each was made, and the cards it could return
    awaiting: dict[str | int, tuple[datetime | None, set[str]]] = {}
    saved_dirs = _saved_results_dirs(transcript)
    with transcript.path.open("rb") as fh:
        for raw in fh:
            # Parsing every row is too slow, so skip those that hold no marker and no awaited call's ID.
            if not any(m in raw for m in LOOP_ROW_MARKERS) and not any(
                isinstance(c, int) or c.encode() in raw for c in awaiting
            ):
                continue
            try:
                obj = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(obj, dict):
                continue
            msg, payload = _as_dict(obj.get("message")), _as_dict(obj.get("payload"))
            at = parse_timestamp(obj.get("timestamp") or obj.get("created_at") or obj.get("time"))
            if transcript.harness == "antigravity":
                user_texts = [_extract_agy_user_body(obj) or ""] if obj.get("type") == "USER_INPUT" else []
                if isinstance(step := obj.get("step_index"), int):
                    # Steps only count up, so an earlier step's result is never coming.
                    for call_id in [c for c in awaiting if isinstance(c, int) and c < step]:
                        yield from _unclear(*awaiting.pop(call_id))
            else:
                user_texts = [_clean_generic_user_text(t) for t in _iter_generic_user_preview_texts(obj, obj.get("type"), msg, payload)]
            for text in user_texts:
                for cid in _woken_for(text, wanted):
                    yield cid, "read", "wake", at
            for call_id, name, arguments in _iter_tool_calls(obj, msg, payload):
                params = _loop_answer_arguments(name, arguments)
                if params is None:
                    continue
                if params.get("id"):
                    could_return = {str(params["id"]).lower()} & wanted
                else:
                    # Without an ID the call returns any of the caller's outcomes so far.
                    latest = at + LOOP_WAIT_ALLOWANCE if at else None
                    could_return = {c for c in wanted if latest is None or (_card_created_at(c) or latest) <= latest}
                if isinstance(call_id, (str, int)):
                    awaiting[call_id] = (at, could_return)
                else:  # Cursor gives calls no ID, and never records their results
                    yield from _unclear(at, could_return)
            for call_id, text in _iter_tool_results(obj, msg, payload):
                if call_id in awaiting:
                    for cid, card_state in _answer_result_states(text, wanted, awaiting.pop(call_id)[1], saved_dirs):
                        yield cid, card_state, "loop.answer", at
    for call_id in awaiting:
        yield from _unclear(*awaiting[call_id])


def _belongs_to_audit(transcript: _Transcript, transcripts: Sequence[_Transcript], exclude_ids: set[str]) -> bool:
    """True when the session or any session above it is this audit, an earlier one, or excluded by ID."""
    seen: set[Path] = set()
    cur: _Transcript | None = transcript
    while cur is not None and cur.path not in seen:
        seen.add(cur.path)
        parent = cur.parent_id
        sid = cur.session_id
        if cur.harness == "antigravity":
            _, _, head = _probe_antigravity_header(cur.path)
            store = cur.path.parents[4]
            if not parent and store.parent.name == "agy-sessions":
                # Each of these stores holds one session tree, rooted at its earliest conversation.
                tree = [t for t in transcripts if t.harness == "antigravity" and t.path.parents[4] == store]
                parent = min((_probe_antigravity_header(t.path)[1] or "9999", t.session_id) for t in tree)[1]
        else:
            canonical_id, meta_parent, head = _probe_generic_header(cur.path)
            sid = canonical_id or sid
            parent = _resolve_generic_parent_id(cur.harness, cur.path, meta_parent)
        if {cur.session_id, parent} & exclude_ids or detect_exclusion_reason(sid, head, exclude_ids, set(), ""):
            return True
        cur = next(
            (t for t in transcripts if t.harness == transcript.harness and parent and (t.session_id == parent or parent in UUID_RE.findall(t.session_id))),
            None,
        )
    return False


def cmd_check_card_reads(args: argparse.Namespace) -> int:
    requested = list(dict.fromkeys(c.strip().lower() for c in args.card_ids.split(",") if c.strip()))
    if not requested or not all(UUID_RE.fullmatch(c) for c in requested):
        return _fail_json("--card-ids must be a comma-separated list of Loop card IDs")
    since_dt = parse_timestamp(args.since)
    if args.since and since_dt is None:
        return _fail_json(f"invalid --since timestamp: {args.since}")
    created = {c: _card_created_at(c) for c in requested}
    too_old = [c for c in requested if since_dt and (made := created[c]) and made < since_dt]
    cards = [c for c in requested if c not in too_old]
    try:
        reads, latest, reasons, searched = _find_card_reads(args, set(cards), [created[c] for c in cards])
    except (OSError, ValueError) as exc:
        return _fail_json(str(exc))
    rows = [
        {
            "id": c,
            "answer_read": c in reads,
            "read_by": reads.get(c),
            # Hosts compare these, since one host can see a card reopened after another read its answer.
            **{f"latest_{state}_at": iso_utc_ms(at) if (at := latest.get((c, state))) else None for state in ("read", "open")},
        }
        for c in cards
    ]
    shown = reasons[:MAX_INCOMPLETE_REASONS]
    if len(reasons) > len(shown):
        shown.append(f"{len(reasons) - len(shown)} more")
    print(
        json.dumps(
            {
                "complete": not reasons,
                "incomplete_reasons": shown,
                "transcripts_searched": searched,
                "cards": rows,
                "created_before_since": too_old,
            },
            separators=(",", ":"),
        )
    )
    return 0


def _find_card_reads(
    args: argparse.Namespace, wanted: set[str], created: Sequence[datetime | None]
) -> tuple[dict[str, dict[str, str]], dict[tuple[str, str], datetime], list[str], int]:
    """Who read each card's answer, when each (card, state) was last seen, why the search was incomplete, and how
    many transcripts it covered."""
    if not wanted:
        return {}, {}, [], 0
    home = Path(args.home_dir).expanduser().resolve() if args.home_dir else Path.home()
    known = [c for c in created if c is not None]
    # A transcript last written before the oldest card existed cannot hold an answer to any of them.
    floor = min(known).timestamp() if len(known) == len(created) else 0.0
    journal = _load_orca_journal(_orca_data_dirs(home), utc_now(), utc_now())
    reasons = [f"Orca session journal: {e}" for e in journal.errors]
    discovery_errors: defaultdict[str, dict[str, OSError]] = defaultdict(dict)
    stores, store_err = _resolve_stores(home, args.store, journal.account_homes(), discovery_errors, CARD_SEARCH_SUBDIRS)
    if stores is None:
        raise ValueError(store_err)
    errors: list[tuple[str, OSError | sqlite3.Error]] = [e for by_path in discovery_errors.values() for e in by_path.items()]
    transcripts = list(_all_transcripts(stores, errors))

    exclude_ids = set(args.exclude_session or [])
    evidence: dict[str, list[_CardEvidence]] = defaultdict(list)
    searched = order = 0
    for transcript in transcripts:
        if transcript.activity_ts < floor:
            continue
        searched += 1
        undated = datetime.fromtimestamp(transcript.activity_ts, timezone.utc)
        try:
            found = list(_scan_card_evidence(transcript, wanted))
            if found and _belongs_to_audit(transcript, transcripts, exclude_ids):
                continue
        except OSError as exc:
            errors.append((str(transcript.path), exc))
            continue
        for cid, card_state, via, at in found:
            order += 1
            evidence[cid].append(_CardEvidence(at or undated, order, card_state, via, transcript))

    reads: dict[str, dict[str, str]] = {}
    latest: dict[tuple[str, str], datetime] = {}
    unclear: dict[Path, list[str]] = defaultdict(list)
    for cid, rows in evidence.items():
        # The latest row decides: a card seen open after it was read was reopened, which retracts that answer.
        last: _CardEvidence | None = None
        for row in sorted(rows, key=lambda r: (r.at, r.order)):
            latest[cid, row.state] = row.at
            if row.state != "unclear" or last is None or last.state != "read":
                last = row
        if last is not None and last.state == "read":
            t = last.transcript
            reads[cid] = {"session_id": t.session_id, "harness": t.harness, "via": last.via, "at_utc": iso_utc(last.at)}
        elif last is not None and last.state == "unclear":
            unclear[last.transcript.path].append(cid)
    for path, cids in unclear.items():
        named = f"card {cids[0]}" if len(cids) == 1 else f"{len(cids)} cards"
        reasons.append(f"{named}: {path} records a loop.answer call without its full result")
    reasons += [f"{path}: {exc}" for path, exc in dict(errors).items()]
    return reads, latest, reasons, searched


def build_parser() -> argparse.ArgumentParser:
    doc_first = (__doc__ or "Sessions audit preparation helper.").splitlines()[0]
    parser = argparse.ArgumentParser(description=doc_first)
    sub = parser.add_subparsers(dest="command", required=True)

    p_hist = sub.add_parser("history", help="Summarize run history & index 100%% of decisions.md")
    p_hist.add_argument("--history-dir", default=str(Path.home() / ".local" / "state" / "automation-runs"))
    p_hist.add_argument("--slug", default="sessions-audit")
    p_hist.add_argument("--out", required=True)
    p_hist.add_argument("--recent-reports", type=int, default=3)
    p_hist.add_argument("--recent-days", type=int, default=21)
    p_hist.add_argument("--max-brief-decisions", type=int, default=25)
    p_hist.add_argument("--max-reopen-guards", type=int, default=40)
    p_hist.set_defaults(func=cmd_history)

    p_q = sub.add_parser("query-decisions", help="Query decisions-index.json without loading decisions.md")
    p_q.add_argument("--index", required=True)
    p_q.add_argument("--query", default="")
    p_q.add_argument("--card-id", default="")
    p_q.add_argument("--check-card-ids", default="")
    p_q.add_argument("--disposition", default="")
    p_q.add_argument("--limit", type=int, default=20)
    p_q.set_defaults(func=cmd_query_decisions)

    p_prep = sub.add_parser("prepare", help="Discover, window-slice, and bundle local sessions")
    p_prep.add_argument("--since", required=True)
    p_prep.add_argument("--until", default=None)
    p_prep.add_argument("--out", required=True)
    p_prep.add_argument("--home-dir", default=None)
    p_prep.add_argument("--store", action="append")
    p_prep.add_argument("--exclude-session", action="append")
    p_prep.add_argument("--exclude-path", action="append")
    p_prep.add_argument("--unread-file", default=None)
    p_prep.add_argument("--max-batch-chars", type=int, default=320000)
    p_prep.add_argument("--chunk-bytes", type=int, default=38000)
    p_prep.add_argument("--chunk-lines", type=int, default=650)
    p_prep.set_defaults(func=cmd_prepare)

    p_cards = sub.add_parser("check-card-reads", help="Report which Loop cards had their answer read on this host")
    p_cards.add_argument("--card-ids", required=True, help="comma-separated Loop card IDs")
    p_cards.add_argument("--since", default=None, help="name, but do not check, cards created before this UTC time")
    p_cards.add_argument("--home-dir", default=None)
    p_cards.add_argument("--store", action="append")
    p_cards.add_argument("--exclude-session", action="append")
    p_cards.set_defaults(func=cmd_check_card_reads)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
