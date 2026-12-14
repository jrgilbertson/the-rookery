#!/usr/bin/env python3
"""Deterministic read-only preparation helper for Sessions audit runs.

Moves deterministic run-history indexing, multi-harness session discovery,
Orca session-journal cross-checking, UTC window slicing, and signal-focused
batch bundling out of ad-hoc agent turns. Operational drift checks remain
with the audit agent directly.

Subcommands:
  history          Index shared run history (README, 100% of decisions.md,
                   recent reports) into a compact stdout summary + JSON index.
  query-decisions  Query decisions-index.json by keyword, disposition, or
                   Loop card UUID(s) without loading decisions.md.
  prepare          Discover local sessions across harnesses, cross-check Orca's
                   session journal, slice transcripts to the UTC window, and
                   pack signal-focused batch bundles for 2-turn mining.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import stat
from collections import Counter, defaultdict, deque
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname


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
URL_RE = re.compile(r"https?://\S+", re.I)
PLACEHOLDER_RE = re.compile(r"<[^>\n]+>")
REPO_SLUG_RE = re.compile(r"(?<![A-Za-z0-9_./-])([A-Za-z0-9][A-Za-z0-9_.-]{0,63}/[A-Za-z0-9][A-Za-z0-9_.-]{0,63})(?![A-Za-z0-9_./-])")
WS_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
RESERVED_WS_WORDS = frozenset(
    {
        "workspace",
        "workspaces",
        "loop",
        "personal",
        "repository",
        "repositories",
        "repo",
        "repos",
        "owner",
        "identity",
        "setting",
        "settings",
        "key",
        "value",
        "notes",
        "note",
        "target",
        "none",
        "tbd",
        "unknown",
        "missing",
        "null",
        "true",
        "false",
        "runs",
        "slug",
        "configured",
        "external",
        "stored",
        "see",
        "default",
        "primary",
        "secondary",
        "shared",
        "private",
        "public",
        "local",
        "host",
        "hosts",
    }
)
NON_REPO_PREFIXES = frozenset({"runs", "sessions-audit", "http", "https", "file", "tmp", "var", "etc", "home", "users", "usr", "opt"})
NON_REPO_SUFFIXES = (".md", ".json", ".jsonl", ".db", ".py", ".sh", ".txt", ".log", ".yaml", ".yml")
MAX_REPORT_UNREAD = 20
ASSISTANT_FRICTION_CLIP = 230
ASSISTANT_OUTCOME_CLIP = 150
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
    "Look back over an agent session in this repo",
)
EVAL_MARKERS = ("You are grading a skill evaluation", "promptfoo", "SKILL_EVAL_HARNESS")
GROK_NON_SESSION_STEMS = frozenset({"prompt_history", "chat_history", "rewind_points", "events", "updates"})


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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
    lines = [ln.strip() for ln in str(text or "").splitlines() if ln.strip() and not AGY_STAMP_RE.match(ln)]
    if not lines:
        return ""
    matched = [ln for ln in lines if ERROR_LINE_RE.search(ln)]
    return clip(" | ".join((matched or lines)[-2:]), cap)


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
    {"decisions-index.json", "history-brief.json", "inventory.json", "batches", "miners", "paired-result.txt", ".sqlite-snap"}
)


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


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


def _open_sqlite_ro_snapshot(db_path: Path, out_dir: Path, out_fd: int, snap_prefix: str) -> sqlite3.Connection:
    snap_fd = _open_private_subdir(out_fd, ".sqlite-snap")
    try:
        base_name = f"{snap_prefix}.db"
        _write_private_bytes(snap_fd, base_name, db_path.read_bytes())
        for suf in ("-wal", "-shm"):
            side = Path(f"{db_path}{suf}")
            try:
                if side.is_file():
                    _write_private_bytes(snap_fd, f"{base_name}{suf}", side.read_bytes())
            except OSError:
                pass
    finally:
        os.close(snap_fd)
    snap_db = out_dir / ".sqlite-snap" / f"{snap_prefix}.db"
    return sqlite3.connect(f"{snap_db.resolve().as_uri()}?mode=ro", uri=True)


def _is_valid_workspace_slug(raw: str) -> bool:
    tok = raw.strip().strip("`").strip()
    if not tok or not WS_SLUG_RE.fullmatch(tok):
        return False
    if UUID_RE.fullmatch(tok):
        return False
    low = tok.lower()
    if low in RESERVED_WS_WORDS or low.endswith(NON_REPO_SUFFIXES):
        return False
    return True


def _extract_repo_slug(text: str) -> str | None:
    cleaned = PLACEHOLDER_RE.sub(" ", URL_RE.sub(" ", text))
    for m in REPO_SLUG_RE.finditer(cleaned):
        cand = m.group(1)
        owner, name = cand.split("/", 1)
        if owner.lower() in NON_REPO_PREFIXES or name.lower().endswith(NON_REPO_SUFFIXES):
            continue
        return cand
    return None


def _extract_workspace_slug(text: str, *, exclude: set[str] | None = None, allow_bare: bool = True) -> str | None:
    excl = exclude or set()
    cleaned = PLACEHOLDER_RE.sub(" ", URL_RE.sub(" ", text))
    for tok in re.findall(r"`([^`\n]+)`", cleaned):
        t = tok.strip()
        if t not in excl and _is_valid_workspace_slug(t):
            return t
    if not allow_bare:
        return None
    stripped = re.sub(r"^[-*+]\s+", "", cleaned).strip()
    if stripped and stripped not in excl and _is_valid_workspace_slug(stripped):
        return stripped
    m_lead = re.match(r"^([A-Za-z0-9][A-Za-z0-9_.-]{0,63})(?:\s*\([^)\n]*\))?$", stripped)
    if m_lead and m_lead.group(1) not in excl and _is_valid_workspace_slug(m_lead.group(1)):
        return m_lead.group(1)
    return None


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


def _classify_readme_heading(heading_text: str) -> str:
    low = heading_text.lower()
    if ("owner" in low or "answeredby" in low or "identity" in low) and "workspace" not in low:
        if "loop" in low or "identity" in low or "answeredby" in low:
            return "owner_identity"
    if "personal" in low and "workspace" in low:
        return "personal_workspace"
    if "workspace" in low or (("repository" in low or "repo" in low) and "loop" in low):
        return "repo_workspaces"
    return "none"


def parse_readme_loop_config(readme_text: str) -> dict[str, Any]:
    owner_ids: list[str] = []
    personal_workspaces: list[str] = []
    repo_workspaces: dict[str, str] = {}
    unparsed_mapping_lines: list[str] = []

    section = "none"
    fence_char = ""
    fence_len = 0
    table_mode = ""
    repo_col = -1
    ws_col = -1
    kv_key_col = -1
    kv_val_col = -1

    def add_owner(uid: str) -> bool:
        if uid not in owner_ids:
            owner_ids.append(uid)
        return True

    def add_personal(ws: str) -> bool:
        if ws not in personal_workspaces:
            personal_workspaces.append(ws)
        return True

    def add_repo(repo: str, ws: str) -> bool:
        repo_workspaces[repo] = ws
        return True

    def reset_table() -> None:
        nonlocal table_mode, repo_col, ws_col, kv_key_col, kv_val_col
        table_mode = ""
        repo_col = ws_col = kv_key_col = kv_val_col = -1

    for raw_line in readme_text.splitlines():
        fm = FENCE_LINE_RE.match(raw_line)
        if fm:
            marker = fm.group(1)
            if not fence_char:
                fence_char, fence_len = marker[0], len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len and not raw_line[fm.end() :].strip():
                fence_char, fence_len = "", 0
            continue
        if fence_char:
            continue

        s = raw_line.strip()
        if not s:
            reset_table()
            continue

        hm = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", s)
        if hm:
            reset_table()
            section = _classify_readme_heading(hm.group(1))
            continue

        if re.fullmatch(r"[-*_]{3,}", s):
            reset_table()
            continue

        cells = _split_table_row(s)
        if cells is None:
            reset_table()
        else:
            if _is_table_separator(cells):
                continue
            low_cells = [c.lower() for c in cells]
            if not table_mode:
                r_idx = next((i for i, c in enumerate(low_cells) if any(k in c for k in ("repository", "repo", "target"))), -1)
                w_idx = next((i for i, c in enumerate(low_cells) if "workspace" in c), -1)
                k_idx = next((i for i, c in enumerate(low_cells) if any(k in c for k in ("setting", "key", "field", "item"))), -1)
                v_idx = next((i for i, c in enumerate(low_cells) if "value" in c), -1)
                if r_idx >= 0 and w_idx >= 0 and r_idx != w_idx:
                    table_mode, repo_col, ws_col = "repo_ws", r_idx, w_idx
                    continue
                if k_idx >= 0 and v_idx >= 0 and k_idx != v_idx:
                    table_mode, kv_key_col, kv_val_col = "kv", k_idx, v_idx
                    continue
            if table_mode == "repo_ws":
                extracted = False
                if max(repo_col, ws_col) < len(cells):
                    repo = _extract_repo_slug(cells[repo_col])
                    ws = _extract_workspace_slug(cells[ws_col], exclude={repo} if repo else set())
                    if repo and ws:
                        extracted = add_repo(repo, ws)
                if not extracted:
                    unparsed_mapping_lines.append(clip(s, 140))
                continue
            if table_mode == "kv":
                extracted = False
                if max(kv_key_col, kv_val_col) < len(cells):
                    k_cell, v_cell = cells[kv_key_col], cells[kv_val_col]
                    k_low = k_cell.lower()
                    if ("owner" in k_low or "answeredby" in k_low or "identity" in k_low) and "workspace" not in k_low:
                        uids = UUID_RE.findall(v_cell)
                        if len(uids) == 1:
                            extracted = add_owner(uids[0])
                        elif len(uids) > 1:
                            unparsed_mapping_lines.append(clip(s, 140))
                            extracted = True
                    elif "personal" in k_low and "workspace" in k_low:
                        ws = _extract_workspace_slug(v_cell)
                        if ws:
                            extracted = add_personal(ws)
                    else:
                        repo = _extract_repo_slug(k_cell)
                        ws = _extract_workspace_slug(v_cell, exclude={repo} if repo else set())
                        if repo and ws:
                            extracted = add_repo(repo, ws)
                if not extracted:
                    unparsed_mapping_lines.append(clip(s, 140))
                continue

        low = s.lower()
        extracted = False

        if (
            section == "owner_identity"
            or (("owner" in low or "answeredby" in low or "identity" in low) and "loop" in low)
        ) and "workspace" not in low:
            uids = UUID_RE.findall(s)
            if len(uids) == 1:
                extracted = add_owner(uids[0])
            elif len(uids) > 1:
                unparsed_mapping_lines.append(clip(s, 140))
                extracted = True

        if "personal" in low and "workspace" in low:
            rhs_m = re.search(r"(?:->|=>|:|=)\s*(.+)$", s)
            ws = _extract_workspace_slug(rhs_m.group(1), allow_bare=True) if rhs_m else _extract_workspace_slug(s, allow_bare=False)
            if ws:
                extracted = add_personal(ws)
        elif section == "personal_workspace" and not extracted:
            rhs_m = re.search(r"(?:->|=>|:|=)\s*(.+)$", s)
            ws = _extract_workspace_slug(rhs_m.group(1) if rhs_m else s, allow_bare=True)
            if ws:
                extracted = add_personal(ws)

        if not extracted and (section == "repo_workspaces" or "workspace" in low):
            repo = _extract_repo_slug(s)
            if repo:
                after_repo = s[s.find(repo) + len(repo) :]
                rhs_m = re.search(r"(?:->|=>|:|=|\|)\s*(.+)$", after_repo)
                ws = (
                    _extract_workspace_slug(rhs_m.group(1), exclude={repo}, allow_bare=True)
                    if rhs_m
                    else _extract_workspace_slug(after_repo, exclude={repo}, allow_bare=False)
                )
                if ws:
                    extracted = add_repo(repo, ws)

        if extracted:
            continue
        if section != "none":
            unparsed_mapping_lines.append(clip(s, 140))
            continue
        has_keyword = (
            "workspace" in low
            or "loop identity" in low
            or "answeredby" in low
            or ("loop" in low and ("owner" in low or "identity" in low))
        )
        if not has_keyword:
            continue
        no_url = URL_RE.sub(" ", s)
        delim_m = re.search(r"(->|=>|:|=|\|)", no_url)
        if delim_m and no_url[: delim_m.start()].strip() and no_url[delim_m.end() :].strip():
            unparsed_mapping_lines.append(clip(s, 140))

    return {
        "owner_loop_ids": owner_ids,
        "personal_workspaces": personal_workspaces,
        "repo_workspaces": repo_workspaces,
        "has_owner_identity": bool(owner_ids),
        "has_workspace_mappings": bool(personal_workspaces or repo_workspaces),
        "unparsed_mapping_lines": unparsed_mapping_lines,
    }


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


def parse_decisions_markdown_with_diagnostics(text: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    records: list[dict[str, Any]] = []
    unparsed_lines: list[str] = []
    heading = date_cur = run_cur = ""
    sub_date = sub_run = ""
    seen_section = False

    def emit_record(
        raw_lines: list[str],
        *,
        rec_heading: str,
        rec_date: str,
        rec_run: str,
        explicit_title: str | None = None,
    ) -> None:
        cleaned = [p.strip() for p in raw_lines if p.strip()]
        if not cleaned:
            return
        full_text = "\n".join(cleaned)
        flat = " ".join(cleaned)
        if explicit_title is not None:
            title = clip(explicit_title.strip().strip("*"), 140)
            body = "\n".join(cleaned[1:]).strip()
            disp_pair = (_match_disposition(body, allow_delim=True) if body else None) or _match_disposition(
                explicit_title, allow_delim=True
            )
            summary = clip(flat, 220)
        else:
            first = cleaned[0]
            first_clean = DECISION_LIST_PREFIX_RE.sub("", first)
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
        run_m = RUN_FILE_TS_RE.search(flat)
        date_m = DATE_PREFIX_RE.search(flat)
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

    def emit_table_row(raw_line: str, cells: list[str], *, rec_heading: str, rec_date: str, rec_run: str) -> None:
        title_idx, title = _pick_table_title_cell(cells)
        flat = " | ".join(c.strip() for c in cells)
        other_cells = " | ".join(c.strip() for idx, c in enumerate(cells) if idx != title_idx)
        disp_pair = (_match_disposition(other_cells, allow_delim=True) if other_cells else None) or _match_disposition(
            flat, allow_delim=True
        )
        run_m = RUN_FILE_TS_RE.search(flat)
        date_m = DATE_PREFIX_RE.search(flat)
        records.append(
            {
                "date": date_m.group(1) if date_m else rec_date,
                "heading": rec_heading,
                "run_timestamp": run_m.group(1) if run_m else rec_run,
                "title": clip(title, 140),
                "disposition": disp_pair[0] if disp_pair else "recorded",
                "disposition_detail": disp_pair[1] if disp_pair else "",
                "loop_card_ids": sorted(set(UUID_RE.findall(flat))),
                "summary": clip(flat, 220),
                "text": raw_line.strip(),
            }
        )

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
        in_fence = False
        in_comment = False

        def flush_buf() -> None:
            nonlocal buf, pending_blank
            if buf:
                emit_record(buf, rec_heading=rec_heading, rec_date=rec_date, rec_run=rec_run)
                buf = []
            pending_blank = False

        for idx, line in enumerate(body_lines):
            s = line.strip()
            if in_comment:
                if "-->" in s:
                    in_comment = False
                continue
            if not s:
                if buf and not in_fence:
                    pending_blank = True
                continue
            if not in_fence and s.startswith("<!--"):
                if "-->" not in s:
                    in_comment = True
                continue
            if FENCE_LINE_RE.match(line):
                if buf:
                    buf.append(s)
                    pending_blank = False
                else:
                    unparsed_lines.append(clip(s, 140))
                in_fence = not in_fence
                continue
            if in_fence:
                if buf:
                    buf.append(s)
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
                if _is_table_separator(cells) or _next_line_is_table_sep(body_lines, idx):
                    continue
                emit_table_row(s, cells, rec_heading=rec_heading, rec_date=rec_date, rec_run=rec_run)
                continue
            if indent == 0 and (s.startswith(("- ", "* ")) or DECISION_ORDERED_RE.match(s)):
                flush_buf()
                buf = [s]
                pending_blank = False
                continue
            if buf:
                if indent > 0:
                    buf.append(s)
                    pending_blank = False
                    continue
                if not pending_blank:
                    buf.append(s)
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

        # Filter meaningful lines outside comments/fences to decide heading-as-record vs grouping heading.
        table_data_rows = 0
        ordered_items = 0
        top_bullets: list[str] = []
        prose_lines = 0
        in_fence = False
        in_comment = False
        in_item = False
        pending_blank = False
        meaningful_lines: list[str] = []

        for idx, line in enumerate(body_lines):
            s = line.strip()
            if in_comment:
                if "-->" in s:
                    in_comment = False
                continue
            if not s:
                if in_item and not in_fence:
                    pending_blank = True
                continue
            if not in_fence and s.startswith("<!--"):
                if "-->" not in s:
                    in_comment = True
                continue
            if FENCE_LINE_RE.match(line):
                in_fence = not in_fence
                meaningful_lines.append(s)
                if not in_item:
                    prose_lines += 1
                continue
            if in_fence:
                meaningful_lines.append(s)
                continue
            if DECISION_HR_RE.match(s):
                in_item = False
                pending_blank = False
                continue
            meaningful_lines.append(s)
            indent = len(line) - len(line.lstrip(" \t"))
            cells = _split_table_row(s)
            if indent == 0 and cells is not None:
                in_item = False
                pending_blank = False
                if not _is_table_separator(cells) and not _next_line_is_table_sep(body_lines, idx):
                    table_data_rows += 1
                continue
            if indent == 0 and DECISION_ORDERED_RE.match(s):
                ordered_items += 1
                in_item = True
                pending_blank = False
                continue
            if indent == 0 and s.startswith(("- ", "* ")):
                top_bullets.append(s)
                in_item = True
                pending_blank = False
                continue
            if in_item and (indent > 0 or not pending_blank):
                pending_blank = False
                continue
            in_item = False
            prose_lines += 1

        if not meaningful_lines:
            if UUID_RE.search(title_text) or _match_disposition(title_text, allow_delim=True):
                emit_record([title_text], rec_heading=heading, rec_date=eff_date, rec_run=eff_run, explicit_title=title_text)
            elif level == 3:
                if dm:
                    sub_date = dm.group(1)
                if rm:
                    sub_run = rm.group(1)
            return

        if table_data_rows > 0 or ordered_items > 0:
            parse_body_lines(body_lines, rec_heading=eff_heading, rec_date=eff_date, rec_run=eff_run, allow_preamble=False)
            return

        non_field_bullets = [b for b in top_bullets if not DECISION_FIELD_BULLET_RE.match(b)]
        if non_field_bullets:
            # Grouping heading containing distinct finding bullets; any stray prose still flags needs_raw_decisions_read.
            parse_body_lines(body_lines, rec_heading=eff_heading, rec_date=eff_date, rec_run=eff_run, allow_preamble=False)
            return

        # Per-finding heading block (prose and/or metadata field bullets).
        emit_record(
            [title_text, *meaningful_lines],
            rec_heading=heading,
            rec_date=eff_date,
            rec_run=eff_run,
            explicit_title=title_text,
        )

    # Top-level scan partitioning sections (`# `, `## `) and subheading blocks (`###`..`######`).
    section_lines: list[str] = []
    pending_sub: tuple[int, str, list[str]] | None = None
    top_in_fence = False
    top_in_comment = False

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
            if pending_sub is not None:
                pending_sub[2].append(line)
            else:
                section_lines.append(line)
            if "-->" in s:
                top_in_comment = False
            continue
        if not top_in_fence and s.startswith("<!--"):
            if pending_sub is not None:
                pending_sub[2].append(line)
            else:
                section_lines.append(line)
            if "-->" not in s:
                top_in_comment = True
            continue
        if FENCE_LINE_RE.match(line):
            top_in_fence = not top_in_fence
            if pending_sub is not None:
                pending_sub[2].append(line)
            else:
                section_lines.append(line)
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
        if pending_sub is not None:
            pending_sub[2].append(line)
        else:
            section_lines.append(line)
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


def parse_decisions_markdown(text: str) -> list[dict[str, Any]]:
    records, _ = parse_decisions_markdown_with_diagnostics(text)
    return records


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
            in_dedicated_unread = any(k in low for k in ("unread", "carry-forward", "carried forward", "outstanding"))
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
            if any(k in low for k in ("unread", "carry-forward", "carried forward", "outstanding")):
                in_dedicated_unread = True
            elif "drift" in low:
                section_kind = "drift"
                in_dedicated_unread = False
            else:
                in_dedicated_unread = False
            continue

        cells = _split_table_row(s)
        is_table_row = cells is not None and not _is_table_separator(cells)
        is_table_header = is_table_row and _next_line_is_table_sep(lines, idx)
        if is_table_row and is_table_header:
            continue
        is_bullet = s.startswith(("- ", "* "))

        if in_dedicated_unread:
            if (is_bullet or is_table_row) and not re.match(r"^[-*]\s+none\.?$", low):
                unread_lines.append(s)
            continue

        if in_coverage and (is_bullet or is_table_row) and any(
            k in low for k in ("unread", "carried forward", "carry-forward", "outstanding", "purged")
        ):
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
        print(json.dumps({"error": f"invalid --out directory: {exc}"}))
        return 1

    try:
        slug_dir = history_dir / args.slug
        readme_p, dec_p, runs_dir = history_dir / "README.md", slug_dir / "decisions.md", slug_dir / "runs"

        if readme_p.is_file():
            readme_text = readme_p.read_text(encoding="utf-8", errors="replace")
            readme_info = parse_readme_loop_config(readme_text)
            is_non_empty = bool(readme_text.strip())
            readme_info["readme_path"] = str(readme_p)
            readme_info["needs_raw_read"] = bool(
                is_non_empty
                and (
                    not readme_info["owner_loop_ids"]
                    or not readme_info["personal_workspaces"]
                    or not readme_info["repo_workspaces"]
                    or bool(readme_info["unparsed_mapping_lines"])
                )
            )
        else:
            readme_info = {
                "missing": True,
                "owner_loop_ids": [],
                "personal_workspaces": [],
                "repo_workspaces": {},
                "has_owner_identity": False,
                "has_workspace_mappings": False,
                "unparsed_mapping_lines": [],
                "readme_path": str(readme_p),
                "needs_raw_read": False,
            }

        decisions: list[dict[str, Any]] = []
        dec_bytes = 0
        dec_diag: dict[str, Any] = {
            "unparsed_line_count": 0,
            "unparsed_lines_sample": [],
            "unparsed_uuid_count": 0,
            "needs_raw_decisions_read": False,
        }
        try:
            d_raw = dec_p.read_bytes()
        except FileNotFoundError:
            d_raw = None
        if d_raw is not None:
            dec_bytes = len(d_raw)
            decisions, dec_diag = parse_decisions_markdown_with_diagnostics(d_raw.decode("utf-8", errors="replace"))

        all_card_ids = sorted({cid for rec in decisions for cid in rec["loop_card_ids"]})
        cutoff = (utc_now() - timedelta(days=args.recent_days)).strftime("%Y-%m-%d")
        recent_all = [_compact_decision_entry(r) for r in decisions if r["date"] and r["date"] >= cutoff]
        recent_entries = recent_all[-args.max_brief_decisions :] if args.max_brief_decisions > 0 else []

        guards_all = [_compact_decision_entry(r) for r in decisions if r["disposition"] in ("declined", "deferred")]
        reopen_guards_truncated = args.max_reopen_guards > 0 and len(guards_all) > args.max_reopen_guards
        reopen_guard_entries = guards_all[-args.max_reopen_guards :] if args.max_reopen_guards > 0 else guards_all

        run_files = sorted(runs_dir.glob("*.md")) if runs_dir.is_dir() else []
        newest_reports = [parse_report_summary(p) for p in reversed(run_files[-args.recent_reports :])]

        index_path = out_dir / "decisions-index.json"
        _write_private_text(
            out_fd,
            "decisions-index.json",
            json.dumps(
                {
                    "generated_at_utc": iso_utc(utc_now()),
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

        now = utc_now()
        brief = {
            "generated_at_utc": iso_utc(now),
            "default_24h_since_utc": iso_utc(now - timedelta(hours=24)),
            "readme": readme_info,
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
        print(json.dumps({"error": str(exc)}))
        return 1
    finally:
        os.close(out_fd)


def cmd_query_decisions(args: argparse.Namespace) -> int:
    index_path = Path(args.index).expanduser().resolve()
    try:
        data = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": f"index unreadable: {index_path} ({exc})"}))
        return 1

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


def default_harness_stores(home: Path) -> dict[str, list[Path]]:
    stores: dict[str, list[Path]] = {h: [] for h in ("claude", "codex", "antigravity", "cursor", "pi", "omp", "grok")}
    for h, rel in (
        ("claude", (".claude", "projects")),
        ("codex", (".codex", "sessions")),
        ("codex", (".config", "orca", "codex-runtime-home", "sessions")),
        ("antigravity", (".gemini", "antigravity-cli")),
        ("cursor", (".cursor", "projects")),
        ("pi", (".pi", "agent", "sessions")),
        ("omp", (".omp", "agent", "sessions")),
        ("grok", (".grok", "sessions")),
    ):
        cand = home.joinpath(*rel)
        if cand.is_dir():
            stores[h].append(cand)
    orca_claude = home / ".config" / "orca" / "claude-profiles"
    if orca_claude.is_dir():
        try:
            claude_profs = sorted(orca_claude.iterdir())
        except OSError:
            claude_profs = []
        for prof in claude_profs:
            cand = prof / "home" / ".claude" / "projects"
            if cand.is_dir():
                stores["claude"].append(cand)
    orca_agy = home / ".config" / "orca" / "agy-sessions"
    if orca_agy.is_dir():
        try:
            agy_children = sorted(orca_agy.iterdir())
        except OSError:
            agy_children = []
        for child in agy_children:
            if child.is_dir() and ((child / "conversation_summaries.db").is_file() or (child / "brain").is_dir()):
                stores["antigravity"].append(child)
    return stores


def detect_exclusion_reason(
    session_id: str, first_user_text: str, exclude_ids: set[str], exclude_paths: set[str], file_real: str
) -> str | None:
    if session_id in exclude_ids or file_real in exclude_paths:
        return "excluded_self_or_worker"
    head = (first_user_text or "")[:1200]
    if any(m in head for m in SELF_OR_RETRO_MARKERS):
        return "excluded_audit_or_miner"
    if any(m in head for m in EVAL_MARKERS):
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
) -> tuple[str, int, str]:
    if not events:
        return (f"[omitted {pre_window} pre-window steps before {iso_utc(since_dt)}]" if pre_window else ""), 0, ""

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
    last_preview = clip(SIG_PREFIX_RE.sub("", events[last_asst][1]), 140) if last_asst >= 0 else ""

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
        return text, friction_hits, last_preview
    return _truncate_mega_session(final, max_chars), friction_hits, last_preview


def _lookup_agy_full_errors(full_path: Path, wanted: set[int]) -> dict[int, str]:
    found: dict[int, str] = {}
    if not wanted:
        return found
    try:
        fh = full_path.open("r", encoding="utf-8", errors="replace")
    except OSError:
        return found
    with fh:
        for raw in fh:
            if not raw.strip():
                continue
            try:
                step = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(step, dict):
                continue
            idx = step.get("step_index")
            if not isinstance(idx, int) or idx not in wanted:
                continue
            content = str(step.get("error") or step.get("content") or "")
            found[idx] = _format_agy_exit_error(content, 200) or extract_error_excerpt(content, 200)
            if len(found) == len(wanted):
                break
    return found


def extract_antigravity_windowed(
    transcript_path: Path,
    since_dt: datetime,
    until_dt: datetime,
    full_path: Path | None,
    *,
    allow_untimed: bool = True,
) -> dict[str, Any]:
    pre_win = in_win = error_count = total_lines = parsed_records = malformed_lines = 0
    timed_total = timed_in_win = untimed_steps = 0
    first_preview = ""
    first_ts: datetime | None = None
    events: list[tuple[str, str, bool]] = []
    error_sigs: Counter[str] = Counter()
    tool_counts: Counter[str] = Counter()
    trunc_refs: list[tuple[int, int, str]] = []
    pending: list[str] = []

    def agy_failure(step: dict[str, Any]) -> str | None:
        if step.get("error") or step.get("status") in ("ERROR", "INVALID"):
            return extract_error_excerpt(step.get("error") or step.get("content") or "", 165)
        if step.get("type") != "GENERIC":
            return None
        return _format_agy_exit_error(str(step.get("content") or ""), 155)

    with transcript_path.open("r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            if not raw.strip():
                continue
            total_lines += 1
            try:
                step = json.loads(raw)
            except json.JSONDecodeError:
                malformed_lines += 1
                continue
            if not isinstance(step, dict):
                malformed_lines += 1
                continue
            parsed_records += 1
            ts = parse_timestamp(step.get("created_at"))
            if ts is not None:
                timed_total += 1
                if first_ts is None:
                    first_ts = ts
            kind = step.get("type")
            in_range = (allow_untimed if ts is None else (since_dt <= ts <= until_dt))

            user_body: str | None = None
            if kind == "USER_INPUT" and (not first_preview or in_range):
                raw_content = step.get("content")
                c = raw_content if isinstance(raw_content, str) else _extract_text_blocks(raw_content)
                m = re.search(r"<USER_REQUEST>(.*?)</USER_REQUEST>", c, re.S)
                raw_b = (m.group(1) if m else c).strip()
                if raw_b and not is_static_harness_injection(raw_b):
                    user_body = clean_user_message(raw_b)
                    if not first_preview:
                        first_preview = clip(user_body, 190)

            if ts is None:
                if not allow_untimed:
                    continue
                untimed_steps += 1
            elif ts < since_dt:
                pre_win += 1
                continue
            elif ts > until_dt:
                continue
            else:
                timed_in_win += 1

            in_win += 1
            sidx, ts_s = step.get("step_index"), (iso_utc(ts) if ts else "")
            if kind == "USER_INPUT" and user_body:
                _flush_tools(pending, events)
                if WAKE_ROUTINE_RE.match(user_body):
                    events.append(("wake", f"[user step {sidx} {ts_s}] {clip(user_body, 90)}", False))
                else:
                    events.append(("user", f"[user step {sidx} {ts_s}] {clip(user_body, 220)}", True))
            tool_calls = step.get("tool_calls")
            if isinstance(tool_calls, list):
                for tc in tool_calls:
                    if isinstance(tc, dict):
                        nm = str(tc.get("name") or "?")
                        tool_counts[nm] += 1
                        pending.append(nm)
            if kind == "PLANNER_RESPONSE" and step.get("content"):
                _flush_tools(pending, events)
                clipped, is_fric = _clip_assistant(str(step["content"]))
                events.append(("assistant", f"[assistant {ts_s}] {clipped}", is_fric))
            failed = agy_failure(step)
            if failed is not None:
                _flush_tools(pending, events)
                sig = clip(failed, 160)
                error_count += 1
                ev_idx = len(events)
                events.append(("failed", f"[FAILED step {sidx} {ts_s}] {sig}", True))
                error_sigs[sig[:90]] += 1
                if step.get("truncated_fields") and isinstance(sidx, int):
                    trunc_refs.append((ev_idx, sidx, ts_s))
    _flush_tools(pending, events)

    if timed_total > 0 and timed_in_win == 0:
        in_win = 0
        error_count = 0
        events = []
        error_sigs.clear()
        tool_counts.clear()
        trunc_refs = []

    if trunc_refs and full_path is not None:
        capped_refs = trunc_refs[:15]
        try:
            resolved = _lookup_agy_full_errors(full_path, {sidx for _, sidx, _ in capped_refs})
        except OSError:
            resolved = {}
        for ev_idx, sidx, ts_s in capped_refs:
            if sidx in resolved:
                events[ev_idx] = ("failed", f"[FAILED step {sidx} {ts_s}] {resolved[sidx]}", True)

    skel, friction_hits, last_asst = distill_events(events, pre_win, since_dt)
    time_cov = "event_timestamps" if timed_in_win > 0 else ("file_mtime_only" if untimed_steps > 0 and in_win > 0 else "none")
    return {
        "first_user_preview": first_preview,
        "last_assistant_preview": last_asst,
        "first_ts": iso_utc(first_ts) if first_ts else "",
        "total_lines": total_lines,
        "parsed_records": parsed_records,
        "malformed_lines": malformed_lines,
        "timed_total": timed_total,
        "timed_in_window_steps": timed_in_win,
        "untimed_steps": untimed_steps,
        "time_coverage": time_cov,
        "pre_window_steps": pre_win,
        "in_window_steps": in_win,
        "error_count": error_count,
        "friction_hits": friction_hits,
        "high_tools": [(k, v) for k, v in tool_counts.most_common(5) if v >= 15],
        "top_errors": error_sigs.most_common(6),
        "truncated_error_steps": [sidx for _, sidx, _ in trunc_refs[:15]],
        "full_transcript_path": str(full_path) if full_path is not None else None,
        "skeleton_text": skel,
    }


def _clean_claude_text(text: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", CLAUDE_STRIP_TAG_RE.sub("", CLAUDE_STRIP_BLOCK_RE.sub("", text))).strip()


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


def extract_generic_jsonl_windowed(
    transcript_path: Path, since_dt: datetime, until_dt: datetime, *, allow_untimed: bool = True
) -> dict[str, Any]:
    pre_win = in_win = error_count = total_lines = parsed_records = malformed_lines = 0
    timed_total = timed_in_win = untimed_steps = 0
    first_preview = cwd_found = branch_found = canonical_id = meta_parent_id = ""
    events: list[tuple[str, str, bool]] = []
    error_sigs: Counter[str] = Counter()
    tool_counts: Counter[str] = Counter()
    pending: list[str] = []

    def record_error(ts_s: str, detail: str) -> None:
        nonlocal error_count
        _flush_tools(pending, events)
        sig = clip(detail, 160)
        error_count += 1
        events.append(("failed", f"[{ts_s}] [FAILED] {sig}", True))
        error_sigs[sig[:90]] += 1

    def set_preview(raw_text: str) -> None:
        nonlocal first_preview
        if not first_preview:
            cl = _clean_claude_text(raw_text)
            if cl and not is_static_harness_injection(cl):
                first_preview = clip(clean_user_message(cl), 190)

    def add_user(ts_s: str, raw_text: str) -> None:
        cl = _clean_claude_text(raw_text)
        if not cl or is_static_harness_injection(cl):
            return
        body = clean_user_message(cl)
        if not body:
            return
        _flush_tools(pending, events)
        kind = "wake" if WAKE_ROUTINE_RE.match(body) else "user"
        events.append((kind, f"[{ts_s}] [user] {clip(body, 90 if kind == 'wake' else 220)}", kind == "user"))

    def add_assistant(ts_s: str, raw_text: str) -> None:
        txt = raw_text.strip()
        if txt:
            _flush_tools(pending, events)
            clipped, is_fric = _clip_assistant(txt)
            events.append(("assistant", f"[{ts_s}] [assistant] {clipped}", is_fric))

    with transcript_path.open("r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            if not raw.strip():
                continue
            total_lines += 1
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                malformed_lines += 1
                continue
            if not isinstance(obj, dict):
                malformed_lines += 1
                continue
            parsed_records += 1

            otype = obj.get("type")
            if otype == "session":
                if not canonical_id and isinstance(obj.get("id"), str):
                    canonical_id = obj["id"]
            if otype == "session_meta" and isinstance(obj.get("payload"), dict):
                pl = obj["payload"]
                canonical_id = canonical_id or (pl["id"] if isinstance(pl.get("id"), str) else "")
                cwd_found = cwd_found or (pl["cwd"] if isinstance(pl.get("cwd"), str) else "")
                git_i = pl.get("git")
                if not branch_found and isinstance(git_i, dict) and git_i.get("branch"):
                    branch_found = str(git_i["branch"])
                src = pl.get("source")
                if not meta_parent_id and isinstance(src, dict) and isinstance(src.get("subagent"), dict):
                    ts_sp = src["subagent"].get("thread_spawn")
                    if isinstance(ts_sp, dict) and isinstance(ts_sp.get("parent_thread_id"), str):
                        meta_parent_id = ts_sp["parent_thread_id"]
            if not cwd_found and isinstance(obj.get("cwd"), str):
                cwd_found = obj["cwd"]
            if not branch_found and isinstance(obj.get("gitBranch"), str):
                branch_found = obj["gitBranch"]

            ts = parse_timestamp(obj.get("timestamp") or obj.get("created_at") or obj.get("time"))
            if ts is not None:
                timed_total += 1
            ts_s = iso_utc(ts) if ts else ""

            msg_dict = _as_dict(obj.get("message"))
            pl_dict = _as_dict(obj.get("payload"))

            if not first_preview:
                if otype == "user":
                    mc = msg_dict.get("content")
                    if isinstance(mc, str):
                        set_preview(mc)
                    elif isinstance(mc, list):
                        for b in mc:
                            if isinstance(b, dict) and b.get("type") == "text":
                                set_preview(str(b.get("text") or ""))
                elif otype == "message" and msg_dict.get("role") == "user":
                    u_txt = _extract_text_blocks(msg_dict.get("content"))
                    if u_txt:
                        set_preview(u_txt)
                elif otype == "response_item" and pl_dict.get("role") == "user":
                    pl_content = pl_dict.get("content")
                    if isinstance(pl_content, list):
                        pts = [c.get("text", "") for c in pl_content if isinstance(c, dict) and isinstance(c.get("text"), str)]
                        if pts:
                            set_preview(" ".join(pts))
                elif otype == "event_msg" and pl_dict.get("type") == "user_message":
                    set_preview(str(pl_dict.get("message") or ""))
                elif obj.get("role") == "user":
                    if isinstance(obj.get("content"), str) and obj["content"].strip():
                        set_preview(obj["content"])
                    elif msg_dict:
                        u_txt = _extract_text_blocks(msg_dict.get("content"))
                        if u_txt:
                            set_preview(u_txt)

            if ts is None:
                if not allow_untimed:
                    continue
                untimed_steps += 1
            elif ts < since_dt:
                pre_win += 1
                continue
            elif ts > until_dt:
                continue
            else:
                timed_in_win += 1
            in_win += 1

            if otype == "user":
                mc = msg_dict.get("content")
                if isinstance(mc, str):
                    add_user(ts_s, mc)
                elif isinstance(mc, list):
                    for blk in mc:
                        if not isinstance(blk, dict):
                            continue
                        if blk.get("type") == "text":
                            add_user(ts_s, str(blk.get("text") or ""))
                        elif blk.get("type") == "tool_result" and blk.get("is_error"):
                            record_error(ts_s, extract_error_excerpt(blk.get("content") or "tool_result error"))
            elif otype == "assistant":
                mc = msg_dict.get("content")
                is_api_err = bool(obj.get("isApiErrorMessage"))
                if isinstance(mc, list):
                    for blk in mc:
                        if not isinstance(blk, dict):
                            continue
                        if blk.get("type") == "text":
                            txt = str(blk.get("text") or "").strip()
                            if txt:
                                if is_api_err or ASSISTANT_AUTH_OR_API_ERR_RE.search(txt):
                                    record_error(ts_s, f"assistant-error: {txt}")
                                else:
                                    add_assistant(ts_s, txt)
                        elif blk.get("type") == "tool_use":
                            nm = str(blk.get("name") or "?")
                            tool_counts[nm] += 1
                            pending.append(nm)
            elif otype == "event_msg":
                pt = pl_dict.get("type")
                if pt == "user_message" and pl_dict.get("message"):
                    add_user(ts_s, str(pl_dict["message"]))
                elif pt == "agent_message" and pl_dict.get("message"):
                    add_assistant(ts_s, str(pl_dict["message"]))
                elif pt == "exec_command_end":
                    tool_counts["exec"] += 1
                    out, stderr = str(pl_dict.get("aggregated_output") or ""), str(pl_dict.get("stderr") or "")
                    cmd = pl_dict.get("command") or []
                    cmd_s = cmd[-1] if isinstance(cmd, list) and cmd else str(cmd)
                    code = pl_dict.get("exit_code")
                    if code is None and "Process exited with code " in out:
                        m = re.search(r"Process exited with code (\d+)", out)
                        code = int(m.group(1)) if m else None
                    if (isinstance(code, int) and code != 0) or (stderr and code not in (0, None)):
                        record_error(ts_s, f"exit={code} cmd={clip(cmd_s, 70)}: {extract_error_excerpt(stderr or out, 145)}")
                    else:
                        pending.append("exec")
                elif pt == "item_completed":
                    item = _as_dict(pl_dict.get("item"))
                    it = item.get("type")
                    if it in ("CommandExecution", "McpToolCall"):
                        tname = str(item.get("tool") or it)
                        tool_counts[tname] += 1
                        code = item.get("exit_code")
                        if (isinstance(code, int) and code != 0) or item.get("status") == "failed":
                            if it == "McpToolCall":
                                detail = f"mcp {item.get('server','')}.{item.get('tool','')}: {extract_error_excerpt(item.get('error') or item.get('result'), 145)}"
                            else:
                                cmd = item.get("command")
                                cmd_s = cmd[-1] if isinstance(cmd, list) and cmd else str(cmd or "")
                                detail = f"exit={code} cmd={clip(cmd_s, 70)}: {extract_error_excerpt(item.get('aggregated_output'), 145)}"
                            record_error(ts_s, detail)
                        else:
                            pending.append(tname)
            elif otype == "response_item":
                pt = pl_dict.get("type")
                if pt == "message":
                    role = pl_dict.get("role")
                    pl_content = pl_dict.get("content")
                    joined = (
                        " ".join(c.get("text", "") for c in pl_content if isinstance(c, dict) and isinstance(c.get("text"), str)).strip()
                        if isinstance(pl_content, list)
                        else ""
                    )
                    if joined and role == "user":
                        add_user(ts_s, joined)
                    elif joined and role == "assistant":
                        add_assistant(ts_s, joined)
                elif pt == "function_call":
                    nm = str(pl_dict.get("name") or "fn")
                    tool_counts[nm] += 1
                    pending.append(nm)
                elif pt == "function_call_output":
                    out = str(pl_dict.get("output") or "")
                    m = re.search(r"(?:Process exited with code|Exit code:)\s*(\d+)", out)
                    if m and m.group(1) != "0":
                        record_error(ts_s, f"exit={m.group(1)}: {extract_error_excerpt(out, 155)}")
            elif otype == "message" and msg_dict:
                mrole = msg_dict.get("role")
                mcontent = msg_dict.get("content")
                if mrole == "user":
                    u_txt = _extract_text_blocks(mcontent)
                    if u_txt:
                        add_user(ts_s, u_txt)
                elif mrole == "assistant":
                    if isinstance(mcontent, str):
                        add_assistant(ts_s, mcontent)
                    elif isinstance(mcontent, list):
                        for blk in mcontent:
                            if not isinstance(blk, dict):
                                continue
                            btype = blk.get("type")
                            if btype == "text":
                                txt = str(blk.get("text") or "").strip()
                                if txt:
                                    add_assistant(ts_s, txt)
                            elif btype == "toolCall":
                                nm = str(blk.get("name") or "?")
                                tool_counts[nm] += 1
                                pending.append(nm)
                elif mrole == "bashExecution":
                    tool_counts["bash"] += 1
                    code = msg_dict.get("exitCode")
                    cancelled = bool(msg_dict.get("cancelled"))
                    if cancelled or (isinstance(code, int) and code != 0):
                        status_s = "cancelled" if cancelled else f"exit={code}"
                        cmd_s = clip(msg_dict.get("command") or "", 70)
                        record_error(ts_s, f"{status_s} cmd={cmd_s}: {extract_error_excerpt(msg_dict.get('output') or '', 145)}")
                    else:
                        pending.append("bash")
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
                        record_error(ts_s, f"tool={tname}: {extract_error_excerpt(err_txt or 'tool error', 145)}")
            elif obj.get("role") in ("user", "assistant"):
                if isinstance(obj.get("content"), str) and obj["content"].strip():
                    if obj["role"] == "user":
                        set_preview(obj["content"])
                        add_user(ts_s, obj["content"])
                    else:
                        add_assistant(ts_s, obj["content"])
                elif msg_dict:
                    mc = msg_dict.get("content")
                    if obj["role"] == "user":
                        u_txt = _extract_text_blocks(mc)
                        if u_txt:
                            set_preview(u_txt)
                            add_user(ts_s, u_txt)
                    elif isinstance(mc, str):
                        add_assistant(ts_s, mc)
                    elif isinstance(mc, list):
                        for blk in mc:
                            if not isinstance(blk, dict):
                                continue
                            btype = blk.get("type")
                            if btype == "text":
                                txt = str(blk.get("text") or "").strip()
                                if txt and txt != "[REDACTED]":
                                    add_assistant(ts_s, txt)
                            elif btype == "tool_use":
                                nm = str(blk.get("name") or "?")
                                tool_counts[nm] += 1
                                pending.append(nm)
    _flush_tools(pending, events)

    if timed_total > 0 and timed_in_win == 0:
        in_win = 0
        error_count = 0
        events = []
        error_sigs.clear()
        tool_counts.clear()

    skel, friction_hits, last_asst = distill_events(events, pre_win, since_dt)
    time_cov = "event_timestamps" if timed_in_win > 0 else ("file_mtime_only" if untimed_steps > 0 and in_win > 0 else "none")
    return {
        "canonical_id": canonical_id,
        "meta_parent_id": meta_parent_id,
        "first_user_preview": first_preview,
        "last_assistant_preview": last_asst,
        "cwd": cwd_found,
        "branch": branch_found,
        "total_lines": total_lines,
        "parsed_records": parsed_records,
        "malformed_lines": malformed_lines,
        "timed_total": timed_total,
        "timed_in_window_steps": timed_in_win,
        "untimed_steps": untimed_steps,
        "time_coverage": time_cov,
        "pre_window_steps": pre_win,
        "in_window_steps": in_win,
        "error_count": error_count,
        "friction_hits": friction_hits,
        "high_tools": [(k, v) for k, v in tool_counts.most_common(5) if v >= 15],
        "top_errors": error_sigs.most_common(6),
        "truncated_error_steps": [],
        "full_transcript_path": None,
        "skeleton_text": skel,
    }


def cross_check_orca_journal(
    orca_dir: Path,
    since_dt: datetime,
    until_dt: datetime,
    discovered: set[str],
    exclude_ids: set[str],
    out_dir: Path,
    out_fd: int,
) -> dict[str, Any]:
    db_path = orca_dir / "agent-session-domain.db"
    if not db_path.is_file():
        return {"status": "absent", "in_window_sessions": 0, "matched": 0, "unmatched_count": 0, "unmatched": []}
    since_ms, until_ms = int(since_dt.timestamp() * 1000), int(until_dt.timestamp() * 1000)
    in_win = matched = 0
    unmatched: list[dict[str, Any]] = []
    try:
        con = _open_sqlite_ro_snapshot(db_path, out_dir, out_fd, f"orca-{os.getpid()}")
        try:
            cursor = con.execute(
                "SELECT r.session_id, r.record_json, c.last_activity_at "
                "FROM agent_session_records r LEFT JOIN journal_chat_state c ON c.session_id = r.session_id "
                "WHERE c.last_activity_at IS NULL OR c.last_activity_at = 0 "
                "OR (typeof(c.last_activity_at) IN ('integer', 'real') AND c.last_activity_at BETWEEN ? AND ?)",
                (since_ms, until_ms),
            )
            for sid, rec_raw, last_act in cursor:
                try:
                    rec = json.loads(rec_raw)
                except json.JSONDecodeError:
                    continue
                if not isinstance(rec, dict):
                    continue
                loc = _as_dict(rec.get("location"))
                if loc.get("executionHostId") not in (None, "local"):
                    continue
                updated = last_act or rec.get("updatedAt") or rec.get("createdAt")
                if not isinstance(updated, (int, float)) or not (since_ms <= updated <= until_ms):
                    continue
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
                if handles & exclude_ids:
                    continue
                in_win += 1
                if handles & discovered:
                    matched += 1
                else:
                    unmatched.append(
                        {
                            "orca_session_id": sid,
                            "provider": rec.get("provider"),
                            "workspace_id": loc.get("workspaceId"),
                            "updated_at_utc": iso_utc(parse_timestamp(updated) or utc_now()),
                            "reason": "in_orca_journal_but_no_matching_local_transcript",
                        }
                    )
        finally:
            con.close()
    except (sqlite3.Error, OSError) as exc:
        return {"status": f"error: {exc}", "in_window_sessions": 0, "matched": 0, "unmatched_count": 0, "unmatched": []}
    return {"status": "checked", "in_window_sessions": in_win, "matched": matched, "unmatched_count": len(unmatched), "unmatched": unmatched}


def iter_jsonl_files(root: Path, errors: list[tuple[str, OSError]] | None = None) -> Iterator[Path]:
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

    def _on_walk_error(exc: OSError) -> None:
        if errors is not None:
            errors.append((str(exc.filename or root), exc))

    for dirpath, dirnames, filenames in os.walk(root, followlinks=True, onerror=_on_walk_error):
        kept_dirs: list[str] = []
        for dname in sorted(dirnames):
            cand = Path(dirpath) / dname
            try:
                dst = os.stat(cand)
            except OSError:
                continue
            if not stat.S_ISDIR(dst.st_mode):
                continue
            key: tuple[int, int] | str = (dst.st_dev, dst.st_ino) if dst.st_ino else safe_real(cand)
            if key in visited_dirs:
                continue
            visited_dirs.add(key)
            kept_dirs.append(dname)
        dirnames[:] = kept_dirs
        for fname in sorted(filenames):
            if fname.endswith(".jsonl"):
                yield Path(dirpath) / fname


def _is_antigravity_jsonl(path: Path) -> bool:
    checked = 0
    try:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            for raw in fh:
                if not raw.strip():
                    continue
                try:
                    obj = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if not isinstance(obj, dict):
                    continue
                checked += 1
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
    if entry["error_count"] > 0 or entry.get("friction_hits", 0) >= 2:
        return True
    return any(cnt >= 25 for _, cnt in (entry.get("high_tools") or []))


def session_has_signal(sess: dict[str, Any]) -> bool:
    if _entry_has_signal(sess):
        return True
    return any(_entry_has_signal(c) for c in sess.get("children", []))


def _code_fence_block(text: str, info: str = "text") -> str:
    max_run = max((len(m.group(0)) for m in re.finditer(r"`+", text)), default=0)
    fence = "`" * max(3, max_run + 1)
    return f"{fence}{info}\n{text}\n{fence}"


def render_session_block(sess: dict[str, Any]) -> str:
    cwd_s = shorten_path_tokens(sess.get("cwd") or "unknown")
    br = f" ({sess['branch']})" if sess.get("branch") else ""
    hdr = [
        f"## `{sess['session_id']}` ({sess['harness']}) `{cwd_s}`{br} | "
        f"kids={sess['child_count']} ev={sess['in_window_steps']}(-{sess['pre_window_steps']}) err={sess['error_count']}"
    ]
    meta: list[str] = []
    if sess.get("time_coverage") == "file_mtime_only":
        meta.append("timing=file-mtime-only")
    if sess.get("high_tools"):
        meta.append("tools=" + ",".join(f"{n}:{c}x" for n, c in sess["high_tools"]))
    if sess.get("top_errors"):
        meta.append("top_err=" + "; ".join(f"{c}x `{s}`" for s, c in sess["top_errors"][:4]))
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
        if child.get("high_tools"):
            cp.append("- tools=" + ",".join(f"{n}:{c}x" for n, c in child["high_tools"]))
        if child.get("top_errors"):
            cp.append("- top_err=" + "; ".join(f"{c}x `{s}`" for s, c in child["top_errors"][:4]))
        if child["skeleton_text"]:
            cp.append(_code_fence_block(child["skeleton_text"]))
        parts.append("\n".join(cp))
    if clean_kids:
        if len(clean_kids) <= 3:
            parts.append("\n".join(f"- Clean child `{k['session_id'][:12]}` ({k['in_window_steps']}ev, 0err): {clip(k.get('first_user_preview') or k.get('last_assistant_preview') or '-', 90)}" for k in clean_kids))
        else:
            ids = ", ".join(k["session_id"][:8] for k in clean_kids[:8]) + (f", +{len(clean_kids) - 8}" if len(clean_kids) > 8 else "")
            parts.append(f"- Clean children: {len(clean_kids)} ({sum(k['in_window_steps'] for k in clean_kids)} events, 0 errors; IDs: {ids})")
    return "\n\n".join(parts)


def _split_line_utf8(line: str, max_bytes: int) -> list[str]:
    if len(line.encode("utf-8")) <= max_bytes:
        return [line]
    has_nl = line.endswith("\n")
    body = line[:-1] if has_nl else line
    cap = max_bytes - 1
    out: list[str] = []
    cur: list[str] = []
    cur_b = 0
    for ch in body:
        cb = len(ch.encode("utf-8"))
        if cur and cur_b + cb > cap:
            out.append("".join(cur) + "\n")
            cur, cur_b = [ch], cb
        else:
            cur.append(ch)
            cur_b += cb
    if cur or not out:
        out.append("".join(cur) + ("\n" if has_nl else ""))
    return out


def write_batch_bundles(
    sessions: list[dict[str, Any]], out_dir: Path, out_fd: int, max_batch_chars: int, chunk_bytes: int, chunk_lines: int
) -> list[dict[str, Any]]:
    bundles_dir = out_dir / "batches"
    bundles_fd = _open_private_subdir(out_fd, "batches")
    try:
        sig_list = sorted(
            [s for s in sessions if s["has_signal"]],
            key=lambda s: (s["error_count"] == 0, -s["error_count"], -len(s["rendered"]), s["session_id"]),
        )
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
                    "| Session ID | Harness | Kids | Events | Repo/CWD | Request / Outcome |",
                    "|---|---|---:|---:|---|---|",
                    *[
                        f"| `{s['session_id']}` | {s['harness']} | {s['child_count']} | {s['in_window_steps']} | "
                        f"`{clip(shorten_path_tokens(s.get('cwd') or 'unknown'), 42).replace('|', '/')}` | "
                        f"{clip(s.get('first_user_preview') or s.get('last_assistant_preview') or '-', 90).replace('|', '/')} |"
                        for s in sorted(inc_clean, key=lambda x: x["session_id"])
                    ],
                ]
                body.append("\n".join(c_rows))
            full_text = "\n".join(hdr) + "\n" + "\n\n---\n\n".join(body) + "\n"

            chunk_paths: list[str] = []
            buf: list[str] = []
            buf_b = 0
            for raw_ln in full_text.splitlines(keepends=True):
                for ln in _split_line_utf8(raw_ln, chunk_bytes):
                    lb = len(ln.encode("utf-8"))
                    if buf and (buf_b + lb > chunk_bytes or len(buf) >= chunk_lines):
                        fname = f"batch-{idx:02d}-p{len(chunk_paths) + 1:02d}.md"
                        _write_private_text(bundles_fd, fname, "".join(buf))
                        chunk_paths.append(str(bundles_dir / fname))
                        buf, buf_b = [], 0
                    buf.append(ln)
                    buf_b += lb
            if buf:
                suf = f"-p{len(chunk_paths) + 1:02d}" if chunk_paths else ""
                fname = f"batch-{idx:02d}{suf}.md"
                _write_private_text(bundles_fd, fname, "".join(buf))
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
        print(json.dumps({"error": f"invalid --since timestamp: {args.since}"}))
        return 1
    if until_dt is None:
        print(json.dumps({"error": f"invalid --until timestamp: {args.until}"}))
        return 1
    if args.chunk_bytes < 8:
        print(json.dumps({"error": f"--chunk-bytes must be >= 8 (got {args.chunk_bytes})"}))
        return 1
    if args.chunk_lines < 1:
        print(json.dumps({"error": f"--chunk-lines must be >= 1 (got {args.chunk_lines})"}))
        return 1
    try:
        out_dir, out_fd = _open_private_out_dir(args.out)
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": f"invalid --out directory: {exc}"}))
        return 1
    try:
        return _run_prepare(args, home, out_dir, out_fd, since_dt, until_dt)
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 1
    finally:
        os.close(out_fd)


def _run_prepare(
    args: argparse.Namespace, home: Path, out_dir: Path, out_fd: int, since_dt: datetime, until_dt: datetime
) -> int:

    stores = default_harness_stores(home)
    for spec in args.store or []:
        if "=" not in spec:
            print(json.dumps({"error": f"invalid --store spec (expected harness=dir): {spec}"}))
            return 1
        h, d = spec.split("=", 1)
        h_key = h.strip().lower()
        p = Path(d).expanduser()
        if not h_key or not p.is_dir():
            print(json.dumps({"error": f"invalid or missing --store directory: {spec}"}))
            return 1
        stores.setdefault(h_key, []).append(p.resolve())
    for h in list(stores):
        seen_s: set[str] = set()
        stores[h] = [p for p in stores[h] if (rp := safe_real(p)) not in seen_s and not seen_s.add(rp)]

    exclude_ids = set(args.exclude_session or [])
    exclude_paths = {safe_real(p) for p in (args.exclude_path or [])}
    inherited_raw: list[tuple[str, str]] = []
    inherited: set[str] = set()
    if args.unread_file:
        unread_text = Path(args.unread_file).expanduser().read_text(encoding="utf-8", errors="replace")
        for ln in unread_text.splitlines():
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            rp = safe_real(s)
            if rp not in inherited:
                inherited.add(rp)
                inherited_raw.append((s, rp))
    unbounded_since = datetime.min.replace(tzinfo=timezone.utc)

    since_ts = since_dt.timestamp()
    until_ts = until_dt.timestamp()
    harness_status: dict[str, dict[str, Any]] = {}
    discovered: set[str] = set()
    seen_files: set[str] = set()
    excluded: list[dict[str, str]] = []
    present_unread: list[dict[str, str]] = []
    raw_sessions: dict[str, dict[str, Any]] = {}
    children_by_parent: dict[str, list[dict[str, Any]]] = defaultdict(list)
    extra_parent_of: dict[str, str] = {}

    def register_session(entry: dict[str, Any], real_file: str) -> bool:
        sid = entry["session_id"]
        ex_r = detect_exclusion_reason(sid, entry["first_user_preview"], exclude_ids, exclude_paths, real_file)
        if ex_r:
            excluded.append({"session_id": sid, "harness": entry["harness"], "reason": ex_r})
            return False
        pid = entry.get("parent_id")
        if pid:
            children_by_parent[pid].append(entry)
        else:
            raw_sessions[sid] = entry
        return True

    agy_stores = stores.get("antigravity", [])
    if not agy_stores:
        harness_status["antigravity"] = {"status": "absent", "stores": 0, "found": 0}
    else:
        agy_found = 0
        agy_errors = 0
        for st_idx, st in enumerate(agy_stores):
            rows_meta: dict[str, dict[str, Any]] = {}
            db = st / "conversation_summaries.db"
            if db.is_file():
                try:
                    con = _open_sqlite_ro_snapshot(db, out_dir, out_fd, f"agy-{st_idx}-{os.getpid()}")
                    try:
                        con.row_factory = sqlite3.Row
                        for row in con.execute("SELECT * FROM conversation_summaries"):
                            r = dict(row)
                            if isinstance(r.get("conversation_id"), str) and r["conversation_id"]:
                                rows_meta[r["conversation_id"]] = r
                    finally:
                        con.close()
                except (sqlite3.Error, OSError) as exc:
                    agy_errors += 1
                    present_unread.append({"path": str(db), "harness": "antigravity", "reason": f"sqlite_error: {exc}"})

            brain = st / "brain"
            brain_cids: set[str] = set()
            if brain.is_dir():
                try:
                    brain_cids = {d.name for d in brain.iterdir() if d.is_dir()}
                except OSError as exc:
                    agy_errors += 1
                    present_unread.append({"path": str(brain), "harness": "antigravity", "reason": f"read_error: {exc}"})
            cids = set(rows_meta) | brain_cids
            store_entries: list[dict[str, Any]] = []
            root_candidates: list[tuple[str, str]] = []
            skipped_agy: list[tuple[str, Path, dict[str, Any]]] = []
            excluded_in_store = 0
            for cid in sorted(cids):
                rm = rows_meta.get(cid, {})
                logs = brain / cid / ".system_generated" / "logs"
                compact_p, full_p = logs / "transcript.jsonl", logs / "transcript_full.jsonl"
                tpath: Path | None = None
                t_mtime: float | None = None
                full_exists = False
                for cand, is_full in ((compact_p, False), (full_p, True)):
                    try:
                        cst = cand.stat()
                    except OSError:
                        continue
                    if not stat.S_ISREG(cst.st_mode):
                        continue
                    if is_full:
                        full_exists = True
                    if tpath is None:
                        tpath = cand
                        t_mtime = cst.st_mtime
                last_dt = parse_timestamp(rm.get("last_modified_time"))
                if t_mtime is not None:
                    mt = datetime.fromtimestamp(t_mtime, timezone.utc)
                    last_dt = mt if last_dt is None or mt > last_dt else last_dt
                real_t = safe_real(tpath) if tpath else ""
                is_inh = bool(real_t and real_t in inherited)
                if not is_inh and (last_dt is None or last_dt < since_dt):
                    if tpath is not None:
                        skipped_agy.append((cid, tpath, rm))
                    continue
                discovered.add(cid)
                if tpath is None:
                    if last_dt is None or last_dt <= until_dt:
                        present_unread.append({"path": str(st / "conversations" / f"{cid}.db"), "harness": "antigravity", "session_id": cid, "reason": "no_jsonl_transcript_file"})
                    continue
                if real_t in seen_files:
                    continue
                seen_files.add(real_t)

                cwd = ""
                if isinstance(rm.get("workspace_uris"), str):
                    try:
                        uris = json.loads(rm["workspace_uris"])
                        if isinstance(uris, list) and uris:
                            u0 = str(uris[0])
                            cwd = file_uri_to_path(u0) if u0.startswith("file://") else u0
                    except json.JSONDecodeError:
                        pass
                eff_since = unbounded_since if is_inh else since_dt
                full_arg = full_p if (full_exists and tpath != full_p) else None
                allow_untimed = is_inh or (last_dt is not None and since_dt <= last_dt <= until_dt)
                try:
                    ext = extract_antigravity_windowed(tpath, eff_since, until_dt, full_arg, allow_untimed=allow_untimed)
                except OSError as exc:
                    agy_errors += 1
                    present_unread.append({"path": real_t, "harness": "antigravity", "session_id": cid, "reason": f"read_error: {exc}"})
                    continue
                if ext["total_lines"] == 0:
                    if is_inh:
                        present_unread.append({"path": real_t, "harness": "antigravity", "session_id": cid, "reason": "empty_inherited_transcript"})
                    continue
                if ext["parsed_records"] == 0:
                    if is_inh or (last_dt is not None and since_dt <= last_dt <= until_dt):
                        present_unread.append({"path": real_t, "harness": "antigravity", "session_id": cid, "reason": "malformed_jsonl_transcript"})
                    continue
                if not rm.get("parent_conversation_id"):
                    root_candidates.append((ext.get("first_ts") or "9999", cid))
                ex_r = detect_exclusion_reason(cid, ext["first_user_preview"], exclude_ids, exclude_paths, real_t)
                if ex_r:
                    excluded.append({"session_id": cid, "harness": "antigravity", "reason": ex_r})
                    excluded_in_store += 1
                    continue
                if not is_inh and ext["in_window_steps"] == 0:
                    continue
                agy_found += 1
                store_entries.append({"session_id": cid, "harness": "antigravity", "file": real_t, "cwd": cwd, "branch": "", "parent_id": rm.get("parent_conversation_id"), "child_count": 0, "children": [], **ext})

            if store_entries and skipped_agy:
                skipped_by_cid = {scid: (stpath, srm) for scid, stpath, srm in skipped_agy}
                to_check: list[str] = []
                if st.parent.name == "agy-sessions":
                    to_check = [scid for scid, _, _ in skipped_agy]
                else:
                    to_check = [e["parent_id"] for e in store_entries if e.get("parent_id") in skipped_by_cid]
                checked_sk: set[str] = set()
                while to_check:
                    scid = to_check.pop()
                    if scid in checked_sk or scid not in skipped_by_cid:
                        continue
                    checked_sk.add(scid)
                    stpath, srm = skipped_by_cid[scid]
                    try:
                        sext = extract_antigravity_windowed(stpath, since_dt, until_dt, None, allow_untimed=False)
                    except OSError:
                        continue
                    if sext["parsed_records"] == 0:
                        continue
                    spid = srm.get("parent_conversation_id")
                    if not spid:
                        root_candidates.append((sext.get("first_ts") or "9999", scid))
                    sex_r = detect_exclusion_reason(scid, sext["first_user_preview"], exclude_ids, exclude_paths, safe_real(stpath))
                    if sex_r:
                        excluded.append({"session_id": scid, "harness": "antigravity", "reason": sex_r})
                        excluded_in_store += 1
                    elif isinstance(spid, str) and spid:
                        extra_parent_of[scid] = spid
                        if spid in skipped_by_cid:
                            to_check.append(spid)

            root_id: str | None = None
            if st.parent.name == "agy-sessions" and (len(store_entries) + excluded_in_store) > 1 and root_candidates:
                root_id = min(root_candidates)[1]
            for e in store_entries:
                pid = e["parent_id"] or (root_id if root_id and e["session_id"] != root_id else None)
                if pid:
                    e["parent_id"] = pid
                    children_by_parent[pid].append(e)
                else:
                    raw_sessions[e["session_id"]] = e
        agy_st = "searched" if agy_errors == 0 else ("partial" if agy_found > 0 else "present_but_unread")
        harness_status["antigravity"] = {"status": agy_st, "stores": len(agy_stores), "found": agy_found, **({"errors": agy_errors} if agy_errors else {})}

    base_harnesses = ("claude", "codex", "cursor", "pi", "omp", "grok")
    extra_harnesses = sorted(k for k in stores if k not in base_harnesses and k != "antigravity")
    skipped_generic: list[tuple[str, Path]] = []
    for harness in (*base_harnesses, *extra_harnesses):
        h_stores = stores.get(harness, [])
        if not h_stores:
            harness_status[harness] = {"status": "absent", "stores": 0, "found": 0}
            continue
        found = 0
        h_errors: list[tuple[str, OSError]] = []
        for st in h_stores:
            for fp in iter_jsonl_files(st, errors=h_errors):
                if harness == "grok" and fp.stem in GROK_NON_SESSION_STEMS:
                    continue
                try:
                    fp_st = fp.stat()
                except OSError:
                    continue
                if not stat.S_ISREG(fp_st.st_mode):
                    continue
                if not inherited and fp_st.st_mtime < since_ts:
                    skipped_generic.append((harness, fp))
                    continue
                real_f = safe_real(fp)
                if real_f in seen_files:
                    continue
                is_inh = real_f in inherited
                if not is_inh and fp_st.st_mtime < since_ts:
                    skipped_generic.append((harness, fp))
                    continue
                seen_files.add(real_f)
                eff_since = unbounded_since if is_inh else since_dt
                allow_untimed = is_inh or (since_ts <= fp_st.st_mtime <= until_ts)
                try:
                    ext = extract_generic_jsonl_windowed(fp, eff_since, until_dt, allow_untimed=allow_untimed)
                except OSError as exc:
                    h_errors.append((real_f, exc))
                    continue
                sid = ext.get("canonical_id") or fp.stem
                discovered.update((sid, fp.stem))
                if ext["total_lines"] == 0:
                    if is_inh:
                        present_unread.append({"path": real_f, "harness": harness, "reason": "empty_inherited_transcript"})
                    continue
                if ext["parsed_records"] == 0:
                    if is_inh or (since_ts <= fp_st.st_mtime <= until_ts):
                        present_unread.append({"path": real_f, "harness": harness, "reason": "malformed_jsonl_transcript"})
                    continue
                ex_r = detect_exclusion_reason(sid, ext["first_user_preview"], exclude_ids, exclude_paths, real_f)
                if ex_r:
                    excluded.append({"session_id": sid, "harness": harness, "reason": ex_r})
                    continue
                if not is_inh and ext["in_window_steps"] == 0:
                    continue
                pid = ext.get("meta_parent_id") or (fp.parent.parent.name if harness == "claude" and fp.parent.name == "subagents" else None)
                entry = {"session_id": sid, "harness": harness, "file": real_f, "parent_id": pid, "child_count": 0, "children": [], **ext}
                if pid:
                    children_by_parent[pid].append(entry)
                else:
                    raw_sessions[sid] = entry
                found += 1
        for err_path, err_exc in h_errors:
            present_unread.append({"path": err_path, "harness": harness, "reason": f"read_error: {err_exc}"})
        h_st = "searched" if not h_errors else ("partial" if found > 0 else "present_but_unread")
        harness_status[harness] = {"status": h_st, "stores": len(h_stores), "found": found, **({"errors": len(h_errors)} if h_errors else {})}

    for raw_p, real_p in inherited_raw:
        if real_p in seen_files:
            continue
        p = Path(raw_p).expanduser()
        try:
            exists_file = p.is_file()
        except OSError:
            exists_file = False
        if not exists_file:
            present_unread.append({"path": raw_p, "harness": "inherited", "reason": "inherited_path_missing_or_purged"})
            continue
        if p.suffix.lower() != ".jsonl":
            present_unread.append({"path": raw_p, "harness": "inherited", "reason": "non_jsonl_inherited_path"})
            continue
        seen_files.add(real_p)
        try:
            if _is_antigravity_jsonl(p):
                sib_full = p.parent / "transcript_full.jsonl"
                full_arg = sib_full if sib_full.is_file() and safe_real(sib_full) != real_p else None
                ext = extract_antigravity_windowed(p, unbounded_since, until_dt, full_arg, allow_untimed=True)
                if p.parent.name == "logs" and p.parent.parent.name == ".system_generated" and p.parent.parent.parent.name:
                    sid = p.parent.parent.parent.name
                else:
                    sid = p.stem
                inh_harness = "antigravity"
                inh_cwd, inh_branch, inh_pid = "", "", None
            else:
                ext = extract_generic_jsonl_windowed(p, unbounded_since, until_dt, allow_untimed=True)
                sid = ext.get("canonical_id") or p.stem
                inh_harness = "inherited"
                inh_cwd = ext.get("cwd", "")
                inh_branch = ext.get("branch", "")
                inh_pid = ext.get("meta_parent_id")
        except OSError as exc:
            present_unread.append({"path": raw_p, "harness": "inherited", "reason": f"read_error: {exc}"})
            continue
        discovered.update((sid, p.stem))
        if ext["total_lines"] == 0:
            present_unread.append({"path": raw_p, "harness": inh_harness, "reason": "empty_inherited_transcript"})
            continue
        if ext["parsed_records"] == 0:
            present_unread.append({"path": raw_p, "harness": inh_harness, "reason": "malformed_jsonl_transcript"})
            continue
        register_session(
            {
                "session_id": sid,
                "harness": inh_harness,
                "file": real_p,
                "cwd": inh_cwd,
                "branch": inh_branch,
                "parent_id": inh_pid,
                "child_count": 0,
                "children": [],
                **ext,
            },
            real_p,
        )

    codex_arch = home / ".codex" / "archived_sessions"
    if codex_arch.is_dir():
        try:
            has_arch = any(codex_arch.iterdir())
        except OSError as exc:
            harness_status["codex_archived"] = {"status": "present_but_unread", "reason": f"read_error: {exc}"}
        else:
            if has_arch:
                harness_status["codex_archived"] = {"status": "present_but_unread", "reason": "archived_sessions directory non-empty"}

    base_excluded = exclude_ids | {e["session_id"] for e in excluded}
    all_children: list[dict[str, Any]] = []
    parent_of: dict[str, str] = dict(extra_parent_of)
    for pid, kids in children_by_parent.items():
        for k in kids:
            all_children.append(k)
            parent_of[k["session_id"]] = pid

    # Inspect mtime-skipped ancestors on demand when an in-window child references them.
    if skipped_generic and children_by_parent:
        pending_pids: list[str] = [pid for pid in children_by_parent if pid not in raw_sessions and pid not in base_excluded]
        inspected_pids: set[str] = set()
        while pending_pids:
            want_pid = pending_pids.pop()
            if want_pid in inspected_pids or want_pid in raw_sessions or want_pid in base_excluded:
                continue
            inspected_pids.add(want_pid)
            for sh, sfp in skipped_generic:
                if sfp.stem != want_pid and want_pid not in sfp.stem:
                    continue
                real_sf = safe_real(sfp)
                try:
                    sext = extract_generic_jsonl_windowed(sfp, since_dt, until_dt, allow_untimed=False)
                except OSError:
                    continue
                ssid = sext.get("canonical_id") or sfp.stem
                if ssid != want_pid and sfp.stem != want_pid:
                    continue
                sex_r = detect_exclusion_reason(ssid, sext["first_user_preview"], exclude_ids, exclude_paths, real_sf)
                if sex_r:
                    excluded.append({"session_id": ssid, "harness": sh, "reason": sex_r})
                    base_excluded.update((ssid, want_pid))
                else:
                    spid = sext.get("meta_parent_id") or (sfp.parent.parent.name if sh == "claude" and sfp.parent.name == "subagents" else None)
                    if spid and spid != want_pid:
                        parent_of[want_pid] = spid
                        if spid not in inspected_pids and spid not in raw_sessions and spid not in base_excluded:
                            pending_pids.append(spid)
                break

    def resolve_root(sid: str, direct_pid: str) -> tuple[str | None, bool]:
        visited: set[str] = {sid}
        cur = direct_pid
        while True:
            if cur in base_excluded:
                return None, True
            if cur in raw_sessions:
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
            excluded.append({"session_id": k["session_id"], "harness": k["harness"], "reason": "parent_excluded"})
        elif root is not None and root not in raw_sessions and parent_of[k["session_id"]] not in parent_of:
            orphans.append(k)
        else:
            remaining_children.append(k)

    for k in orphans:
        raw_sessions[k["session_id"]] = k

    for k in remaining_children:
        root, is_excl = resolve_root(k["session_id"], parent_of[k["session_id"]])
        if is_excl:
            excluded.append({"session_id": k["session_id"], "harness": k["harness"], "reason": "parent_excluded"})
        elif root is not None and root in raw_sessions:
            p = raw_sessions[root]
            p["children"].append(k)
            p["child_count"] = len(p["children"])
            p["error_count"] += k["error_count"]
            p["in_window_steps"] += k["in_window_steps"]
        else:
            raw_sessions[k["session_id"]] = k

    excluded_ids = {e["session_id"] for e in excluded}

    eligible = list(raw_sessions.values())
    for s in eligible:
        s["has_signal"] = session_has_signal(s)
        s["rendered"] = render_session_block(s) if s["has_signal"] else ""

    batches = write_batch_bundles(eligible, out_dir, out_fd, args.max_batch_chars, args.chunk_bytes, args.chunk_lines)
    journal = cross_check_orca_journal(
        home / ".config" / "orca", since_dt, until_dt, discovered, exclude_ids | excluded_ids, out_dir, out_fd
    )

    counts = {
        "eligible_parent_sessions": len(eligible),
        "eligible_child_sessions": sum(s["child_count"] for s in eligible),
        "signal_parent_sessions": sum(1 for s in eligible if s["has_signal"]),
        "clean_parent_sessions": sum(1 for s in eligible if not s["has_signal"]),
        "sessions_with_errors": sum(1 for s in eligible if s["error_count"] > 0),
        "total_in_window_errors": sum(s["error_count"] for s in eligible),
        "excluded_count": len(excluded),
        "present_unread_count": len(present_unread),
        "batch_count": len(batches),
        "total_bundle_chars": sum(b["total_chars"] for b in batches),
    }
    inv_path = out_dir / "inventory.json"
    _write_private_text(
        out_fd,
        "inventory.json",
        json.dumps(
            {
                "generated_at_utc": iso_utc(utc_now()),
                "window": {"since_utc": iso_utc(since_dt), "until_utc": iso_utc(until_dt)},
                "harness_status": harness_status,
                "counts": counts,
                "orca_journal_crosscheck": journal,
                "present_unread": present_unread,
                "untimed_only_sessions": sorted(s["session_id"] for s in eligible if s.get("time_coverage") == "file_mtime_only"),
                "excluded_summary": dict(Counter(e["reason"] for e in excluded)),
                "batches": batches,
            },
            indent=2,
        ),
    )
    print(
        json.dumps(
            {
                "inventory_path": str(inv_path),
                "window": {"since_utc": iso_utc(since_dt), "until_utc": iso_utc(until_dt)},
                "harness_status": harness_status,
                "counts": counts,
                "orca_journal_crosscheck": {
                    "status": journal["status"],
                    "in_window_sessions": journal["in_window_sessions"],
                    "matched": journal["matched"],
                    "unmatched_count": journal["unmatched_count"],
                    "unmatched_sample": journal["unmatched"][:10],
                    "unmatched_truncated": len(journal["unmatched"]) > 10,
                },
                "present_unread_sample": present_unread[:10],
                "present_unread_truncated": len(present_unread) > 10,
                "excluded_summary": dict(Counter(e["reason"] for e in excluded)),
                "batches": batches,
            },
            separators=(",", ":"),
        )
    )
    return 0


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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
