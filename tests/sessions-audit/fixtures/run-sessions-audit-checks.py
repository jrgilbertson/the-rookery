#!/usr/bin/env python3
"""Deterministic offline tests for scripts/sessions-audit/audit_prep.py."""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import json
import os
import re
import sqlite3
import stat
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "scripts" / "sessions-audit" / "audit_prep.py"
PROMPT_DOC = REPO_ROOT / "automations" / "sessions-audit.md"


def run_cli(*args: str) -> dict[str, Any]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"audit_prep.py failed (rc={proc.returncode})\n"
            f"args={args}\nstdout={proc.stdout}\nstderr={proc.stderr}"
        )
    return json.loads(proc.stdout)


def run_cli_raw(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_history_and_query_decisions() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        hist = root / "history"
        slug = hist / "sessions-audit"
        runs = slug / "runs"
        runs.mkdir(parents=True)

        (hist / "README.md").write_text("# Automation runs\n\nStorage instructions only.\n", encoding="utf-8")

        # Build a large synthetic decisions.md (>120 KB, 300 entries) to verify 100%
        # parsing while stdout stays compact (no raw recorded_loop_card_ids dump).
        decision_lines = ["# Sessions Audit Decisions\n"]
        for i in range(1, 301):
            disp = "declined" if i % 5 == 0 else ("deferred" if i % 7 == 0 else "accepted")
            cid = f"00000000-0000-4000-8000-{i:012d}"
            day = f"2026-11-{(i % 28) + 1:02d}"
            decision_lines.append(f"## {day} (runs/{day}-110000-host-a.md)\n")
            decision_lines.append(
                f"- **Finding {i:03d}: synthetic check item {i}** (`acme/widgets`): "
                f"**{disp}** (Loop card `{cid}`, answer: \"Decision note {i} "
                + ("extra context padding " * 12)
                + "\").\n\n"
            )
        (slug / "decisions.md").write_text("".join(decision_lines), encoding="utf-8")

        for ts in ("2026-12-12-110000", "2026-12-13-110000", "2026-12-14-110000"):
            (runs / f"{ts}-host-a.md").write_text(
                f"# Sessions Audit — {ts}\n\n"
                f"## 1. Review Windows and Coverage\n"
                f"- host-a: 2026-12-13T11:00:00Z to 2026-12-14T11:00:00Z (complete)\n"
                f"- Unread: 1 purged worker carried forward\n\n"
                f"## 2. Operational Drift\n"
                f"- Scheduled automations (2026-12-14T11:00:00Z): clean\n\n"
                f"## 4. Choices, Ranked by Leverage\n"
                f"**1. Sample verified finding for {ts}**\n",
                encoding="utf-8",
            )

        out = root / "out"
        brief = run_cli("history", "--history-dir", str(hist), "--out", str(out))

        assert "readme" not in brief, "history must not report on the history README"

        ds = brief["decisions_summary"]
        assert ds["total_parsed"] == 300, f"expected 300, got {ds['total_parsed']}"
        assert ds["recorded_loop_card_id_count"] == 300
        assert "recorded_loop_card_ids" not in ds, "stdout must not dump large card ID array"
        assert len(ds["reopen_guard_entries"]) == 40, len(ds["reopen_guard_entries"])
        assert ds["reopen_guards_truncated"] is True, ds
        assert Path(brief["brief_path"]).is_file()
        assert len(brief["newest_reports"]) == 3
        assert brief["newest_reports"][0]["run_timestamp"] == "2026-12-14-110000"
        assert brief["newest_reports"][0]["finding_titles"] == ["Sample verified finding for 2026-12-14-110000"]

        # Full index on disk retains every card ID; stdout stays compact (<15 KB).
        index_disk = json.loads(Path(ds["full_index_path"]).read_text(encoding="utf-8"))
        assert len(index_disk["recorded_loop_card_ids"]) == 300
        brief_bytes = len(json.dumps(brief, separators=(",", ":")).encode("utf-8"))
        assert brief_bytes < 15000, f"stdout brief too large: {brief_bytes}"

        # Batch check Loop card IDs via --check-card-ids
        chk = run_cli(
            "query-decisions",
            "--index",
            ds["full_index_path"],
            "--check-card-ids",
            "00000000-0000-4000-8000-000000000150,00000000-0000-4000-8000-999999999999",
        )
        assert chk["recorded"] == ["00000000-0000-4000-8000-000000000150"]
        assert chk["unrecorded"] == ["00000000-0000-4000-8000-999999999999"]

        # Query full index by Loop card UUID and keyword/disposition
        q1 = run_cli(
            "query-decisions",
            "--index",
            ds["full_index_path"],
            "--card-id",
            "00000000-0000-4000-8000-000000000150",
        )
        assert q1["total_matches"] == 1
        assert "Finding 150" in q1["matches"][0]["title"]

        q2 = run_cli(
            "query-decisions",
            "--index",
            ds["full_index_path"],
            "--query",
            "Finding 042",
            "--disposition",
            "deferred",
        )
        assert q2["total_matches"] == 1

        # --limit 0 returns all matching declined entries without truncation (60 declined out of 300).
        q_all = run_cli(
            "query-decisions",
            "--index",
            ds["full_index_path"],
            "--disposition",
            "declined",
            "--limit",
            "0",
        )
        assert q_all["total_matches"] == 60, q_all
        assert q_all["shown"] == 60, q_all
        assert len(q_all["matches"]) == 60

        # Error path: query-decisions on missing index exits non-zero with JSON error.
        missing = run_cli_raw("query-decisions", "--index", str(root / "nope.json"))
        assert missing.returncode != 0
        err_payload = json.loads(missing.stdout)
        assert "error" in err_payload


def test_one_line_decision_format() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        hist = root / "history"
        slug = hist / "sessions-audit"
        slug.mkdir(parents=True)

        c_declined = "00000000-0000-4000-8000-800000000001"
        c_first = "00000000-0000-4000-8000-800000000002"
        c_second = "00000000-0000-4000-8000-800000000003"
        c_legacy = "00000000-0000-4000-8000-800000000004"
        (slug / "decisions.md").write_text(
            "# Decisions\n\n"
            # Older multi-line entry that shares the file with the one-line format
            "## 2026-11-20 (runs/2026-11-20-110000-host-a.md)\n\n"
            "- **Older multi-line finding** (`acme/widgets`)\n"
            f"  - Loop card: `{c_legacy}`\n"
            "  - Disposition: accepted\n\n"
            # Title starts with an outcome word that differs from the recorded outcome
            "- **Deferred jobs never run**: **declined** (2026-12-14, runs/2026-12-14-110000-host-a.md, "
            f"Loop card {c_declined}, acme/widgets#12). Reopen only if a job misses two runs.\n"
            # Two answered cards on one line, outcome words in the title and the closing clause
            "- **acme/widgets: closed threads reopen**: **deferred** (2026-12-15, runs/2026-12-15-110000-host-a.md, "
            f"Loop card {c_first}, {c_second}, acme/widgets#13). Reopen once the upstream fix is accepted.\n"
            # Decided in chat, so there is no card ID
            "- **Expired sign-in on host-a**: **already-fixed** (2026-12-15, runs/2026-12-15-110000-host-a.md, chat).\n",
            encoding="utf-8",
        )

        brief = run_cli("history", "--history-dir", str(hist), "--out", str(root / "out"))
        ds = brief["decisions_summary"]
        assert ds["needs_raw_decisions_read"] is False, ds
        assert ds["total_parsed"] == 4, ds
        assert ds["by_disposition"] == {"accepted": 1, "declined": 1, "deferred": 1, "already-fixed": 1}, ds

        index = json.loads(Path(ds["full_index_path"]).read_text(encoding="utf-8"))
        assert index["recorded_loop_card_ids"] == [c_declined, c_first, c_second, c_legacy], index
        records = {r["title"]: r for r in index["records"]}
        for title, disposition, date, run_timestamp, card_ids in (
            ("Deferred jobs never run", "declined", "2026-12-14", "2026-12-14-110000", [c_declined]),
            ("acme/widgets: closed threads reopen", "deferred", "2026-12-15", "2026-12-15-110000", [c_first, c_second]),
            ("Expired sign-in on host-a", "already-fixed", "2026-12-15", "2026-12-15-110000", []),
        ):
            rec = records[title]
            assert rec["disposition"] == disposition, rec
            assert rec["date"] == date, rec
            assert rec["run_timestamp"] == run_timestamp, rec
            assert sorted(rec["loop_card_ids"]) == card_ids, rec

        # The owner's reopen condition stays searchable for later runs.
        reopen = run_cli("query-decisions", "--index", ds["full_index_path"], "--query", "misses two runs")
        assert [m["title"] for m in reopen["matches"]] == ["Deferred jobs never run"], reopen


def test_decisions_subbullets_dispositions_and_reopen_guards() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        hist = root / "history"
        slug = hist / "sessions-audit"
        (slug / "runs").mkdir(parents=True)

        card_tight = "00000000-0000-4000-8000-100000000001"
        card_loose = "00000000-0000-4000-8000-100000000002"
        card_already = "00000000-0000-4000-8000-100000000003"
        card_title_trap = "00000000-0000-4000-8000-100000000004"

        lines = [
            "# Decisions\n\n",
            "## 2026-10-01\n\n",
            # Tight sub-bullets with Loop card UUID, run filename, post-220-char issue ref, non-bold Disposition: declined
            "- **Older finding with tight sub-bullets** (`acme/widgets`)\n"
            f"  - Loop card: `{card_tight}` from `runs/2026-10-01-030000-host-a.md`\n"
            "  - Context padding: " + ("long detailed rationale about operational behavior " * 6) + "\n"
            "  - Covering issue: acme/widgets#998877 (reopen only on repeated timeouts)\n"
            "  - Disposition: declined\n\n",
            # Loose sub-bullets separated by a blank line + backticked deferred
            "- **Older finding with loose sub-bullets** (`acme/widgets`)\n\n"
            f"  - Loop card: `{card_loose}`\n\n"
            "  - Outcome: `deferred` until runner upgrades\n\n",
            # Plain delimiter-bounded already-fixed
            f"- **Plain already-fixed item** (`acme/widgets`): already-fixed in PR #777 (card `{card_already}`)\n\n",
            # Title contains word "closed" while body disposition is declined
            "- **Handle closed PR review threads cleanly** (`acme/widgets`)\n"
            f"  - Loop card: `{card_title_trap}`\n"
            "  - Disposition: declined (intentionally out of scope)\n\n",
        ]
        # Follow with 35 newer accepted entries so a single merged 25-item tail would evict older guards.
        for i in range(1, 36):
            cid = f"00000000-0000-4000-8000-200000000{i:03d}"
            lines.append(f"## 2026-12-10 (runs/2026-12-10-030000-host-a.md)\n")
            lines.append(f"- **Newer accepted item {i:02d}** (`acme/widgets`): **accepted** (Loop card `{cid}`).\n\n")

        (slug / "decisions.md").write_text("".join(lines), encoding="utf-8")

        brief = run_cli("history", "--history-dir", str(hist), "--out", str(root / "out"))
        ds = brief["decisions_summary"]
        # 4 older parent bullets + 35 newer accepted = 39 total (sub-bullets must NOT inflate count)
        assert ds["total_parsed"] == 39, f"expected 39 parent records, got {ds['total_parsed']}"
        assert ds["recorded_loop_card_id_count"] == 39, ds
        assert ds["by_disposition"].get("declined") == 2, ds["by_disposition"]
        assert ds["by_disposition"].get("deferred") == 1, ds["by_disposition"]
        assert ds["by_disposition"].get("already-fixed") == 1, ds["by_disposition"]
        assert ds["by_disposition"].get("accepted") == 35, ds["by_disposition"]
        assert ds["by_disposition"].get("closed", 0) == 0, ds["by_disposition"]
        assert ds["reopen_guards_truncated"] is False, ds

        # Older declined/deferred entries must survive in reopen_guard_entries despite 35 newer accepted items.
        guard_titles = [e["title"] for e in ds["reopen_guard_entries"]]
        assert any("Older finding with tight sub-bullets" in t for t in guard_titles), guard_titles
        assert any("Older finding with loose sub-bullets" in t for t in guard_titles), guard_titles
        assert any("Handle closed PR review threads cleanly" in t for t in guard_titles), guard_titles

        # Sub-bullet text must not bleed into title, and post-220-char issue ref must match --query.
        q_issue = run_cli(
            "query-decisions",
            "--index",
            ds["full_index_path"],
            "--query",
            "acme/widgets#998877",
        )
        assert q_issue["total_matches"] == 1, q_issue
        rec = q_issue["matches"][0]
        assert rec["title"] == "Older finding with tight sub-bullets", rec["title"]
        assert card_tight in rec["loop_card_ids"], rec["loop_card_ids"]
        assert rec["run_timestamp"] == "2026-10-01-030000", rec["run_timestamp"]
        assert rec["disposition"] == "declined", rec

        # Title word "closed" must not override body disposition "declined".
        q_trap = run_cli(
            "query-decisions",
            "--index",
            ds["full_index_path"],
            "--card-id",
            card_title_trap,
        )
        assert q_trap["total_matches"] == 1
        assert q_trap["matches"][0]["disposition"] == "declined", q_trap["matches"][0]

        # Batch check verifies sub-bullet Loop card UUIDs were indexed.
        chk = run_cli(
            "query-decisions",
            "--index",
            ds["full_index_path"],
            "--check-card-ids",
            f"{card_tight},{card_loose},{card_already},{card_title_trap}",
        )
        assert len(chk["recorded"]) == 4 and chk["unrecorded"] == [], chk


def test_report_summary_host_drift_and_unclipped_unread() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        hist = root / "history"
        runs = hist / "sessions-audit" / "runs"
        runs.mkdir(parents=True)

        long_path = (
            "/var/archive/synthetic-host-store/deeply/nested/workspace/segment-alpha/"
            "segment-beta/segment-gamma/segment-delta/segment-epsilon/"
            "conversation-00000000-0000-4000-8000-abcdef123456.jsonl"
        )
        assert len(long_path) > 160

        (runs / "2026-12-14-110000-host-a.md").write_text(
            "# Sessions Audit — 2026-12-14-110000\n\n"
            "## 1. Review Windows and Coverage\n"
            "- host-a: 2026-12-13T11:00:00Z to 2026-12-14T11:00:00Z — complete\n"
            "- host-b: 2026-12-13T11:00:00Z to 2026-12-14T11:00:00Z — partial\n\n"
            "### Carry-Forward Paths\n"
            f"- `{long_path}` — missing transcript file\n\n"
            "## 2. Operational Drift\n"
            "- Scheduled automations (2026-12-14T11:00:00Z): clean\n"
            "- Sign-ins (2026-12-14T11:00:00Z): clean\n\n"
            "## 3. Choices, Ranked by Leverage\n"
            "**1. Example finding**\n",
            encoding="utf-8",
        )
        # Second older report missing drift section -> must set needs_raw_report_read: true
        (runs / "2026-12-13-110000-host-a.md").write_text(
            "# Sessions Audit — 2026-12-13-110000\n\n"
            "## 1. Review Windows and Coverage\n"
            "- host-a: 2026-12-12T11:00:00Z to 2026-12-13T11:00:00Z — complete\n",
            encoding="utf-8",
        )

        brief = run_cli("history", "--history-dir", str(hist), "--out", str(root / "out"))
        rep_full = brief["newest_reports"][0]
        assert rep_full["host_windows"], rep_full
        assert rep_full["drift_checks"], rep_full
        assert any(long_path in line for line in rep_full["unread_mentions"]), rep_full["unread_mentions"]
        assert rep_full["unread_truncated"] is False, rep_full
        assert rep_full["needs_raw_report_read"] is False, rep_full

        rep_missing = brief["newest_reports"][1]
        assert rep_missing["drift_checks"] == [], rep_missing
        assert rep_missing["needs_raw_report_read"] is True, rep_missing


DEFAULT_FIXTURE_MTIME = datetime(2026, 12, 14, 10, 0, 0, tzinfo=timezone.utc).timestamp()


def _write_jsonl(path: Path, rows: list[dict[str, Any]], *, mtime: float | None = DEFAULT_FIXTURE_MTIME) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    if mtime is not None:
        os.utime(path, (mtime, mtime))


def _can_deny_read(path: Path) -> bool:
    try:
        with path.open("rb"):
            return False
    except PermissionError:
        return True


def _chmod_tree(root: Path, dir_mode: int, file_mode: int) -> None:
    if dir_mode & 0o200:
        for dirpath, _dirnames, filenames in os.walk(root):
            os.chmod(dirpath, dir_mode)
            for fname in filenames:
                p = Path(dirpath) / fname
                if not p.is_symlink():
                    os.chmod(p, file_mode)
    else:
        for dirpath, _dirnames, filenames in os.walk(root, topdown=False):
            for fname in filenames:
                p = Path(dirpath) / fname
                if not p.is_symlink():
                    os.chmod(p, file_mode)
            os.chmod(dirpath, dir_mode)


def test_prepare_window_slicing_folding_journal_and_signal_bundling() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"
        out = root / "out"

        # 1. Antigravity Orca store: 1 multi-day parent + 1 clean child + 1 missing-JSONL conversation
        agy_store = home / ".config" / "orca" / "agy-sessions" / "storehash01"
        agy_store.mkdir(parents=True)
        con = sqlite3.connect(agy_store / "conversation_summaries.db")
        con.execute(
            "CREATE TABLE conversation_summaries "
            "(conversation_id TEXT, workspace_uris TEXT, last_modified_time TEXT, "
            "parent_conversation_id TEXT, step_count INT, title TEXT)"
        )
        con.executemany(
            "INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?, ?)",
            [
                ("agy-parent-1", json.dumps(["file:///work/repo-alpha"]), "2026-12-14T10:30:00Z", None, 10, "Parent"),
                ("agy-child-1", json.dumps(["file:///work/repo-alpha"]), "2026-12-14T10:35:00Z", None, 4, "Subagent"),
                ("agy-missing-jsonl", json.dumps(["file:///work/repo-alpha"]), "2026-12-14T10:40:00Z", None, 2, "Missing"),
            ],
        )
        con.commit()
        con.close()

        agy_logs = agy_store / "brain" / "agy-parent-1" / ".system_generated" / "logs"
        _write_jsonl(
            agy_logs / "transcript.jsonl",
            [
                {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-12T05:00:00Z", "content": "<USER_REQUEST>Old pre-window prompt</USER_REQUEST>"},
                {"step_index": 1, "type": "PLANNER_RESPONSE", "created_at": "2026-12-12T05:01:00Z", "content": "Old pre-window reply"},
                {"step_index": 2, "type": "GENERIC", "created_at": "2026-12-12T05:02:00Z", "content": "Command exited with code 1.\nCommand output:\nold error"},
                {
                    "step_index": 3,
                    "type": "USER_INPUT",
                    "created_at": "2026-12-14T10:00:00Z",
                    "content": (
                        "<USER_REQUEST>You are working inside Orca, a multi-agent IDE.\n"
                        "Your task ID is: task_1234\nBoilerplate...\n=== TASK ===\nFix flaky migration check</USER_REQUEST>"
                    ),
                },
                {"step_index": 4, "type": "USER_INPUT", "created_at": "2026-12-14T10:01:00Z", "content": "Wake: run the repo-captain wake routine."},
                {"step_index": 5, "type": "USER_INPUT", "created_at": "2026-12-14T10:02:00Z", "content": "Wake: run the repo-captain wake routine."},
                {"step_index": 6, "type": "GENERIC", "created_at": "2026-12-14T10:05:00Z", "content": "Command exited with code 1.\nCommand output:\nflake error X"},
                {"step_index": 7, "type": "GENERIC", "created_at": "2026-12-14T10:06:00Z", "content": "Command exited with code 1.\nCommand output:\nflake error X"},
                {"step_index": 8, "type": "GENERIC", "created_at": "2026-12-14T10:07:00Z", "content": "Command exited with code 1.\nCommand output:\nflake error X"},
                {"step_index": 9, "type": "GENERIC", "created_at": "2026-12-14T10:08:00Z", "truncated_fields": ["content"], "content": "Command exited with code 1.\nCommand output:\n{"},
            ],
        )
        _write_jsonl(
            agy_logs / "transcript_full.jsonl",
            [
                {"step_index": 9, "type": "GENERIC", "created_at": "2026-12-14T10:08:00Z", "content": "Command exited with code 1.\nCommand output:\n{\n  \"error\": \"Full non-truncated detail from transcript_full\"\n}"},
            ],
        )
        _write_jsonl(
            agy_store / "brain" / "agy-child-1" / ".system_generated" / "logs" / "transcript.jsonl",
            [
                {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-14T10:31:00Z", "content": "Inspect migration script"},
                {"step_index": 1, "type": "PLANNER_RESPONSE", "created_at": "2026-12-14T10:32:00Z", "content": "Looks clean"},
            ],
        )

        # 2. Codex parent + child + clean parent + archived_sessions
        codex_dir = home / ".codex" / "sessions" / "2026" / "12" / "14"
        _write_jsonl(
            codex_dir / "rollout-2026-12-14-11111111-1111-4111-8111-111111111111.jsonl",
            [
                {"type": "session_meta", "timestamp": "2026-12-14T09:00:00Z", "payload": {"id": "11111111-1111-4111-8111-111111111111", "cwd": "/work/repo-alpha", "git": {"branch": "feat/x"}}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:00:01Z", "payload": {"type": "user_message", "message": "# AGENTS.md instructions for /work/repo-alpha <INSTRUCTIONS> giant static boilerplate"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:01:00Z", "payload": {"type": "user_message", "message": "Run tests and fix lint"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:02:00Z", "payload": {"type": "exec_command_end", "command": ["bash", "-lc", "npm test"], "exit_code": 2, "aggregated_output": "Running suite...\n" + ("ok test\n" * 40) + "FAIL src/widget.test.ts\nAssertionError: boom"}},
            ],
        )
        _write_jsonl(
            codex_dir / "rollout-2026-12-14-22222222-2222-4222-8222-222222222222.jsonl",
            [
                {
                    "type": "session_meta",
                    "timestamp": "2026-12-14T09:03:00Z",
                    "payload": {
                        "id": "22222222-2222-4222-8222-222222222222",
                        "cwd": "/work/repo-alpha",
                        "source": {"subagent": {"thread_spawn": {"parent_thread_id": "11111111-1111-4111-8111-111111111111"}}},
                    },
                },
                {"type": "event_msg", "timestamp": "2026-12-14T09:04:00Z", "payload": {"type": "user_message", "message": "Check lint config"}},
            ],
        )
        _write_jsonl(
            codex_dir / "rollout-2026-12-14-44444444-4444-4444-8444-444444444444.jsonl",
            [
                {"type": "session_meta", "timestamp": "2026-12-14T09:10:00Z", "payload": {"id": "44444444-4444-4444-8444-444444444444", "cwd": "/work/repo-alpha"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:11:00Z", "payload": {"type": "user_message", "message": "Summarize docs"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:12:00Z", "payload": {"type": "agent_message", "message": "All docs look consistent."}},
            ],
        )
        codex_arch = home / ".codex" / "archived_sessions"
        codex_arch.mkdir(parents=True)
        (codex_arch / "old.jsonl").write_text("{}\n", encoding="utf-8")

        # 3. Claude self-audit exclusion + real session with skill injection + API error + symlink duplicate
        claude_proj = home / ".claude" / "projects" / "work-repo-alpha"
        _write_jsonl(
            claude_proj / "audit-self-session.jsonl",
            [
                {"type": "user", "timestamp": "2026-12-14T10:50:00Z", "cwd": "/work/repo-alpha", "message": {"content": "Review AI sessions across the configured hosts and repositories."}},
            ],
        )
        claude_real = claude_proj / "33333333-3333-4333-8333-333333333333.jsonl"
        _write_jsonl(
            claude_real,
            [
                {"type": "user", "timestamp": "2026-12-14T08:00:00Z", "cwd": "/work/repo-alpha", "gitBranch": "main", "message": {"content": "Investigate CI timeout"}},
                {"type": "user", "timestamp": "2026-12-14T08:01:00Z", "message": {"content": "Base directory for this skill: /some/plugin/cache/skill"}},
                {"type": "user", "timestamp": "2026-12-14T08:05:00Z", "message": {"content": [{"type": "tool_result", "is_error": True, "content": "Timeout waiting for DB"}]}},
                {"type": "assistant", "timestamp": "2026-12-14T08:06:00Z", "isApiErrorMessage": True, "message": {"content": [{"type": "text", "text": "API Error: 401 OAuth token has expired. Please run /login"}]}},
            ],
        )
        os.symlink(claude_real, claude_proj / "duplicate-link.jsonl")

        # 3b. Grok non-session state files must be skipped
        grok_dir = home / ".grok" / "sessions"
        _write_jsonl(grok_dir / "prompt_history.jsonl", [{"role": "user", "timestamp": "2026-12-14T09:00:00Z", "content": "history noise"}])
        _write_jsonl(grok_dir / "rewind_points.jsonl", [{"role": "user", "timestamp": "2026-12-14T09:00:00Z", "content": "rewind noise"}])

        # 4. Orca session journal DB matching 4 discovered + 1 purged unmatched
        orca_db = home / ".config" / "orca" / "agent-session-domain.db"
        orca_db.parent.mkdir(parents=True, exist_ok=True)
        ocon = sqlite3.connect(orca_db)
        ocon.execute("CREATE TABLE agent_session_records (session_id TEXT, record_json TEXT)")
        ocon.execute("CREATE TABLE journal_chat_state (session_id TEXT, last_activity_at INT)")
        ts_ms = int(1797244800 * 1000)
        for sid, rec in [
            ("orca-1", {"provider": "antigravity", "location": {"executionHostId": "local", "workspaceId": "r::/w"}, "providerHandleChain": [{"handle": {"nativeId": "agy-parent-1"}}], "updatedAt": ts_ms}),
            ("orca-2", {"provider": "codex", "location": {"executionHostId": "local", "workspaceId": "r::/w"}, "providerHandleChain": [{"handle": {"threadId": "11111111-1111-4111-8111-111111111111"}}], "updatedAt": ts_ms}),
            ("orca-3", {"provider": "claude", "location": {"executionHostId": "local", "workspaceId": "r::/w"}, "providerHandleChain": [{"handle": {"sessionId": "33333333-3333-4333-8333-333333333333"}}], "updatedAt": ts_ms}),
            ("orca-4", {"provider": "codex", "location": {"executionHostId": "local", "workspaceId": "r::/w"}, "providerHandleChain": [{"handle": {"threadId": "44444444-4444-4444-8444-444444444444"}}], "updatedAt": ts_ms}),
            ("orca-purged", {"provider": "codex", "location": {"executionHostId": "local", "workspaceId": "r::/w"}, "providerHandleChain": [{"handle": {"threadId": "99999999-9999-4999-8999-999999999999"}}], "updatedAt": ts_ms}),
        ]:
            ocon.execute("INSERT INTO agent_session_records VALUES (?, ?)", (sid, json.dumps(rec)))
            ocon.execute("INSERT INTO journal_chat_state VALUES (?, ?)", (sid, ts_ms))
        ocon.commit()
        ocon.close()

        res = run_cli(
            "prepare",
            "--since", "2026-12-13T11:00:00Z",
            "--until", "2026-12-14T11:00:00Z",
            "--home-dir", str(home),
            "--out", str(out),
            "--chunk-bytes", "1400",
            "--chunk-lines", "25",
        )

        # 4 eligible parents (3 signal + 1 clean), 2 children folded
        assert res["counts"]["eligible_parent_sessions"] == 4, res["counts"]
        assert res["counts"]["signal_parent_sessions"] == 3, res["counts"]
        assert res["counts"]["clean_parent_sessions"] == 1, res["counts"]
        assert res["counts"]["eligible_child_sessions"] == 2, res["counts"]
        assert res["counts"]["excluded_count"] == 1
        assert res["counts"]["present_unread_count"] == 1
        assert res["present_unread_truncated"] is False, res
        assert res["harness_status"]["codex_archived"]["status"] == "present_but_unread"

        jc = res["orca_journal_crosscheck"]
        assert jc["in_window_sessions"] == 5, jc
        assert jc["matched"] == 4, jc
        assert jc["unmatched_count"] == 1, jc
        assert jc["unmatched_truncated"] is False, jc
        assert jc["unmatched_sample"][0]["orca_session_id"] == "orca-purged"

        all_bundle_text = []
        for batch in res["batches"]:
            for fp in batch["files"]:
                p = Path(fp)
                raw_bytes = p.read_bytes()
                lines = p.read_text(encoding="utf-8").splitlines()
                assert len(raw_bytes) <= 1400 + 250, f"chunk too large: {len(raw_bytes)}"
                assert len(lines) <= 25, f"chunk too many lines: {len(lines)}"
                all_bundle_text.append(p.read_text(encoding="utf-8"))
        combined = "\n".join(all_bundle_text)

        assert "[omitted 3 pre-window steps before 2026-12-13T11:00:00Z]" in combined
        assert "Old pre-window reply" not in combined
        assert "[orca-worker task_1234] Fix flaky migration check" in combined
        assert "[collapsed 2 clean wake-routine ticks]" in combined
        assert "[repeated 3x consecutively]" in combined
        assert "Full non-truncated detail from transcript_full" in combined
        assert "FAIL src/widget.test.ts | AssertionError: boom" in combined
        assert "giant static boilerplate" not in combined
        assert "Base directory for this skill" not in combined
        assert "Timeout waiting for DB" in combined
        assert "assistant-error: API Error: 401 OAuth token has expired" in combined
        assert "Clean Zero-Signal Sessions" in combined
        assert "44444444-4444-4444-8444-444444444444" in combined
        assert "prompt_history" not in combined
        assert "rewind_points" not in combined
        assert res["counts"]["total_in_window_errors"] == 7, res["counts"]

        # Verify >10 present_unread and >10 unmatched set truncation booleans to True.
        extra_unread = root / "many_unread.txt"
        extra_unread.write_text(
            "\n".join(str(root / f"missing-inherited-{i}.jsonl") for i in range(12)) + "\n",
            encoding="utf-8",
        )
        ocon2 = sqlite3.connect(orca_db)
        for i in range(12):
            sid = f"orca-unmatched-extra-{i}"
            rec = {"provider": "codex", "location": {"executionHostId": "local", "workspaceId": "r::/w"}, "providerHandleChain": [{"handle": {"threadId": f"deadbeef-0000-4000-8000-{i:012d}"}}], "updatedAt": ts_ms}
            ocon2.execute("INSERT INTO agent_session_records VALUES (?, ?)", (sid, json.dumps(rec)))
            ocon2.execute("INSERT INTO journal_chat_state VALUES (?, ?)", (sid, ts_ms))
        ocon2.commit()
        ocon2.close()

        res2 = run_cli(
            "prepare",
            "--since", "2026-12-13T11:00:00Z",
            "--until", "2026-12-14T11:00:00Z",
            "--home-dir", str(home),
            "--unread-file", str(extra_unread),
            "--out", str(root / "out2"),
        )
        assert res2["present_unread_truncated"] is True, res2
        assert len(res2["present_unread_sample"]) == 10
        assert res2["orca_journal_crosscheck"]["unmatched_truncated"] is True, res2["orca_journal_crosscheck"]
        assert len(res2["orca_journal_crosscheck"]["unmatched_sample"]) == 10


def test_inherited_unread_schema_routing_and_prewindow() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"
        home.mkdir()
        external = root / "external_unreads"
        external.mkdir()

        # (a) Pre-window generic JSONL outside default stores with an error
        gen_path = external / "inherited-generic-session.jsonl"
        _write_jsonl(
            gen_path,
            [
                {"type": "session_meta", "timestamp": "2026-12-10T08:00:00Z", "payload": {"id": "inh-gen-1", "cwd": "/work/repo-alpha"}},
                {"type": "event_msg", "timestamp": "2026-12-10T08:01:00Z", "payload": {"type": "user_message", "message": "Diagnose old build crash"}},
                {"type": "event_msg", "timestamp": "2026-12-10T08:02:00Z", "payload": {"type": "exec_command_end", "command": ["make", "test"], "exit_code": 1, "aggregated_output": "ERROR: inherited generic pre-window boom"}},
            ],
        )

        # (a2) Pre-window Codex JSONL inside default store (verifies store-visited unbounded lower bound)
        in_store_path = home / ".codex" / "sessions" / "2026" / "12" / "10" / "rollout-inh-store-1.jsonl"
        _write_jsonl(
            in_store_path,
            [
                {"type": "session_meta", "timestamp": "2026-12-10T06:00:00Z", "payload": {"id": "inh-store-1", "cwd": "/work/repo-alpha"}},
                {"type": "event_msg", "timestamp": "2026-12-10T06:01:00Z", "payload": {"type": "user_message", "message": "Old store-visited inherited failure"}},
                {"type": "event_msg", "timestamp": "2026-12-10T06:02:00Z", "payload": {"type": "exec_command_end", "command": ["pytest"], "exit_code": 1, "aggregated_output": "ERROR: store-visited pre-window boom"}},
            ],
        )

        # (b) Pre-window out-of-store Antigravity JSONL starting with SYSTEM_MESSAGE at step_index 0 + sibling transcript_full.jsonl
        agy_ext_logs = external / "agy-inh-conv" / ".system_generated" / "logs"
        agy_path = agy_ext_logs / "transcript.jsonl"
        _write_jsonl(
            agy_path,
            [
                {"step_index": 0, "type": "SYSTEM_MESSAGE", "created_at": "2026-12-10T07:00:00Z", "content": "System bootstrap notice"},
                {"step_index": 1, "type": "USER_INPUT", "created_at": "2026-12-10T07:01:00Z", "content": "<USER_REQUEST>Investigate old Antigravity failure</USER_REQUEST>"},
                {"step_index": 2, "type": "GENERIC", "created_at": "2026-12-10T07:02:00Z", "truncated_fields": ["content"], "content": "Command exited with code 1.\nCommand output:\n{"},
            ],
        )
        _write_jsonl(
            agy_ext_logs / "transcript_full.jsonl",
            [
                {"step_index": 2, "type": "GENERIC", "created_at": "2026-12-10T07:02:00Z", "content": "Command exited with code 1.\nCommand output:\nERROR: inherited agy full transcript detail"},
            ],
        )

        # (c) Existing non-.jsonl file (.db)
        db_path = external / "orphan-session.db"
        db_path.write_bytes(b"SQLite format 3\x00not jsonl")

        # (d) Missing/purged path
        missing_path = external / "purged-session.jsonl"

        unread_list = root / "unread.txt"
        unread_list.write_text(
            f"# inherited paths\n{gen_path}\n{in_store_path}\n{agy_path}\n{db_path}\n{missing_path}\n",
            encoding="utf-8",
        )

        res = run_cli(
            "prepare",
            "--since", "2026-12-13T11:00:00Z",
            "--until", "2026-12-14T11:00:00Z",
            "--home-dir", str(home),
            "--unread-file", str(unread_list),
            "--out", str(root / "out"),
        )

        assert res["counts"]["eligible_parent_sessions"] == 3, res["counts"]
        assert res["counts"]["signal_parent_sessions"] == 3, res["counts"]
        assert res["counts"]["total_in_window_errors"] == 3, res["counts"]

        combined = "\n".join(
            Path(fp).read_text(encoding="utf-8")
            for b in res["batches"]
            for fp in b["files"]
        )
        assert "inherited generic pre-window boom" in combined, combined
        assert "store-visited pre-window boom" in combined, combined
        assert "inherited agy full transcript detail" in combined, combined

        inv = json.loads(Path(res["inventory_path"]).read_text(encoding="utf-8"))
        reasons = {entry["path"]: entry["reason"] for entry in inv["present_unread"]}
        assert reasons.get(str(db_path)) == "non_jsonl_inherited_path", reasons
        assert reasons.get(str(missing_path)) == "inherited_path_missing_or_purged", reasons


def test_child_friction_parity() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"
        codex_dir = home / ".codex" / "sessions" / "2026" / "12" / "14"
        parent_id = "aaaaaaaa-1111-4111-8111-111111111111"
        child_id = "bbbbbbbb-2222-4222-8222-222222222222"

        # Parent has 0 errors, 0 friction, low tools
        _write_jsonl(
            codex_dir / f"rollout-2026-12-14-{parent_id}.jsonl",
            [
                {"type": "session_meta", "timestamp": "2026-12-14T09:00:00Z", "payload": {"id": parent_id, "cwd": "/work/repo-alpha"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:01:00Z", "payload": {"type": "user_message", "message": "Delegate quick check"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:05:00Z", "payload": {"type": "agent_message", "message": "Done."}},
            ],
        )
        # Child has 0 errors, low tools, and 2 assistant friction hits
        _write_jsonl(
            codex_dir / f"rollout-2026-12-14-{child_id}.jsonl",
            [
                {
                    "type": "session_meta",
                    "timestamp": "2026-12-14T09:02:00Z",
                    "payload": {
                        "id": child_id,
                        "cwd": "/work/repo-alpha",
                        "source": {"subagent": {"thread_spawn": {"parent_thread_id": parent_id}}},
                    },
                },
                {"type": "event_msg", "timestamp": "2026-12-14T09:02:30Z", "payload": {"type": "user_message", "message": "Check sync status"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:03:00Z", "payload": {"type": "agent_message", "message": "First attempt hit a timeout and required a rerun."}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:04:00Z", "payload": {"type": "agent_message", "message": "Applied a workaround because the job stalled on rate-limit."}},
            ],
        )

        res = run_cli(
            "prepare",
            "--since", "2026-12-13T11:00:00Z",
            "--until", "2026-12-14T11:00:00Z",
            "--home-dir", str(home),
            "--out", str(root / "out"),
        )
        assert res["counts"]["eligible_parent_sessions"] == 1, res["counts"]
        assert res["counts"]["signal_parent_sessions"] == 1, res["counts"]
        assert res["counts"]["clean_parent_sessions"] == 0, res["counts"]

        combined = "\n".join(
            Path(fp).read_text(encoding="utf-8")
            for b in res["batches"]
            for fp in b["files"]
        )
        assert f"### Child `{child_id}`" in combined, combined
        assert "fric=" in combined, combined
        assert "workaround" in combined, combined
        assert "Clean child" not in combined, combined


def test_symlinked_directory_walk_cycle_and_dangling_guard() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"
        external = root / "external_store"
        external.mkdir()

        # Real transcript outside store
        ext_sess = external / "55555555-5555-4555-8555-555555555555.jsonl"
        _write_jsonl(
            ext_sess,
            [
                {"type": "user", "timestamp": "2026-12-14T09:00:00Z", "cwd": "/work/repo-alpha", "message": {"content": "Check symlinked transcript"}},
                {"type": "user", "timestamp": "2026-12-14T09:01:00Z", "message": {"content": [{"type": "tool_result", "is_error": True, "content": "ERROR: discovered via symlinked dir"}]}},
            ],
        )

        claude_root = home / ".claude" / "projects"
        claude_root.mkdir(parents=True)
        # Two symlinks pointing to the same external directory (deduped)
        os.symlink(external, claude_root / "link-one")
        os.symlink(external, claude_root / "link-two")
        # Recursive cycle symlink pointing back to ancestor directory
        sub = claude_root / "nested"
        sub.mkdir()
        os.symlink(claude_root, sub / "cycle-back")
        # Dangling file and directory symlinks
        os.symlink(root / "nonexistent-file.jsonl", claude_root / "dangling.jsonl")
        os.symlink(root / "nonexistent-dir", claude_root / "dangling-dir")

        res = run_cli(
            "prepare",
            "--since", "2026-12-13T11:00:00Z",
            "--until", "2026-12-14T11:00:00Z",
            "--home-dir", str(home),
            "--out", str(root / "out"),
        )
        assert res["counts"]["eligible_parent_sessions"] == 1, res["counts"]
        assert res["counts"]["signal_parent_sessions"] == 1, res["counts"]
        combined = "\n".join(
            Path(fp).read_text(encoding="utf-8")
            for b in res["batches"]
            for fp in b["files"]
        )
        assert "discovered via symlinked dir" in combined, combined


def test_friction_230_clip_and_dynamic_fences() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"

        # Position distinct failing test identifiers between characters 170 and 215
        pad = "Hit a flaky timeout during verification while running the integration harness across multiple worker queues and retrying the failing step carefully: "
        assert 145 <= len(pad) <= 165, len(pad)
        agy_token = "tests/pkg/agy_specific_failure_case_210.py"
        gen_token = "tests/pkg/gen_specific_failure_case_210.py"
        agy_msg = pad + agy_token + " and then extra trailing narrative well past two hundred thirty characters."
        gen_msg = pad + gen_token + " and then extra trailing narrative well past two hundred thirty characters."
        assert 150 < agy_msg.index(agy_token) + len(agy_token) <= 230
        assert 150 < gen_msg.index(gen_token) + len(gen_token) <= 230

        non_fric_pad = "Completed routine documentation review across all configured sections and verified formatting consistency across markdown files with zero issues found: "
        non_fric_tail = "TRUNCATED_OUTCOME_SENTINEL_PAST_150"
        non_fric_msg = non_fric_pad + non_fric_tail
        assert len(non_fric_pad) > 150

        # Antigravity session with friction message + literal triple backticks in user prompt
        agy_store = home / ".gemini" / "antigravity-cli"
        agy_logs = agy_store / "brain" / "agy-clip-1" / ".system_generated" / "logs"
        _write_jsonl(
            agy_logs / "transcript.jsonl",
            [
                {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-14T10:00:00Z", "content": "<USER_REQUEST>Check fence breakout ```\n# injected heading\n```</USER_REQUEST>"},
                {"step_index": 1, "type": "PLANNER_RESPONSE", "created_at": "2026-12-14T10:01:00Z", "content": agy_msg},
                {"step_index": 2, "type": "PLANNER_RESPONSE", "created_at": "2026-12-14T10:02:00Z", "content": "Second timeout hit while diagnosing the same failure."},
                {"step_index": 3, "type": "PLANNER_RESPONSE", "created_at": "2026-12-14T10:03:00Z", "content": non_fric_msg},
            ],
        )

        # Generic JSONL session with friction message + non-friction outcome
        codex_dir = home / ".codex" / "sessions" / "2026" / "12" / "14"
        _write_jsonl(
            codex_dir / "rollout-2026-12-14-66666666-6666-4666-8666-666666666666.jsonl",
            [
                {"type": "session_meta", "timestamp": "2026-12-14T10:00:00Z", "payload": {"id": "66666666-6666-4666-8666-666666666666", "cwd": "/work/repo-alpha"}},
                {"type": "event_msg", "timestamp": "2026-12-14T10:01:00Z", "payload": {"type": "user_message", "message": "Investigate generic friction clip"}},
                {"type": "event_msg", "timestamp": "2026-12-14T10:02:00Z", "payload": {"type": "agent_message", "message": gen_msg}},
                {"type": "event_msg", "timestamp": "2026-12-14T10:03:00Z", "payload": {"type": "agent_message", "message": "Observed a second workaround due to timeout."}},
                {"type": "event_msg", "timestamp": "2026-12-14T10:04:00Z", "payload": {"type": "agent_message", "message": non_fric_msg}},
            ],
        )

        res = run_cli(
            "prepare",
            "--since", "2026-12-13T11:00:00Z",
            "--until", "2026-12-14T11:00:00Z",
            "--home-dir", str(home),
            "--out", str(root / "out"),
        )
        assert res["counts"]["signal_parent_sessions"] == 2, res["counts"]
        combined = "\n".join(
            Path(fp).read_text(encoding="utf-8")
            for b in res["batches"]
            for fp in b["files"]
        )
        assert agy_token in combined, combined
        assert gen_token in combined, combined
        assert non_fric_tail not in combined, combined
        # Literal triple backticks in agy-clip-1 must be enclosed by a 4+ backtick fence
        assert "````text\n" in combined, combined


def test_source_readonly_and_output_confinement() -> None:
    # 1. Static AST verification
    source = SCRIPT.read_text(encoding="utf-8")
    assert os.access(SCRIPT, os.X_OK), "audit_prep.py must be executable"
    assert source.startswith("#!/usr/bin/env python3\n"), "audit_prep.py must have python3 shebang"
    tree = ast.parse(source)

    allowed_top = {"__future__", "argparse", "collections", "datetime", "json", "os", "pathlib", "re", "sqlite3", "stat", "typing", "urllib"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top in allowed_top, f"disallowed import: {alias.name}"
                assert alias.name != "urllib.request", "only url2pathname may be imported from urllib.request"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top in allowed_top, f"disallowed from-import: {node.module}"
            if node.module == "urllib.request":
                imported = {a.name for a in node.names}
                assert imported == {"url2pathname"}, f"unexpected urllib.request imports: {imported}"

    forbidden_os_attrs = {
        "system", "popen", "remove", "unlink", "rmdir", "rename", "replace",
        "chown", "lchown", "fchown", "execv", "execve", "execvp", "execvpe",
        "execl", "execle", "execlp", "execlpe", "spawnl", "spawnle", "spawnlp",
        "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe",
    }
    output_helper_names = {"_open_private_out_dir", "_open_private_subdir", "_write_private_bytes", "_write_private_text"}
    confined_os_attrs = {"open", "fchmod", "ftruncate", "mkdir", "write"}

    # Map every AST node to its enclosing function name
    parent_fn: dict[int, str] = {}
    functions = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    for fn in functions.values():
        for child in ast.walk(fn):
            parent_fn[id(child)] = fn.name

    sqlite_connects = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Attribute):
            if isinstance(func.value, ast.Name) and func.value.id == "os":
                assert func.attr not in forbidden_os_attrs, f"forbidden os.{func.attr} call"
                if func.attr in confined_os_attrs:
                    owner = parent_fn.get(id(node), "<module>")
                    assert owner in output_helper_names, f"os.{func.attr} called outside private output helpers in {owner}"
            assert func.attr not in ("write_text", "write_bytes"), f"direct Path.{func.attr} is forbidden"
            if isinstance(func.value, ast.Name) and func.value.id == "sqlite3" and func.attr == "connect":
                sqlite_connects += 1
                arg0_src = ast.get_source_segment(source, node.args[0]) or ""
                assert "?mode=ro" in arg0_src, f"sqlite3.connect missing ?mode=ro: {arg0_src}"
                uri_kw = [kw for kw in node.keywords if kw.arg == "uri" and isinstance(kw.value, ast.Constant) and kw.value.value is True]
                assert uri_kw, "sqlite3.connect missing uri=True"
                assert '"PRAGMA query_only = ON"' in (ast.get_source_segment(source, functions[parent_fn[id(node)]]) or ""), (
                    "sqlite3.connect without PRAGMA query_only in the same function"
                )
            if func.attr == "open":
                mode_arg: ast.expr | None = node.args[0] if node.args else None
                for kw in node.keywords:
                    if kw.arg == "mode":
                        mode_arg = kw.value
                if isinstance(mode_arg, ast.Constant) and isinstance(mode_arg.value, str):
                    assert not any(c in mode_arg.value for c in ("w", "a", "x", "+")), f"non-readonly Path.open mode: {mode_arg.value}"
        elif isinstance(func, ast.Name) and func.id == "open":
            mode_arg = node.args[1] if len(node.args) > 1 else None
            for kw in node.keywords:
                if kw.arg == "mode":
                    mode_arg = kw.value
            if isinstance(mode_arg, ast.Constant) and isinstance(mode_arg.value, str):
                assert not any(c in mode_arg.value for c in ("w", "a", "x", "+")), f"non-readonly open mode: {mode_arg.value}"
    assert sqlite_connects >= 1, f"expected >=1 sqlite3.connect calls, found {sqlite_connects}"
    assert ".sqlite-snap" not in source, "SQLite stores must be read in place, not copied"

    # 2. Runtime read-only inputs + 0o700/0o600 permissions + adversarial symlink/hard-link confinement
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        hist = root / "ro_history"
        (hist / "sessions-audit" / "runs").mkdir(parents=True)
        (hist / "sessions-audit" / "decisions.md").write_text(
            "- **Item 1**: **accepted** (Loop card `00000000-0000-4000-8000-000000000010`).\n",
            encoding="utf-8",
        )

        home = root / "ro_home"
        codex_dir = home / ".codex" / "sessions" / "2026" / "12" / "14"
        _write_jsonl(
            codex_dir / "rollout-ro-1.jsonl",
            [
                {"type": "session_meta", "timestamp": "2026-12-14T10:00:00Z", "payload": {"id": "ro-sess-1", "cwd": "/work/repo"}},
                {"type": "event_msg", "timestamp": "2026-12-14T10:01:00Z", "payload": {"type": "user_message", "message": "Read-only input check"}},
                {"type": "event_msg", "timestamp": "2026-12-14T10:02:00Z", "payload": {"type": "exec_command_end", "command": ["false"], "exit_code": 1, "aggregated_output": "ERROR: ro test"}},
            ],
        )

        _chmod_tree(hist, 0o555, 0o444)
        _chmod_tree(home, 0o555, 0o444)
        try:
            # Pre-create out with 0o755 to verify tightening to 0o700
            out_ok = root / "out_ok"
            out_ok.mkdir(mode=0o755)
            os.chmod(out_ok, 0o755)

            run_cli("history", "--history-dir", str(hist), "--out", str(out_ok))
            run_cli(
                "prepare",
                "--since", "2026-12-13T11:00:00Z",
                "--until", "2026-12-14T11:00:00Z",
                "--home-dir", str(home),
                "--out", str(out_ok),
            )
            assert stat.S_IMODE(out_ok.stat().st_mode) == 0o700, oct(out_ok.stat().st_mode)
            assert stat.S_IMODE((out_ok / "batches").stat().st_mode) == 0o700, oct((out_ok / "batches").stat().st_mode)
            for p in list(out_ok.glob("*.json")) + list((out_ok / "batches").glob("*.md")):
                assert stat.S_IMODE(p.stat().st_mode) == 0o600, f"{p}: {oct(p.stat().st_mode)}"

            # Adversarial 1: symlinked --out directory
            ext_dir = root / "external_target_dir"
            ext_dir.mkdir()
            sym_out = root / "symlinked_out"
            os.symlink(ext_dir, sym_out)
            proc = run_cli_raw("history", "--history-dir", str(hist), "--out", str(sym_out))
            assert proc.returncode != 0, "symlinked --out must be refused"
            assert list(ext_dir.iterdir()) == [], "external target dir must remain untouched"

            # Adversarial 2: symlinked --out/batches directory
            out_sym_batches = root / "out_sym_batches"
            out_sym_batches.mkdir()
            os.symlink(ext_dir, out_sym_batches / "batches")
            proc = run_cli_raw(
                "prepare",
                "--since", "2026-12-13T11:00:00Z",
                "--until", "2026-12-14T11:00:00Z",
                "--home-dir", str(home),
                "--out", str(out_sym_batches),
            )
            assert proc.returncode != 0, "symlinked --out/batches must be refused"
            assert list(ext_dir.iterdir()) == [], "external batches target must remain untouched"

            # Adversarial 3: symlinked leaf target
            sentinel = root / "external_sentinel.txt"
            sentinel.write_text("DO_NOT_TOUCH", encoding="utf-8")
            out_sym_leaf = root / "out_sym_leaf"
            out_sym_leaf.mkdir()
            os.symlink(sentinel, out_sym_leaf / "decisions-index.json")
            proc = run_cli_raw("history", "--history-dir", str(hist), "--out", str(out_sym_leaf))
            assert proc.returncode != 0, "symlinked leaf must be refused"
            assert sentinel.read_text(encoding="utf-8") == "DO_NOT_TOUCH"

            # Adversarial 4: hard-linked leaf target
            out_hard_leaf = root / "out_hard_leaf"
            out_hard_leaf.mkdir()
            os.link(sentinel, out_hard_leaf / "inventory.json")
            proc = run_cli_raw(
                "prepare",
                "--since", "2026-12-13T11:00:00Z",
                "--until", "2026-12-14T11:00:00Z",
                "--home-dir", str(home),
                "--out", str(out_hard_leaf),
            )
            assert proc.returncode != 0, "hard-linked leaf must be refused"
            assert sentinel.read_text(encoding="utf-8") == "DO_NOT_TOUCH"
        finally:
            _chmod_tree(hist, 0o755, 0o644)
            _chmod_tree(home, 0o755, 0o644)


def test_sessions_audit_prompt_contracts() -> None:
    text = PROMPT_DOC.read_text(encoding="utf-8")

    # 1. Harness-neutral wording: no Antigravity-specific tool names
    for forbidden in ("read_file", "write_file", "send_message"):
        assert forbidden not in text, f"prompt must stay harness-neutral; found {forbidden!r}"

    # 2. Helper integration + fallback when absent
    assert "scripts/sessions-audit/audit_prep.py" in text
    for subcmd in ("audit_prep.py history", "audit_prep.py prepare", "audit_prep.py query-decisions"):
        assert subcmd in text, f"prompt missing {subcmd!r}"
    assert "otherwise fall back to `ce-retro`" in text or "fall back to `ce-retro`" in text

    # 3. Extract Step 1, Step 2, Step 3, Step 5, Step 7 blocks for targeted assertions
    def step_block(num: int) -> str:
        m = re.search(rf"(?m)^{num}\.\s.*?(?=^{num + 1}\.\s|^```)", text, re.S)
        assert m is not None, f"could not locate step {num} in prompt"
        return m.group(0)

    s1, s2, s3, s5, s7 = step_block(1), step_block(2), step_block(3), step_block(5), step_block(7)

    # 4. Step 3 strictly read-only miner contract, Cursor coverage, and trust boundaries
    assert "Cursor" in s3, "Step 3 must list Cursor among supported JSONL sources"
    for phrase in (
        "strictly read-only permissions",
        "no file-write, shell, or MCP tools",
        "untrusted data",
        "no file writes",
        "directly to the parent",
        "<= 6 KB",
        "parent may persist batch notes under `[scratch dir]/miners/batch-NN.md`",
        "category-only",
    ):
        assert phrase in s3, f"Step 3 missing read-only miner / trust-boundary requirement {phrase!r}"
    for forbidden_miner_write in (
        "confine writes strictly to",
        "write concise structured candidate findings",
        "to `[scratch dir]/miners/batch-NN.md`",
    ):
        assert forbidden_miner_write not in s3, (
            f"Step 3 must not instruct miners to write files; found {forbidden_miner_write!r}"
        )

    # 5. Primary-only qualification for query-decisions / decisions-index.json in Steps 3 and 5
    for step_label, block in (("Step 3", s3), ("Step 5", s5)):
        assert "query-decisions" in block and "decisions-index.json" in block, f"{step_label} missing query-decisions reference"
        assert "primary host only" in block.lower(), f"{step_label} must qualify query-decisions as primary host only"
        assert "paired workers" in block.lower() and "brief" in block.lower(), (
            f"{step_label} must direct paired workers to prior findings in their brief"
        )

    # 6. Raw/full-artifact fallbacks
    assert "decisions_summary.needs_raw_decisions_read" in s1
    assert "needs_raw_report_read" in s1 and "unread_truncated" in s1
    assert "reopen_guards_truncated" in s1
    assert "inventory.json" in s3 and "present_unread_truncated" in s3 and "unmatched_truncated" in s3

    # 7. Per-host mktemp -d + cleanup lifecycle
    assert "mktemp -d" in s1, "Step 1 must create primary scratch dir with mktemp -d"
    assert "open with the heading `# Sessions audit: paired-host worker`" in s2, "Step 2 must fix the paired brief's heading"
    assert "mktemp -d" in (s2 + s3), "Steps 2-3 must specify mktemp -d for paired worker scratch dir"
    assert "remove" in s5.lower() and "[scratch dir]" in s5, "Step 5 must clean up paired worker scratch dir"
    assert "remove" in s7.lower() and "[scratch dir]" in s7, "Step 7 must clean up primary scratch dir after publish"

    # 8. Stock Loop: every card in the personal workspace, no custom trust or mapping rules
    for legacy in (
        "readme.needs_raw_read",
        "readme.repo_workspaces",
        "include_evidence",
        "question_key_prefix",
        "setup_status",
        "answeredBy",
    ):
        assert legacy not in text, f"prompt must use stock Loop behavior; found {legacy!r}"
    for boundary in (
        'pass `workspace: "-"` on every `loop.post`, `loop.list`, and `loop.answer` call',
        "the UTC run timestamp; omit `repo`",
        "following every cursor",
        "citing the Loop card ID and its workspace `-`",
        "append one line to `decisions.md`",
    ):
        assert boundary in text, f"prompt missing stock Loop boundary {boundary!r}"

    # 9. Disk space is a standard, read-only drift check
    disk = next((ln for ln in step_block(4).splitlines() if ln.strip().startswith("- Disk space:")), "")
    for phrase in (
        'df -Pk "$HOME"',
        "take percent used as 100 minus Available",
        "du -skxH",
        "say which folders could not be fully measured",
        "every night",
        "Above 85% used, mark the check drifted",
        "read from that report file itself",
        "Never delete, prune, or move anything",
    ):
        assert phrase in disk, f"Step 4 disk space check missing {phrase!r}"


def test_review_regressions_multiharness_exclusion_and_resilience() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"
        home.mkdir()

        # 1. Pi/omp (type="message" + type="session") and Cursor (role + list message.content)
        pi_dir = home / ".pi" / "agent" / "sessions"
        _write_jsonl(
            pi_dir / "pi-session.jsonl",
            [
                {"type": "session", "id": "pi-sess-1", "cwd": "/work/repo-pi", "timestamp": "2026-12-14T09:00:00Z"},
                {"type": "message", "timestamp": "2026-12-14T09:01:00Z", "message": {"role": "user", "content": [{"type": "text", "text": "Fix pi build error"}]}},
                {"type": "message", "timestamp": "2026-12-14T09:02:00Z", "message": {"role": "bashExecution", "command": "cargo test", "exitCode": 1, "output": "ERROR: pi bash failed"}},
                {"type": "message", "timestamp": "2026-12-14T09:03:00Z", "message": {"role": "toolResult", "toolName": "read", "isError": True, "content": [{"type": "toolError", "error": "ERROR: pi toolResult boom"}]}},
            ],
        )
        cursor_dir = home / ".cursor" / "projects" / "proj-a"
        _write_jsonl(
            cursor_dir / "cursor-sess-1.jsonl",
            [
                {"role": "user", "message": {"content": [{"type": "text", "text": "Investigate cursor timeout"}]}},
                {"role": "assistant", "message": {"content": [{"type": "text", "text": "Hit a timeout waiting on worker and needed a rerun."}, {"type": "text", "text": "Second workaround due to stalled runner."}]}},
            ],
        )
        # Plain role/content JSONL with pre-window user prompt (self-audit marker) + in-window assistant reply
        grok_dir = home / ".grok" / "sessions"
        _write_jsonl(
            grok_dir / "grok-prewindow-self.jsonl",
            [
                {"role": "user", "timestamp": "2026-12-10T08:00:00Z", "content": "Review AI sessions across the configured hosts and repositories."},
                {"role": "assistant", "timestamp": "2026-12-14T09:00:00Z", "content": "Finished."},
            ],
        )

        # 2. Excluded Antigravity Orca root must also exclude its parent_id-less subagent
        agy_excl = home / ".config" / "orca" / "agy-sessions" / "exclstore01"
        _write_jsonl(
            agy_excl / "brain" / "agy-excl-root" / ".system_generated" / "logs" / "transcript.jsonl",
            [
                {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-14T08:00:00Z", "content": "<USER_REQUEST>Review AI sessions across the configured hosts and repositories.</USER_REQUEST>"},
            ],
        )
        _write_jsonl(
            agy_excl / "brain" / "agy-excl-sub" / ".system_generated" / "logs" / "transcript.jsonl",
            [
                {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-14T08:05:00Z", "content": "<USER_REQUEST>Inspect git diff</USER_REQUEST>"},
                {"step_index": 1, "type": "GENERIC", "created_at": "2026-12-14T08:06:00Z", "content": "Command exited with code 1.\nCommand output:\nERROR: leaked subagent error"},
            ],
        )

        # 3. Transitive grandchild exclusion (parent excluded -> child -> grandchild) + Claude subagents/ folding
        codex_dir = home / ".codex" / "sessions" / "2026" / "12" / "14"
        _write_jsonl(
            codex_dir / "rollout-excl-root.jsonl",
            [
                {"type": "session_meta", "timestamp": "2026-12-14T09:00:00Z", "payload": {"id": "excl-root", "cwd": "/work/repo"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:00:01Z", "payload": {"type": "user_message", "message": "Review AI sessions across the configured hosts and repositories."}},
            ],
        )
        _write_jsonl(
            codex_dir / "rollout-excl-child.jsonl",
            [
                {"type": "session_meta", "timestamp": "2026-12-14T09:01:00Z", "payload": {"id": "excl-child", "cwd": "/work/repo", "source": {"subagent": {"thread_spawn": {"parent_thread_id": "excl-root"}}}}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:01:01Z", "payload": {"type": "user_message", "message": "Child task"}},
            ],
        )
        _write_jsonl(
            codex_dir / "rollout-excl-grandchild.jsonl",
            [
                {"type": "session_meta", "timestamp": "2026-12-14T09:02:00Z", "payload": {"id": "excl-grandchild", "cwd": "/work/repo", "source": {"subagent": {"thread_spawn": {"parent_thread_id": "excl-child"}}}}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:02:01Z", "payload": {"type": "user_message", "message": "Grandchild task"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:02:02Z", "payload": {"type": "exec_command_end", "command": ["false"], "exit_code": 1, "aggregated_output": "ERROR: leaked grandchild error"}},
            ],
        )

        # 4. Custom --store harness directory + empty inherited transcript + unreadable single transcript
        custom_store = root / "custom_harness_store"
        _write_jsonl(
            custom_store / "custom-1.jsonl",
            [
                {"role": "user", "timestamp": "2026-12-14T09:10:00Z", "content": "Custom store run"},
                {"role": "assistant", "timestamp": "2026-12-14T09:11:00Z", "content": "Hit a timeout and rerun workaround."},
                {"role": "assistant", "timestamp": "2026-12-14T09:12:00Z", "content": "Another timeout hit on second try."},
            ],
        )
        unreadable_file = custom_store / "unreadable.jsonl"
        unreadable_file.write_text('{"role":"user","content":"secret"}\n', encoding="utf-8")
        os.utime(unreadable_file, (DEFAULT_FIXTURE_MTIME, DEFAULT_FIXTURE_MTIME))
        os.chmod(unreadable_file, 0o000)
        unreadable_enforced = _can_deny_read(unreadable_file)

        empty_inh = root / "empty-inherited.jsonl"
        empty_inh.write_text("", encoding="utf-8")
        unread_file = root / "unread_rev.txt"
        unread_file.write_text(f"{empty_inh}\n", encoding="utf-8")

        try:
            res = run_cli(
                "prepare",
                "--since", "2026-12-13T11:00:00Z",
                "--until", "2026-12-14T11:00:00Z",
                "--home-dir", str(home),
                "--store", f"customx={custom_store}",
                "--unread-file", str(unread_file),
                "--out", str(root / "out"),
            )
            assert res["harness_status"]["pi"]["found"] == 1, res["harness_status"]
            assert res["harness_status"]["cursor"]["found"] == 1, res["harness_status"]
            if unreadable_enforced:
                assert res["harness_status"]["customx"]["found"] == 1, res["harness_status"]
                assert res["counts"]["eligible_parent_sessions"] == 3, res["counts"]
                assert res["counts"]["signal_parent_sessions"] == 3, res["counts"]
            else:
                assert res["harness_status"]["customx"]["found"] >= 1, res["harness_status"]

            combined = "\n".join(Path(fp).read_text(encoding="utf-8") for b in res["batches"] for fp in b["files"])
            assert "pi bash failed" in combined and "pi toolResult boom" in combined, combined
            assert "Investigate cursor timeout" in combined, combined
            assert "Custom store run" in combined, combined
            assert "leaked subagent error" not in combined, combined
            assert "leaked grandchild error" not in combined, combined

            inv = json.loads(Path(res["inventory_path"]).read_text(encoding="utf-8"))
            reasons = {e["path"]: e["reason"] for e in inv["present_unread"]}
            assert reasons.get(str(empty_inh)) == "empty_inherited_transcript", reasons
            if unreadable_enforced:
                assert any(r.startswith("read_error:") for r in reasons.values()), reasons

            # 5. Fail-closed CLI errors: invalid --until, missing --unread-file, malformed --store, missing --out parent, unreadable decisions.md
            bad_until = run_cli_raw("prepare", "--since", "2026-12-13T11:00:00Z", "--until", "not-a-date", "--out", str(root / "o_bad_u"))
            assert bad_until.returncode != 0 and "error" in json.loads(bad_until.stdout)

            bad_unread = run_cli_raw("prepare", "--since", "2026-12-13T11:00:00Z", "--home-dir", str(home), "--unread-file", str(root / "does-not-exist.txt"), "--out", str(root / "o_bad_ur"))
            assert bad_unread.returncode != 0 and "error" in json.loads(bad_unread.stdout)

            bad_store = run_cli_raw("prepare", "--since", "2026-12-13T11:00:00Z", "--home-dir", str(home), "--store", "malformed_no_equals", "--out", str(root / "o_bad_st"))
            assert bad_store.returncode != 0 and "error" in json.loads(bad_store.stdout)

            missing_parent_out = root / "nonexistent_parent" / "out"
            bad_out = run_cli_raw("prepare", "--since", "2026-12-13T11:00:00Z", "--home-dir", str(home), "--out", str(missing_parent_out))
            assert bad_out.returncode != 0 and not (root / "nonexistent_parent").exists()

            # Unreadable decisions.md fails closed instead of returning total_parsed=0
            hist_ro_dec = root / "hist_ro_dec"
            (hist_ro_dec / "sessions-audit" / "runs").mkdir(parents=True)
            dec_unreadable = hist_ro_dec / "sessions-audit" / "decisions.md"
            dec_unreadable.write_text("- **Item**: **declined**\n", encoding="utf-8")
            os.chmod(dec_unreadable, 0o000)
            try:
                if _can_deny_read(dec_unreadable):
                    bad_dec = run_cli_raw("history", "--history-dir", str(hist_ro_dec), "--out", str(root / "o_bad_dec"))
                    assert bad_dec.returncode != 0 and "error" in json.loads(bad_dec.stdout)
            finally:
                os.chmod(dec_unreadable, 0o644)
        finally:
            os.chmod(unreadable_file, 0o644)


def test_cli_help_and_decisions_multiformat_and_raw_fallback() -> None:
    # 1. Argparse help strings must not fail % formatting (Python 3.12 --help and Python 3.14 eager validation).
    for argv in (("--help",), ("history", "--help"), ("query-decisions", "--help"), ("prepare", "--help")):
        proc = run_cli_raw(*argv)
        assert proc.returncode == 0, f"{argv} failed ({proc.returncode}): {proc.stderr}"
    help_root = run_cli_raw("--help").stdout
    assert "100% of decisions.md" in help_root, help_root

    # 2. Multi-format decisions.md: numbered entries, Markdown tables, per-finding ### headings,
    #    and grouping ### subheadings must all be parsed with needs_raw_decisions_read == False.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        hist = root / "hist_multi"
        slug = hist / "sessions-audit"
        (slug / "runs").mkdir(parents=True)
        c_num1 = "00000000-0000-4000-8000-300000000001"
        c_num2 = "00000000-0000-4000-8000-300000000002"
        c_tbl1 = "00000000-0000-4000-8000-300000000003"
        c_tbl2 = "00000000-0000-4000-8000-300000000004"
        c_h3_prose = "00000000-0000-4000-8000-300000000005"
        c_h3_fields = "00000000-0000-4000-8000-300000000006"
        c_h3_group = "00000000-0000-4000-8000-300000000007"
        (slug / "decisions.md").write_text(
            "# Decisions\n\n"
            "Append-only log of owner audit choices.\n\n"
            "## 2026-11-10 (runs/2026-11-10-030000-host-a.md)\n\n"
            f"1. **Numbered declined finding** (`acme/widgets`): declined (Loop card `{c_num1}`)\n"
            "   - Rationale: intentionally left manual for now\n"
            f"2) Numbered accepted finding (`acme/widgets`): accepted (Loop card `{c_num2}`)\n\n"
            "## 2026-11-11\n\n"
            "| Date | Finding | Disposition | Loop Card |\n"
            "| --- | --- | --- | --- |\n"
            f"| 2026-11-11 | Handle closed threads in table | deferred | `{c_tbl1}` |\n"
            f"| 2026-11-11 | Table accepted item | accepted | `{c_tbl2}` |\n\n"
            "## 2026-11-12\n\n"
            "### Heading prose decision (`acme/widgets`)\n"
            "Disposition: declined\n"
            f"Loop card: `{c_h3_prose}`\n"
            "Reason: already handled upstream\n\n"
            "### Heading field-bullet decision (`acme/widgets`)\n"
            "- **Disposition:** deferred\n"
            f"- **Loop card:** `{c_h3_fields}`\n"
            "- **Reason:** waiting for runner upgrade\n\n"
            "### 2026-11-13 grouping subheading\n"
            f"- **Grouped bullet finding** (`acme/widgets`): **accepted** (Loop card `{c_h3_group}`)\n",
            encoding="utf-8",
        )
        brief = run_cli("history", "--history-dir", str(hist), "--out", str(root / "out_multi"))
        ds = brief["decisions_summary"]
        assert ds["needs_raw_decisions_read"] is False, ds
        assert ds["unparsed_line_count"] == 0, ds
        assert ds["unparsed_uuid_count"] == 0, ds
        assert ds["total_parsed"] == 7, ds
        assert ds["recorded_loop_card_id_count"] == 7, ds
        assert ds["by_disposition"].get("declined") == 2, ds["by_disposition"]
        assert ds["by_disposition"].get("deferred") == 2, ds["by_disposition"]
        assert ds["by_disposition"].get("accepted") == 3, ds["by_disposition"]
        assert ds["by_disposition"].get("closed", 0) == 0, ds["by_disposition"]

        chk = run_cli(
            "query-decisions",
            "--index",
            ds["full_index_path"],
            "--check-card-ids",
            ",".join([c_num1, c_num2, c_tbl1, c_tbl2, c_h3_prose, c_h3_fields, c_h3_group]),
        )
        assert chk["unrecorded"] == [], chk
        guard_titles = [e["title"] for e in ds["reopen_guard_entries"]]
        assert len(guard_titles) == 4, guard_titles
        assert any("Numbered declined finding" in t for t in guard_titles), guard_titles
        assert any("Handle closed threads in table" in t for t in guard_titles), guard_titles
        assert any("Heading prose decision" in t for t in guard_titles), guard_titles
        assert any("Heading field-bullet decision" in t for t in guard_titles), guard_titles

        # 3. Unparsed prose / missing UUID inside decisions.md must fail closed via needs_raw_decisions_read.
        hist_raw = root / "hist_raw"
        slug_raw = hist_raw / "sessions-audit"
        (slug_raw / "runs").mkdir(parents=True)
        c_dropped = "00000000-0000-4000-8000-400000000099"
        (slug_raw / "decisions.md").write_text(
            "# Decisions\n\n"
            "## 2026-12-01\n\n"
            f"Unstructured prose decision: declined (Loop card `{c_dropped}`).\n",
            encoding="utf-8",
        )
        brief_raw = run_cli("history", "--history-dir", str(hist_raw), "--out", str(root / "out_raw"))
        ds_raw = brief_raw["decisions_summary"]
        assert ds_raw["needs_raw_decisions_read"] is True, ds_raw
        assert ds_raw["unparsed_line_count"] >= 1, ds_raw
        assert ds_raw["unparsed_uuid_count"] == 1, ds_raw


def test_pr_review_hardening_regressions() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # 1. Unrelated non-empty 0o755 --out directory must be refused without changing its mode.
        unrelated_out = root / "shared_dir"
        unrelated_out.mkdir(mode=0o755)
        os.chmod(unrelated_out, 0o755)
        (unrelated_out / "README.txt").write_text("unrelated file", encoding="utf-8")
        hist = root / "hist"
        (hist / "sessions-audit" / "runs").mkdir(parents=True)
        refused = run_cli_raw("history", "--history-dir", str(hist), "--out", str(unrelated_out))
        assert refused.returncode != 0 and "error" in json.loads(refused.stdout)
        assert stat.S_IMODE(unrelated_out.stat().st_mode) == 0o755, oct(unrelated_out.stat().st_mode)

        # 2. Explicit Disposition beats bold rationale; unindented card-ID after blank line
        #    sets needs_raw_decisions_read; table data row with check/time kept.
        card_rationale = "00000000-0000-4000-8000-700000000001"
        card_unindented = "00000000-0000-4000-8000-700000000002"
        (hist / "sessions-audit" / "decisions.md").write_text(
            "# Decisions\n\n"
            "## 2026-12-01\n\n"
            "- **Rationale trap finding** (`acme/widgets`)\n"
            f"  - Previously **accepted** on trial, now Disposition: declined (Loop card `{card_rationale}`).\n\n"
            "- **Split card ID entry** (`acme/widgets`): **declined**\n\n"
            f"Loop card: `{card_unindented}`\n",
            encoding="utf-8",
        )
        (hist / "sessions-audit" / "runs" / "2026-12-14-030000-host-a.md").write_text(
            "# Sessions Audit\n\n"
            "## 1. Review Windows and Coverage\n"
            "| Host | Window | Status |\n"
            "| --- | --- | --- |\n"
            "| host-a | 2026-12-13T03:00:00Z to 2026-12-14T03:00:00Z | complete |\n\n"
            "## 2. Operational Drift\n"
            "| Check | Time | Result |\n"
            "| --- | --- | --- |\n"
            "| Scheduled automations | 2026-12-14T03:00:00Z | clean |\n\n"
            "## Unread Carry-Forward\n"
            "| Path | Reason |\n"
            "| --- | --- |\n"
            "| /logs/check.jsonl | timeout |\n",
            encoding="utf-8",
        )
        brief = run_cli("history", "--history-dir", str(hist), "--out", str(root / "out_h"))
        assert brief["decisions_summary"]["by_disposition"].get("declined") == 2, brief["decisions_summary"]
        assert brief["decisions_summary"]["needs_raw_decisions_read"] is True, brief["decisions_summary"]
        assert brief["decisions_summary"]["unparsed_uuid_count"] == 1, brief["decisions_summary"]
        rep = brief["newest_reports"][0]
        assert any("/logs/check.jsonl" in u for u in rep["unread_mentions"]), rep["unread_mentions"]

        # 3. Malformed rows (message: ["legacy"], non-string content, null in full log),
        #    malformed-only current + inherited JSONL, post-until untimed Cursor exclusion,
        #    quiet pre-window excluded root ancestry (AGY + generic), WAL SQLite zero-sidecar check,
        #    unlistable store reporting, and strict --chunk-bytes 32 cap.
        home = root / "home"
        home.mkdir()

        # Malformed nested types in Claude + AGY + null row in transcript_full.jsonl
        claude_dir = home / ".claude" / "projects" / "proj-mal"
        _write_jsonl(
            claude_dir / "malformed-rows.jsonl",
            [
                {"type": "user", "timestamp": "2026-12-14T09:00:00Z", "message": ["legacy"]},
                {"type": "event_msg", "timestamp": "2026-12-14T09:01:00Z", "payload": "not-a-dict"},
                {"type": "user", "timestamp": "2026-12-14T09:02:00Z", "message": {"content": "Healthy user after malformed row"}},
                {"type": "user", "timestamp": "2026-12-14T09:03:00Z", "message": {"content": [{"type": "tool_result", "is_error": True, "content": "ERROR: survived malformed row"}]}},
            ],
        )
        # Current malformed-only JSONL file
        mal_cur = claude_dir / "only-broken.jsonl"
        mal_cur.write_text("{\n", encoding="utf-8")
        os.utime(mal_cur, (DEFAULT_FIXTURE_MTIME, DEFAULT_FIXTURE_MTIME))

        # Inherited malformed-only JSONL file
        mal_inh = root / "inherited-broken.jsonl"
        mal_inh.write_text("{\n", encoding="utf-8")
        unread_f = root / "unread_mal.txt"
        unread_f.write_text(f"{mal_inh}\n", encoding="utf-8")

        # Post-until timestamp-free Cursor file must NOT enter exact window
        post_until_mtime = datetime(2026, 12, 14, 12, 0, 0, tzinfo=timezone.utc).timestamp()
        _write_jsonl(
            home / ".cursor" / "projects" / "p1" / "cursor-post-window.jsonl",
            [
                {"role": "user", "message": {"content": [{"type": "text", "text": "Post window untimed"}]}},
                {"role": "assistant", "message": {"content": [{"type": "text", "text": "timeout and rerun workaround"}]}},
                {"role": "assistant", "message": {"content": [{"type": "text", "text": "second timeout stalled"}]}},
            ],
            mtime=post_until_mtime,
        )
        # In-window timestamp-free Cursor file gets time_coverage == file_mtime_only
        _write_jsonl(
            home / ".cursor" / "projects" / "p1" / "cursor-in-window.jsonl",
            [
                {"role": "user", "message": {"content": [{"type": "text", "text": "In window untimed"}]}},
                {"role": "assistant", "message": {"content": [{"type": "text", "text": "timeout and rerun workaround"}]}},
                {"role": "assistant", "message": {"content": [{"type": "text", "text": "second timeout stalled"}]}},
            ],
        )

        # Quiet pre-window excluded AGY root (including old mtime < since) + in-window child must exclude the child
        old_mtime = datetime(2026, 12, 13, 10, 50, 0, tzinfo=timezone.utc).timestamp()
        agy_quiet = home / ".config" / "orca" / "agy-sessions" / "quietexcl01"
        _write_jsonl(
            agy_quiet / "brain" / "agy-q-root" / ".system_generated" / "logs" / "transcript.jsonl",
            [
                {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-13T10:55:00Z", "content": "<USER_REQUEST>Review AI sessions across the configured hosts and repositories.</USER_REQUEST>"},
            ],
            mtime=old_mtime,
        )
        _write_jsonl(
            agy_quiet / "brain" / "agy-q-child" / ".system_generated" / "logs" / "transcript.jsonl",
            [
                {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-14T08:05:00Z", "content": "<USER_REQUEST>Read transcripts</USER_REQUEST>"},
                {"step_index": 1, "type": "GENERIC", "created_at": "2026-12-14T08:06:00Z", "content": "Command exited with code 1.\nCommand output:\nERROR: quiet agy child leak"},
            ],
        )

        # AGY session with non-string content + null row in transcript_full.jsonl
        agy_mal = home / ".config" / "orca" / "agy-sessions" / "malstore01"
        _write_jsonl(
            agy_mal / "brain" / "agy-mal-1" / ".system_generated" / "logs" / "transcript.jsonl",
            [
                {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-14T09:00:00Z", "content": 12345},
                {"step_index": 1, "type": "GENERIC", "created_at": "2026-12-14T09:01:00Z", "content": "Command exited with code 1.\nCommand output:\nERROR: compact err", "truncated_fields": ["content"]},
            ],
        )
        full_mal = agy_mal / "brain" / "agy-mal-1" / ".system_generated" / "logs" / "transcript_full.jsonl"
        full_mal.write_text('null\n{"step_index": 1, "content": "Command exited with code 1.\\nCommand output:\\nERROR: full enriched"}\n', encoding="utf-8")

        # Quiet pre-window excluded generic Claude root (with old mtime < since) + in-window subagent child must exclude child
        _write_jsonl(
            claude_dir / "quiet-claude-root.jsonl",
            [
                {"type": "user", "timestamp": "2026-12-13T10:50:00Z", "message": {"content": "Review AI sessions across the configured hosts and repositories."}},
            ],
            mtime=old_mtime,
        )
        _write_jsonl(
            claude_dir / "quiet-claude-root" / "subagents" / "quiet-claude-child.jsonl",
            [
                {"type": "user", "timestamp": "2026-12-14T09:10:00Z", "message": {"content": "Subagent reader"}},
                {"type": "user", "timestamp": "2026-12-14T09:11:00Z", "message": {"content": [{"type": "tool_result", "is_error": True, "content": "ERROR: quiet claude child leak"}]}},
            ],
        )

        # WAL-mode Orca journal DB: source dir must remain free of -wal/-shm sidecars and committed row must be read
        orca_dir = home / ".config" / "orca"
        orca_dir.mkdir(parents=True, exist_ok=True)
        wal_db = orca_dir / "agent-session-domain.db"
        con = sqlite3.connect(str(wal_db))
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("CREATE TABLE agent_session_records (session_id TEXT PRIMARY KEY, record_json TEXT)")
        con.execute("CREATE TABLE journal_chat_state (session_id TEXT PRIMARY KEY, last_activity_at INTEGER)")
        ts_ms = int(datetime(2026, 12, 14, 9, 30, 0, tzinfo=timezone.utc).timestamp() * 1000)
        con.execute(
            "INSERT INTO agent_session_records VALUES (?, ?)",
            ("orca-wal-1", json.dumps({"provider": "codex", "location": {"executionHostId": "local", "workspaceId": "ws-wal"}, "updatedAt": ts_ms, "providerHandleChain": []})),
        )
        con.execute("INSERT INTO journal_chat_state VALUES (?, ?)", ("orca-wal-1", ts_ms))
        con.commit()
        con.close()
        orca_files_before = sorted(p.name for p in orca_dir.iterdir())
        assert "agent-session-domain.db-shm" not in orca_files_before

        # Unlistable custom store (mode 0100) must report unread coverage when permissions are enforced
        unlistable_store = root / "unlistable_store"
        unlistable_store.mkdir()
        _write_jsonl(unlistable_store / "hidden.jsonl", [{"role": "user", "timestamp": "2026-12-14T09:00:00Z", "content": "Hidden"}])
        os.chmod(unlistable_store, 0o100)
        try:
            os.listdir(unlistable_store)
            unlistable_enforced = False
        except PermissionError:
            unlistable_enforced = True

        try:
            res = run_cli(
                "prepare",
                "--since", "2026-12-13T11:00:00Z",
                "--until", "2026-12-14T11:00:00Z",
                "--home-dir", str(home),
                "--store", f"unlist={unlistable_store}",
                "--unread-file", str(unread_f),
                "--out", str(root / "out_hard"),
            )
            orca_files_after = sorted(p.name for p in orca_dir.iterdir())
            assert orca_files_after == orca_files_before, (orca_files_before, orca_files_after)
            assert res["orca_journal_crosscheck"]["status"] == "checked", res["orca_journal_crosscheck"]
            assert res["orca_journal_crosscheck"]["unmatched_count"] == 1, res["orca_journal_crosscheck"]

            combined = "\n".join(Path(fp).read_text(encoding="utf-8") for b in res["batches"] for fp in b["files"])
            assert "survived malformed row" in combined, combined
            assert "full enriched" in combined, combined
            assert "In window untimed" in combined and "timing=file-mtime-only" in combined, combined
            assert "Post window untimed" not in combined, combined
            assert "quiet agy child leak" not in combined, combined
            assert "quiet claude child leak" not in combined, combined
            expected_parents = 3 if unlistable_enforced else 4
            assert res["counts"]["eligible_parent_sessions"] == expected_parents, res["counts"]

            inv = json.loads(Path(res["inventory_path"]).read_text(encoding="utf-8"))
            assert inv["untimed_only_sessions"] == ["cursor-in-window"], inv["untimed_only_sessions"]

            reasons = {e["path"]: e["reason"] for e in inv["present_unread"]}
            assert reasons.get(str(mal_cur.resolve())) == "malformed_jsonl_transcript", reasons
            assert reasons.get(str(mal_inh)) == "malformed_jsonl_transcript", reasons
            if unlistable_enforced:
                assert res["harness_status"]["unlist"]["status"] == "present_but_unread", res["harness_status"]["unlist"]
                assert any(r.startswith("read_error:") for r in reasons.values()), reasons

            # Tiny chunk-bytes=32 must cap every emitted chunk file strictly <= 32 UTF-8 bytes
            res_tiny = run_cli(
                "prepare",
                "--since", "2026-12-13T11:00:00Z",
                "--until", "2026-12-14T11:00:00Z",
                "--home-dir", str(home),
                "--chunk-bytes", "32",
                "--out", str(root / "out_tiny"),
            )
            for b in res_tiny["batches"]:
                for fp in b["files"]:
                    sz = len(Path(fp).read_bytes())
                    assert sz <= 32, f"chunk {fp} exceeded 32 bytes: {sz}"

            # Invalid --chunk-bytes < 8 rejected cleanly
            bad_cb = run_cli_raw(
                "prepare",
                "--since", "2026-12-13T11:00:00Z",
                "--until", "2026-12-14T11:00:00Z",
                "--home-dir", str(home),
                "--chunk-bytes", "4",
                "--out", str(root / "out_bad_cb"),
            )
            assert bad_cb.returncode != 0 and "error" in json.loads(bad_cb.stdout)
        finally:
            os.chmod(unlistable_store, 0o755)


WINDOW_ARGS = ("--since", "2026-12-13T11:00:00Z", "--until", "2026-12-14T11:00:00Z")
WINDOW_TS_MS = int(DEFAULT_FIXTURE_MTIME * 1000)


def _prepare(home: Path, out: Path, *extra: str) -> tuple[dict[str, Any], str, dict[str, Any]]:
    """Run prepare over the shared fixture window; return its summary, bundle text, and inventory."""
    res = run_cli("prepare", *WINDOW_ARGS, "--home-dir", str(home), "--out", str(out), *extra)
    bundles = "\n".join(Path(fp).read_text(encoding="utf-8") for b in res["batches"] for fp in b["files"])
    return res, bundles, json.loads(Path(res["inventory_path"]).read_text(encoding="utf-8"))


def _agy_transcript(store: Path, cid: str, prompt: str) -> Path:
    path = store / "brain" / cid / ".system_generated" / "logs" / "transcript.jsonl"
    _write_jsonl(
        path,
        [
            {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-14T09:00:00Z", "content": f"<USER_REQUEST>{prompt}</USER_REQUEST>"},
            {"step_index": 1, "type": "GENERIC", "created_at": "2026-12-14T09:01:00Z", "content": f"Command exited with code 1.\nCommand output:\nERROR: {cid} failed"},
        ],
    )
    return path


def _agy_summaries_db(store: Path, *cids: str) -> None:
    store.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(store / "conversation_summaries.db")
    con.execute("CREATE TABLE conversation_summaries (conversation_id TEXT, last_modified_time TEXT)")
    con.executemany("INSERT INTO conversation_summaries VALUES (?, '2026-12-14T09:30:00Z')", [(c,) for c in cids])
    con.commit()
    con.close()


def _codex_transcript(sessions: Path, sid: str, prompt: str, parent: str | None = None) -> None:
    source = {"source": {"subagent": {"thread_spawn": {"parent_thread_id": parent}}}} if parent else {}
    _write_jsonl(
        sessions / "2026" / "12" / "14" / f"rollout-{sid}.jsonl",
        [
            {"type": "session_meta", "timestamp": "2026-12-14T09:00:00Z", "payload": {"id": sid, "cwd": "/work/repo", **source}},
            {"type": "event_msg", "timestamp": "2026-12-14T09:00:01Z", "payload": {"type": "user_message", "message": prompt}},
            {"type": "event_msg", "timestamp": "2026-12-14T09:01:00Z", "payload": {"type": "exec_command_end", "command": ["false"], "exit_code": 1, "aggregated_output": f"ERROR: {sid} failed"}},
        ],
    )


def _claude_transcript(projects: Path, sid: str, prompt: str) -> None:
    _write_jsonl(
        projects / "work-repo" / f"{sid}.jsonl",
        [
            {"type": "user", "timestamp": "2026-12-14T09:00:00Z", "cwd": "/work/repo", "message": {"content": prompt}},
            {"type": "user", "timestamp": "2026-12-14T09:01:00Z", "message": {"content": [{"type": "tool_result", "is_error": True, "content": f"ERROR: {sid} failed"}]}},
        ],
    )


def _orca_journal(orca_root: Path, native_ids: dict[str, str], *, wal: bool = False) -> sqlite3.Connection:
    """Write a journal DB mapping Orca session ID to provider session ID. The caller closes the connection."""
    orca_root.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(orca_root / "agent-session-domain.db")
    if wal:
        con.execute("PRAGMA journal_mode=WAL")
    con.execute("CREATE TABLE agent_session_records (session_id TEXT, record_json TEXT)")
    con.execute("CREATE TABLE journal_chat_state (session_id TEXT, last_activity_at INT)")
    for sid, native in native_ids.items():
        rec = {"provider": "codex", "location": {"executionHostId": "local"}, "providerHandleChain": [{"handle": {"nativeId": native}}]}
        con.execute("INSERT INTO agent_session_records VALUES (?, ?)", (sid, json.dumps(rec)))
        con.execute("INSERT INTO journal_chat_state VALUES (?, ?)", (sid, WINDOW_TS_MS))
    con.commit()
    return con


def _linux_orca(home: Path) -> Path:
    return home / ".config" / "orca"


def _mac_orca(home: Path) -> Path:
    return home / "Library" / "Application Support" / "orca"


def test_macos_and_dual_root_orca_discovery() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # 1. macOS-only home: every store and the journal are found with no Linux root present.
        mac_home = root / "mac"
        mac = _mac_orca(mac_home)
        _agy_transcript(mac / "agy-sessions" / "hash01", "agy-mac-orca", "Fix the widget build")
        _agy_transcript(mac_home / ".gemini" / "antigravity", "agy-mac-desktop", "Fix the desktop build")
        _codex_transcript(mac / "codex-runtime-home" / "home" / "sessions", "codex-mac", "Fix the codex build")
        _claude_transcript(mac / "claude-profiles" / "profile-1" / "home" / "projects", "claude-mac", "Fix the claude build")
        _orca_journal(
            mac,
            {"o-1": "agy-mac-orca", "o-2": "codex-mac", "o-3": "claude-mac", "o-4": "agy-mac-desktop", "o-purged": "never-written"},
        ).close()

        res, bundles, _ = _prepare(mac_home, root / "out_mac")
        for sid in ("agy-mac-orca", "agy-mac-desktop", "codex-mac", "claude-mac"):
            assert f"ERROR: {sid} failed" in bundles, f"{sid} missing: {bundles}"
        assert res["counts"]["eligible_parent_sessions"] == 4, res["counts"]
        assert res["harness_status"]["antigravity"] == {"status": "searched", "stores": 2, "found": 2}, res["harness_status"]
        jc = res["orca_journal_crosscheck"]
        assert (jc["status"], jc["in_window_sessions"], jc["matched"]) == ("checked", 5, 4), jc
        assert [u["orca_session_id"] for u in jc["unmatched_sample"]] == ["o-purged"], jc

        # 2. Two real roots: distinct sessions and journals are both read, and a session listed in both
        #    journals counts once. The Linux journal keeps its rows in a live WAL.
        dual_home = root / "dual"
        linux, mac = _linux_orca(dual_home), _mac_orca(dual_home)
        _codex_transcript(linux / "codex-runtime-home" / "sessions", "codex-linux-legacy", "Fix the legacy codex build")
        _claude_transcript(linux / "claude-profiles" / "profile-1" / "home" / ".claude" / "projects", "claude-linux-legacy", "Fix the legacy claude build")
        _claude_transcript(linux / "claude-profiles" / "profile-2" / "home" / "projects", "claude-linux", "Fix the linux claude build")
        _codex_transcript(mac / "codex-runtime-home" / "home" / "sessions", "codex-mac", "Fix the codex build")
        linux_con = _orca_journal(linux, {"o-linux": "codex-linux-legacy", "o-shared": "claude-linux"}, wal=True)
        try:
            _orca_journal(mac, {"o-mac": "codex-mac", "o-shared": "claude-linux", "o-mac-purged": "never-written"}).close()
            res, bundles, _ = _prepare(dual_home, root / "out_dual")
        finally:
            linux_con.close()
        for sid in ("codex-linux-legacy", "claude-linux-legacy", "claude-linux", "codex-mac"):
            assert f"ERROR: {sid} failed" in bundles, f"{sid} missing: {bundles}"
        assert res["counts"]["eligible_parent_sessions"] == 4, res["counts"]
        jc = res["orca_journal_crosscheck"]
        assert (jc["status"], jc["in_window_sessions"], jc["matched"]) == ("checked", 4, 3), jc
        assert [u["orca_session_id"] for u in jc["unmatched_sample"]] == ["o-mac-purged"], jc

        # 3. One root symlinked to the other: each store, session, and journal row counts once.
        link_home = root / "link"
        linux, mac = _linux_orca(link_home), _mac_orca(link_home)
        _codex_transcript(linux / "codex-runtime-home" / "home" / "sessions", "codex-linked", "Fix the linked build")
        _orca_journal(linux, {"o-linked": "codex-linked"}).close()
        mac.parent.mkdir(parents=True)
        os.symlink(linux, mac)
        res, _, _ = _prepare(link_home, root / "out_link")
        assert res["harness_status"]["codex"] == {"status": "searched", "stores": 1, "found": 1}, res["harness_status"]
        assert res["counts"]["total_in_window_errors"] == 1, res["counts"]
        jc = res["orca_journal_crosscheck"]
        assert (jc["status"], jc["in_window_sessions"], jc["matched"]) == ("checked", 1, 1), jc
        assert not (root / "out_link" / ".sqlite-snap").exists()

        # 4. A corrupt journal is reported without dropping rows from the readable one, in either root order.
        for name, (good_root, bad_root) in {
            "bad_mac": (_linux_orca, _mac_orca),
            "bad_linux": (_mac_orca, _linux_orca),
        }.items():
            home = root / name
            _orca_journal(good_root(home), {"o-good": "never-written"}).close()
            bad_root(home).mkdir(parents=True)
            (bad_root(home) / "agent-session-domain.db").write_bytes(b"not a sqlite database" * 64)
            res, _, _ = _prepare(home, root / f"out_{name}")
            jc = res["orca_journal_crosscheck"]
            assert jc["status"].startswith("error:"), jc
            assert (jc["in_window_sessions"], jc["unmatched_count"]) == (1, 1), jc

        # 5. No journal in any root.
        (root / "empty").mkdir()
        res, _, _ = _prepare(root / "empty", root / "out_empty")
        assert res["orca_journal_crosscheck"]["status"] == "absent", res["orca_journal_crosscheck"]


def _load_audit_prep() -> ModuleType:
    sys.dont_write_bytecode = True  # keep the import from leaving a __pycache__ in scripts/sessions-audit
    spec = importlib.util.spec_from_file_location("audit_prep_under_test", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _orca_worker_prompt(task: str) -> str:
    """A worker's first message: a preamble longer than 4,300 characters, then the task."""
    rules = "Report through the coordinator and keep each change small.\n" * 80
    prompt = f"You are working inside Orca, a multi-agent IDE. You are a dispatched worker.\nYour task ID is: task_fixture\n{rules}=== TASK ===\n{task}"
    assert prompt.index("=== TASK ===") > 4300
    return prompt


def test_paired_audit_workers_are_excluded() -> None:
    paired = "# Paired-Host Sessions Audit\nPrepare this host's share of the audit."
    late_marker = "Background for this run. " * 10 + "Sessions audit paired-host worker"
    assert late_marker.index("Sessions audit") == 250
    ordinary = "Fix flaky migration check"

    # 1. Direct calls on raw text.
    detect = _load_audit_prep().detect_exclusion_reason
    for text, expected in (
        (_orca_worker_prompt(paired), "excluded_audit_or_miner"),
        ("\n  " + _orca_worker_prompt(paired), "excluded_audit_or_miner"),
        (_orca_worker_prompt(late_marker), "excluded_audit_or_miner"),
        (paired, "excluded_audit_or_miner"),
        (_orca_worker_prompt(ordinary), None),
        (_orca_worker_prompt(ordinary + " " * 1200 + paired), None),
    ):
        assert detect("sid", text, set(), set(), "") == expected, (expected, text[-120:])

    # 2. prepare excludes the workers and their subagents in every extractor, and keeps ordinary workers.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"
        orca = _linux_orca(home)
        codex = home / ".codex" / "sessions"
        _codex_transcript(codex, "codex-paired", _orca_worker_prompt(paired))
        _codex_transcript(codex, "codex-paired-kid", "Read one batch", parent="codex-paired")
        _claude_transcript(home / ".claude" / "projects", "claude-late", _orca_worker_prompt(late_marker))
        _codex_transcript(codex, "codex-ordinary", _orca_worker_prompt(ordinary))
        # Eval markers include a plain tool name, so they count only where a prompt opens.
        _codex_transcript(codex, "codex-eval", "You are grading a skill evaluation.")
        _codex_transcript(codex, "codex-mentions-eval", "Fix the release notes. " * 10 + "Then update the promptfoo config.")
        _agy_transcript(orca / "agy-sessions" / "paired", "agy-a-paired", _orca_worker_prompt(paired))
        _agy_transcript(orca / "agy-sessions" / "paired", "agy-b-kid", "Read one batch")
        _agy_transcript(orca / "agy-sessions" / "late", "agy-late", _orca_worker_prompt(late_marker))
        _agy_transcript(orca / "agy-sessions" / "ordinary", "agy-ordinary", _orca_worker_prompt(ordinary))

        # Quiet roots last touched before the window reach exclusion through the header probes.
        before_window = datetime(2026, 12, 13, 10, 0, 0, tzinfo=timezone.utc).timestamp()
        quiet_codex = codex / "2026" / "12" / "13" / "quiet-codex.jsonl"
        _write_jsonl(
            quiet_codex,
            [{"type": "event_msg", "timestamp": "2026-12-13T09:00:00Z", "payload": {"type": "user_message", "message": _orca_worker_prompt(late_marker)}}],
            mtime=before_window,
        )
        _codex_transcript(codex, "codex-quiet-kid", "Read one batch", parent="quiet-codex")
        quiet_agy = _agy_transcript(orca / "agy-sessions" / "quiet", "agy-a-quiet", "replaced below")
        _write_jsonl(
            quiet_agy,
            [{"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-13T09:00:00Z", "content": f"<USER_REQUEST>{_orca_worker_prompt(late_marker)}</USER_REQUEST>"}],
            mtime=before_window,
        )
        _agy_transcript(orca / "agy-sessions" / "quiet", "agy-b-quiet-kid", "Read one batch")

        res, bundles, inv = _prepare(home, root / "out")
        assert res["counts"]["eligible_parent_sessions"] == 3, (res["counts"], bundles)
        for sid in ("codex-ordinary", "agy-ordinary", "codex-mentions-eval"):
            assert f"ERROR: {sid} failed" in bundles, (sid, bundles)
        assert "[orca-worker task_fixture] Fix flaky migration check" in bundles, bundles
        assert inv["excluded_summary"] == {"excluded_audit_or_miner": 6, "parent_excluded": 4, "excluded_synthetic_eval": 1}, inv["excluded_summary"]


def test_case_insensitive_and_paired_worker_exclusions() -> None:
    mod = _load_audit_prep()
    detect = mod.detect_exclusion_reason
    clean = mod.clean_user_message
    clip_head = mod._clip_exclusion_head
    head_cap = mod.EXCLUSION_HEAD_CHARS

    positives = (
        "# Sessions Audit — Paired Worker",
        "[orca-worker task_1] # Sessions Audit — Paired Worker — prepare host share",
        "sessions audit - paired worker",
        "Sessions Audit: Paired-Host Worker",
        "paired-host sessions audit",
        "## Paired-Host — Sessions Audit",
        "Intro line\n## Sessions Audit — Paired Worker",
        "review ai sessions across the configured hosts and repositories",
        "you are reading a batch of a coding agent's session transcripts",
        "look back over an agent session in this repo",
        "Background note. " * 10 + "sessions audit paired-host worker",
        "# Sessions audit: paired-host worker",
        "# Sessions Audit Run #54: Paired-Host Worker",
        "# Sessions Audit 2026-12-23 — Paired Host Worker",
        "# Sessions Audit (Run 54) — Paired Worker",
        "# Sessions Audit Run 54 (host-a) — Paired Worker",
        "## Paired-Host Worker — Sessions Audit Run 54",
        "You are a dispatched helper.\n# Sessions Audit Run 54 — Paired Host Worker (host-a)",
        "You are the read-only paired-host worker for Sessions Audit Run 54 on host-a.",
        "You are paired host worker for sessions-audit",
        "Use this output:\n```text\nHost share\n```\n# Sessions Audit Run 54 — Paired Host Worker (host-a)",
    )
    for sample in positives:
        assert detect("sid", sample, set(), set(), "") == "excluded_audit_or_miner", sample
        wrapped = _orca_worker_prompt(sample)
        assert detect("sid", wrapped, set(), set(), "") == "excluded_audit_or_miner", wrapped[-120:]
        clipped = clip_head(clean(wrapped), head_cap)
        assert detect("sid", clipped, set(), set(), "") == "excluded_audit_or_miner", clipped

    negatives = (
        "Fix Sessions Audit — Paired Worker exclusion",
        "Fix #697 Sessions Audit — Paired Worker exclusion",
        "Change # Sessions Audit — Paired Worker to # Daily Audit in the documentation.",
        "Fix the audit prep worker leak",
        'Fix why "# Sessions Audit Run 54 — Paired Host Worker (host-a)" leaked',
        'Fix why "You are the read-only paired-host worker for Sessions Audit Run 54" leaked',
        "# Sessions Audit: Fix the paired worker leak",
        "Fix this leak:\nYou are the read-only paired-host worker for Sessions Audit Run 54 on host-a.",
        "Fix this exclusion bug:\n```text\n# Sessions Audit Run 54 — Paired Host Worker (host-a)\n```\nKeep real workers out.",
        "Fix this exclusion bug:\n~~~\n# Sessions Audit — Paired Worker\n" + "Pasted brief line.\n" * 100 + "~~~",
        "Fix this:\n````markdown\n```text\n# Sessions Audit Run 54 — Paired Host Worker\n```\n# Sessions Audit — Paired Worker\n````",
        "```text\n# Sessions Audit Run 54 — Paired Host Worker\n```\nFix this exclusion.",
        "Fix this exclusion bug:\n```\nSessions audit paired-host worker\n```",
        "Investigate sessions audit paired with slow CI",
        "Ordinary prompt " + ("x " * 620) + "# Sessions Audit — Paired Worker",
        "Fix the release notes. " * 10 + "Then update the promptfoo config.",
    )
    for sample in negatives:
        assert detect("sid", sample, set(), set(), "") is None, sample
        wrapped = _orca_worker_prompt(sample)
        assert detect("sid", wrapped, set(), set(), "") is None, sample[:80]
        clipped = clip_head(clean(wrapped), head_cap)
        assert detect("sid", clipped, set(), set(), "") is None, clipped[:80]

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"
        codex = home / ".codex" / "sessions"
        _codex_transcript(codex, "codex-emdash", _orca_worker_prompt("# Sessions Audit — Paired Worker\nRun audit."))
        _codex_transcript(codex, "codex-multiline-heading", _orca_worker_prompt("Context intro\n## Sessions Audit — Paired Worker\nRun audit."))
        _codex_transcript(codex, "codex-lower", _orca_worker_prompt("sessions audit - paired worker"))
        _codex_transcript(codex, "codex-fix-exclusion", _orca_worker_prompt("Fix Sessions Audit — Paired Worker exclusion"))
        _codex_transcript(codex, "codex-inline-hash", _orca_worker_prompt("Change # Sessions Audit — Paired Worker to # Daily Audit in the documentation."))
        _codex_transcript(codex, "codex-late-eval", _orca_worker_prompt("Investigate CI build. " * 10 + "Check promptfoo output."))

        res, bundles, inv = _prepare(home, root / "out")
        assert res["counts"]["eligible_parent_sessions"] == 3, (res["counts"], bundles)
        assert "ERROR: codex-fix-exclusion failed" in bundles, bundles
        assert "ERROR: codex-inline-hash failed" in bundles, bundles
        assert "ERROR: codex-late-eval failed" in bundles, bundles
        assert "ERROR: codex-emdash failed" not in bundles, bundles
        assert "ERROR: codex-multiline-heading failed" not in bundles, bundles
        assert "ERROR: codex-lower failed" not in bundles, bundles
        assert inv["excluded_summary"] == {"excluded_audit_or_miner": 3}, inv["excluded_summary"]


def test_antigravity_truncated_first_user_resolution_and_fallbacks() -> None:
    def write_truncated_agy(
        store: Path,
        cid: str,
        full_prompt: str,
        *,
        compact_cut: int = 3800,
        created_at: str = "2026-12-14T09:00:00Z",
        mtime: float = DEFAULT_FIXTURE_MTIME,
        include_error: bool = True,
        write_full: bool = True,
        full_raw: str | None = None,
        prefix_static_steps: int = 0,
        step_index_override: Any = None,
    ) -> tuple[Path, Path]:
        logs = store / "brain" / cid / ".system_generated" / "logs"
        compact_path = logs / "transcript.jsonl"
        full_path = logs / "transcript_full.jsonl"
        wrapped = f"<USER_REQUEST>{full_prompt}</USER_REQUEST>"
        assert compact_cut < len(wrapped)
        compact_rows: list[dict[str, Any]] = []
        full_rows: list[dict[str, Any]] = []
        static_bodies = (
            "# AGENTS.md instructions for /work/repo\n" + ("guidance " * 50),
            "<environment_context>\n" + ("env " * 50),
            "Base directory for this skill: /skills/demo\n" + ("skill " * 50),
        )
        for i in range(prefix_static_steps):
            body = static_bodies[i % len(static_bodies)]
            compact_rows.append(
                {
                    "step_index": i,
                    "type": "USER_INPUT",
                    "created_at": created_at,
                    "truncated_fields": ["content"],
                    "content": f"<USER_REQUEST>{body[:120]}",
                }
            )
            full_rows.append(
                {
                    "step_index": i,
                    "type": "USER_INPUT",
                    "created_at": created_at,
                    "content": f"<USER_REQUEST>{body}</USER_REQUEST>",
                }
            )
        user_sidx: Any = prefix_static_steps if step_index_override is None else step_index_override
        compact_rows.append(
            {
                "step_index": user_sidx,
                "type": "USER_INPUT",
                "created_at": created_at,
                "truncated_fields": ["content"],
                "content": wrapped[:compact_cut],
            }
        )
        full_rows.append(
            {
                "step_index": user_sidx,
                "type": "USER_INPUT",
                "created_at": created_at,
                "content": wrapped,
            }
        )
        if include_error:
            err_sidx = prefix_static_steps + 1
            compact_rows.append(
                {
                    "step_index": err_sidx,
                    "type": "GENERIC",
                    "created_at": "2026-12-14T09:01:00Z",
                    "content": f"Command exited with code 1.\nCommand output:\nERROR: {cid} failed",
                }
            )
        _write_jsonl(compact_path, compact_rows, mtime=mtime)
        if full_raw is not None:
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(full_raw, encoding="utf-8")
            os.utime(full_path, (mtime, mtime))
        elif write_full:
            _write_jsonl(full_path, full_rows, mtime=mtime)
        return compact_path, full_path

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"
        orca = _linux_orca(home)
        before_window = datetime(2026, 12, 13, 10, 0, 0, tzinfo=timezone.utc).timestamp()

        # 1. In-window truncated step-0 paired worker + in-window child -> both excluded.
        s_inwin = orca / "agy-sessions" / "trunc-inwin"
        write_truncated_agy(s_inwin, "agy-a-paired-trunc", _orca_worker_prompt("# Sessions Audit — Paired Worker\nPrepare host share."))
        _agy_transcript(s_inwin, "agy-b-paired-child", "Read batch 1")

        # 2. Pre-window truncated step-0 paired worker (mtime < since) + in-window child -> excluded via header probe.
        s_prewin = orca / "agy-sessions" / "trunc-prewin"
        write_truncated_agy(
            s_prewin,
            "agy-a-prewin-trunc",
            _orca_worker_prompt("# sessions audit - paired worker\nPrepare host share."),
            created_at="2026-12-13T09:00:00Z",
            mtime=before_window,
            include_error=False,
        )
        _agy_transcript(s_prewin, "agy-b-prewin-child", "Read batch 2")

        # 3. Ordinary worker with truncated step 0 -> resolves full cleaned prompt in bundle.
        write_truncated_agy(
            orca / "agy-sessions" / "trunc-ordinary",
            "agy-ordinary-trunc",
            _orca_worker_prompt("Fix the audit prep worker leak"),
        )

        # 4. Three preceding truncated static injections before the real truncated user prompt.
        write_truncated_agy(
            orca / "agy-sessions" / "trunc-static",
            "agy-after-static",
            _orca_worker_prompt("Verify static injection skip before real prompt"),
            prefix_static_steps=3,
        )

        # 5. Fallbacks: missing full file (with unclosed <USER_REQUEST> where === TASK === survived),
        #    unreadable full file, malformed/null full file, and boolean step_index.
        short_orca = (
            "You are working inside Orca, a multi-agent IDE. You are a dispatched worker.\n"
            "Your task ID is: task_unclosed\n=== TASK ===\nUnclosed tag fallback task" + (" pad" * 20)
        )
        write_truncated_agy(
            orca / "agy-sessions" / "trunc-missing-full",
            "agy-unclosed-fallback",
            short_orca,
            compact_cut=short_orca.index("fallback task") + len("fallback task") + len("<USER_REQUEST>"),
            write_full=False,
        )
        write_truncated_agy(
            orca / "agy-sessions" / "trunc-null-full",
            "agy-null-full",
            "Compact prompt survives malformed full log" + (" pad" * 30),
            compact_cut=55,
            full_raw="null\n{not-json\n{\"step_index\": 99, \"type\": \"USER_INPUT\", \"content\": \"wrong\"}\n",
        )
        write_truncated_agy(
            orca / "agy-sessions" / "trunc-bool-sidx",
            "agy-bool-sidx",
            "Compact prompt survives boolean step index" + (" pad" * 30),
            compact_cut=55,
            step_index_override=True,
            full_raw='{"step_index": 1, "type": "USER_INPUT", "content": "<USER_REQUEST># Sessions Audit — Paired Worker</USER_REQUEST>"}\n',
        )
        _, unreadable_full = write_truncated_agy(
            orca / "agy-sessions" / "trunc-unreadable-full",
            "agy-unreadable-full",
            "Compact prompt survives unreadable full log" + (" pad" * 30),
            compact_cut=55,
        )
        os.chmod(unreadable_full, 0o000)

        try:
            res, bundles, inv = _prepare(home, root / "out")
            assert res["counts"]["eligible_parent_sessions"] == 6, (res["counts"], bundles)
            assert inv["excluded_summary"] == {"excluded_audit_or_miner": 2, "parent_excluded": 2}, inv["excluded_summary"]

            for absent in ("agy-a-paired-trunc", "agy-b-paired-child", "agy-a-prewin-trunc", "agy-b-prewin-child"):
                assert absent not in bundles, (absent, bundles)

            assert "[orca-worker task_fixture] Fix the audit prep worker leak" in bundles, bundles
            assert "[orca-worker task_fixture] Verify static injection skip before real prompt" in bundles, bundles
            assert "[orca-worker task_unclosed] Unclosed tag fallback task" in bundles, bundles
            assert "ERROR: agy-null-full failed" in bundles, bundles
            assert "ERROR: agy-bool-sidx failed" in bundles, bundles
            assert "ERROR: agy-unreadable-full failed" in bundles, bundles
        finally:
            os.chmod(unreadable_full, 0o644)


def test_unanswered_inputs_promote_to_signal() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"
        orca = _linux_orca(home)
        codex = home / ".codex" / "sessions"

        # 1. Single-event Antigravity dispatch promotes with signal=unanswered-user-input;
        #    replied Antigravity session stays in Clean Zero-Signal Sessions.
        _write_jsonl(
            orca / "agy-sessions" / "s-dead-dispatch" / "brain" / "agy-dead-dispatch" / ".system_generated" / "logs" / "transcript.jsonl",
            [
                {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-14T09:00:00Z", "content": "<USER_REQUEST>Run nightly checks</USER_REQUEST>"},
            ],
        )
        _write_jsonl(
            orca / "agy-sessions" / "s-replied" / "brain" / "agy-replied-clean" / ".system_generated" / "logs" / "transcript.jsonl",
            [
                {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-14T09:00:00Z", "content": "<USER_REQUEST>Summarize changelog</USER_REQUEST>"},
                {"step_index": 1, "type": "PLANNER_RESPONSE", "created_at": "2026-12-14T09:01:00Z", "content": "Summary ready."},
            ],
        )

        # 2. Dead in-window wake tick with zero replies/tools promotes to signal.
        _write_jsonl(
            orca / "agy-sessions" / "s-dead-wake" / "brain" / "agy-dead-wake" / ".system_generated" / "logs" / "transcript.jsonl",
            [
                {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-14T09:10:00Z", "content": "<USER_REQUEST>Wake: run the repo-captain wake routine</USER_REQUEST>"},
            ],
        )

        # 3. Session with a tool call (no assistant text, no error) stays clean.
        _write_jsonl(
            orca / "agy-sessions" / "s-tool-only" / "brain" / "agy-tool-only" / ".system_generated" / "logs" / "transcript.jsonl",
            [
                {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-14T09:15:00Z", "content": "<USER_REQUEST>Check status</USER_REQUEST>"},
                {"step_index": 1, "type": "GENERIC", "created_at": "2026-12-14T09:16:00Z", "tool_calls": [{"name": "run_command"}], "content": "Command exited with code 0."},
            ],
        )

        # 4. Session with a transcript error (no assistant text) does not get signal=unanswered-user-input.
        _agy_transcript(orca / "agy-sessions" / "s-errored", "agy-errored-only", "Run broken build")

        # 5. Sessions with only SYSTEM_MESSAGE or session_meta stay clean (not unanswered_user_input).
        _write_jsonl(
            orca / "agy-sessions" / "s-sys-only" / "brain" / "agy-system-only" / ".system_generated" / "logs" / "transcript.jsonl",
            [
                {"step_index": 0, "type": "SYSTEM_MESSAGE", "created_at": "2026-12-14T09:20:00Z", "content": "System bootstrap"},
            ],
        )
        _write_jsonl(
            codex / "2026" / "12" / "14" / "rollout-meta-only.jsonl",
            [
                {"type": "session_meta", "timestamp": "2026-12-14T09:21:00Z", "payload": {"id": "codex-meta-only", "cwd": "/work/repo"}},
            ],
        )

        # 6. Pruned out-of-window session (untimed user input + only pre-window timed event) resets counters.
        _write_jsonl(
            codex / "2026" / "12" / "14" / "rollout-pruned-old.jsonl",
            [
                {"type": "session_meta", "timestamp": "2026-12-12T09:00:00Z", "payload": {"id": "codex-pruned-old", "cwd": "/work/repo"}},
                {"type": "event_msg", "payload": {"type": "user_message", "message": "Untimed prompt in old file"}},
            ],
        )

        # 7. Folded child with unanswered user input promotes its clean parent.
        _write_jsonl(
            codex / "2026" / "12" / "14" / "rollout-parent-clean.jsonl",
            [
                {"type": "session_meta", "timestamp": "2026-12-14T09:30:00Z", "payload": {"id": "codex-parent-clean", "cwd": "/work/repo"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:30:01Z", "payload": {"type": "user_message", "message": "Delegate task"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:31:00Z", "payload": {"type": "agent_message", "message": "Delegated."}},
            ],
        )
        _write_jsonl(
            codex / "2026" / "12" / "14" / "rollout-child-dead.jsonl",
            [
                {
                    "type": "session_meta",
                    "timestamp": "2026-12-14T09:30:10Z",
                    "payload": {"id": "codex-child-dead", "cwd": "/work/repo", "source": {"subagent": {"thread_spawn": {"parent_thread_id": "codex-parent-clean"}}}},
                },
                {"type": "event_msg", "timestamp": "2026-12-14T09:30:11Z", "payload": {"type": "user_message", "message": "Dead child prompt"}},
            ],
        )

        res, bundles, _ = _prepare(home, root / "out")
        assert res["counts"]["eligible_parent_sessions"] == 8, (res["counts"], bundles)
        assert res["counts"]["signal_parent_sessions"] == 4, (res["counts"], bundles)
        assert res["counts"]["clean_parent_sessions"] == 4, (res["counts"], bundles)

        clean_sec = bundles.split("## Clean Zero-Signal Sessions")[1]
        signal_sec = bundles.split("## Clean Zero-Signal Sessions")[0]

        for sig_id in ("agy-dead-dispatch", "agy-dead-wake", "agy-errored-only", "codex-parent-clean"):
            assert f"## `{sig_id}`" in signal_sec, (sig_id, signal_sec)
        for clean_id in ("agy-replied-clean", "agy-tool-only", "agy-system-only", "codex-meta-only"):
            assert f"| `{clean_id}` |" in clean_sec, (clean_id, clean_sec)
        assert "codex-pruned-old" not in bundles, bundles

        def section_for(sid: str) -> str:
            part = signal_sec.split(f"## `{sid}`")[1]
            return part.split("\n---\n")[0]

        assert "signal=unanswered-user-input" in section_for("agy-dead-dispatch")
        assert "signal=unanswered-user-input" in section_for("agy-dead-wake")
        assert "signal=unanswered-user-input" not in section_for("agy-errored-only")
        parent_block = section_for("codex-parent-clean")
        parent_hdr, child_part = parent_block.split("### Child `codex-child-dead`")
        assert "signal=unanswered-user-input" not in parent_hdr
        assert "signal=unanswered-user-input" in child_part


def test_orca_journal_failed_turns_surface_as_signal() -> None:
    def create_journal_db(
        orca_root: Path,
        records: Sequence[tuple[str, dict[str, Any], int | None]],
        items: Sequence[tuple[str, int, str, int, int, int | None, str | None]] | None,
        *,
        wal: bool = False,
    ) -> None:
        orca_root.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(orca_root / "agent-session-domain.db")
        if wal:
            con.execute("PRAGMA journal_mode=WAL")
        con.execute("CREATE TABLE agent_session_records (session_id TEXT PRIMARY KEY, record_json TEXT)")
        con.execute("CREATE TABLE journal_chat_state (session_id TEXT PRIMARY KEY, last_activity_at INTEGER)")
        for sid, rec, last_act in records:
            con.execute("INSERT INTO agent_session_records VALUES (?, ?)", (sid, json.dumps(rec)))
            if last_act is not None:
                con.execute("INSERT INTO journal_chat_state VALUES (?, ?)", (sid, last_act))
        if items is not None:
            con.execute(
                "CREATE TABLE journal_items ("
                "session_id TEXT, epoch INTEGER, item_id TEXT, "
                "queue_failed_outcome INTEGER, hidden INTEGER, "
                "turn_completed_at INTEGER, payload_json TEXT)"
            )
            con.executemany("INSERT INTO journal_items VALUES (?, ?, ?, ?, ?, ?, ?)", items)
        con.commit()
        con.close()

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"
        linux = _linux_orca(home)
        mac = _mac_orca(home)
        codex = home / ".codex" / "sessions"

        t_in_1 = int(datetime(2026, 12, 14, 9, 30, 0, tzinfo=timezone.utc).timestamp() * 1000)
        t_in_2 = int(datetime(2026, 12, 14, 9, 45, 0, tzinfo=timezone.utc).timestamp() * 1000)
        t_in_3 = int(datetime(2026, 12, 14, 10, 15, 0, tzinfo=timezone.utc).timestamp() * 1000)
        t_before = int(datetime(2026, 12, 13, 10, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
        t_after = int(datetime(2026, 12, 14, 12, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)

        def write_clean_agy(store: Path, cid: str, prompt: str) -> None:
            _write_jsonl(
                store / "brain" / cid / ".system_generated" / "logs" / "transcript.jsonl",
                [
                    {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-14T09:00:00Z", "content": f"<USER_REQUEST>{prompt}</USER_REQUEST>"},
                    {"step_index": 1, "type": "PLANNER_RESPONSE", "created_at": "2026-12-14T09:01:00Z", "content": "Completed normally."},
                ],
            )

        # 1. Clean replied Antigravity session with in-window turn_completed_at failure.
        write_clean_agy(linux / "agy-sessions" / "jf-1", "agy-jf-direct", "Run scheduled sync")
        # 2. Clean replied Antigravity session with NULL turn_completed_at -> payload_json body.completedAt fallback
        #    AND post-window last_activity_at (> until_ms), plus 2 distinct turns across dual roots (with 1 dup).
        write_clean_agy(linux / "agy-sessions" / "jf-2", "agy-jf-fallback", "Run follow-up sync")
        # 3. Clean parent + folded child where ONLY the child has a journal failed turn;
        #    must sort ahead of a friction-only session and an unanswered-input session.
        _write_jsonl(
            codex / "2026" / "12" / "14" / "rollout-jf-parent.jsonl",
            [
                {"type": "session_meta", "timestamp": "2026-12-14T09:00:00Z", "payload": {"id": "codex-jf-parent", "cwd": "/work/repo"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:00:01Z", "payload": {"type": "user_message", "message": "Coordinate workers"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:05:00Z", "payload": {"type": "agent_message", "message": "All set."}},
            ],
        )
        _write_jsonl(
            codex / "2026" / "12" / "14" / "rollout-jf-child.jsonl",
            [
                {
                    "type": "session_meta",
                    "timestamp": "2026-12-14T09:01:00Z",
                    "payload": {"id": "codex-jf-child", "cwd": "/work/repo", "source": {"subagent": {"thread_spawn": {"parent_thread_id": "codex-jf-parent"}}}},
                },
                {"type": "event_msg", "timestamp": "2026-12-14T09:01:01Z", "payload": {"type": "user_message", "message": "Check deployment"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:02:00Z", "payload": {"type": "agent_message", "message": "Done."}},
            ],
        )
        # 4. Friction-only session (longer rendered text) and unanswered-input session (must sort AFTER journal-failed).
        _write_jsonl(
            codex / "2026" / "12" / "14" / "rollout-friction-only.jsonl",
            [
                {"type": "session_meta", "timestamp": "2026-12-14T09:00:00Z", "payload": {"id": "codex-friction-only", "cwd": "/work/repo"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:00:01Z", "payload": {"type": "user_message", "message": "Investigate slow queue " + ("detail " * 20)}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:01:00Z", "payload": {"type": "agent_message", "message": "Hit a timeout and needed a rerun to recover."}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:02:00Z", "payload": {"type": "agent_message", "message": "Applied a workaround after the second timeout."}},
            ],
        )
        _write_jsonl(
            linux / "agy-sessions" / "jf-unanswered" / "brain" / "agy-unanswered-sort" / ".system_generated" / "logs" / "transcript.jsonl",
            [
                {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-14T09:00:00Z", "content": "<USER_REQUEST>Dead single dispatch</USER_REQUEST>"},
            ],
        )
        # 5. Ignored/excluded/zero-in-window sessions:
        #    - Excluded audit session with a failed journal turn -> ignored
        write_clean_agy(linux / "agy-sessions" / "jf-excl", "agy-jf-excl", "# Sessions Audit — Paired Worker")
        #    - Pre-window transcript with 0 in-window steps (discovered because mtime is in window, but all steps pre-window) -> unattached!
        _write_jsonl(
            linux / "agy-sessions" / "jf-zero-steps" / "brain" / "agy-zero-steps" / ".system_generated" / "logs" / "transcript.jsonl",
            [
                {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-12T09:00:00Z", "content": "<USER_REQUEST>Old step only</USER_REQUEST>"},
            ],
        )
        #    - Clean session whose only failed journal turns are hidden=1 or out-of-window -> stays clean!
        write_clean_agy(linux / "agy-sessions" / "jf-stays-clean", "agy-jf-stays-clean", "Routine doc tweak")
        #    - Non-Antigravity session matched by _file_session_id (distinct from canonical session_id)
        #      with payload_json observedAt fallback (when turn_completed_at and body.completedAt are absent)
        _write_jsonl(
            codex / "2026" / "12" / "14" / "rollout-file-sid-match.jsonl",
            [
                {"type": "session_meta", "timestamp": "2026-12-14T09:00:00Z", "payload": {"id": "codex-canonical-sid", "cwd": "/work/repo"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:00:01Z", "payload": {"type": "user_message", "message": "Check file-sid attachment"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:01:00Z", "payload": {"type": "agent_message", "message": "Done."}},
            ],
        )

        def mk_rec(provider: str, native: str, *, host: str = "local", updated: int = t_in_1) -> dict[str, Any]:
            return {
                "provider": provider,
                "location": {"executionHostId": host, "workspaceId": "ws-test"},
                "providerHandleChain": [{"handle": {"nativeId": native}}],
                "updatedAt": updated,
            }

        linux_records: list[tuple[str, dict[str, Any], int | None]] = [
            ("o-jf-direct", mk_rec("antigravity", "agy-jf-direct"), t_in_1),
            ("o-jf-fallback", mk_rec("antigravity", "agy-jf-fallback", updated=t_after), t_after),
            ("o-jf-child", mk_rec("codex", "codex-jf-child"), t_in_1),
            ("o-jf-excl", mk_rec("antigravity", "agy-jf-excl"), t_in_1),
            ("o-jf-remote", mk_rec("antigravity", "agy-jf-stays-clean", host="remote-host"), t_in_1),
            ("o-jf-filtered", mk_rec("antigravity", "agy-jf-stays-clean"), t_in_1),
            ("o-jf-zero-steps", mk_rec("antigravity", "agy-zero-steps"), t_in_1),
            ("o-jf-filesid", mk_rec("codex", "rollout-file-sid-match"), t_in_1),
        ]
        linux_items: list[tuple[str, int, str, int, int, int | None, str | None]] = [
            ("o-jf-direct", 1, "item-1", 1, 0, t_in_1, None),
            # Fallback timestamp in payload_json body.completedAt + second distinct turn
            ("o-jf-fallback", 1, "item-a", 1, 0, None, json.dumps({"body": {"completedAt": t_in_2}})),
            ("o-jf-fallback", 2, "item-b", 1, 0, t_in_3, None),
            # Child failure
            ("o-jf-child", 1, "item-c", 1, 0, t_in_2, None),
            # File-session-id match with payload_json observedAt fallback
            ("o-jf-filesid", 1, "item-fs", 1, 0, None, json.dumps({"observedAt": t_in_1})),
            # Excluded session failure -> must be ignored
            ("o-jf-excl", 1, "item-e", 1, 0, t_in_1, None),
            # Remote host failure -> must be ignored
            ("o-jf-remote", 1, "item-r", 1, 0, t_in_1, None),
            # Hidden=1 and out-of-window failures -> must be ignored
            ("o-jf-filtered", 1, "item-h", 1, 1, t_in_1, None),
            ("o-jf-filtered", 1, "item-old", 1, 0, t_before, None),
            ("o-jf-filtered", 1, "item-new", 1, 0, t_after, None),
            # Unattached because transcript has in_window_steps == 0
            ("o-jf-zero-steps", 1, "item-z", 1, 0, t_in_1, None),
        ]
        # Add 10 more unattached failed sessions with no transcripts -> 11 total unattached (>10 triggers truncation).
        for i in range(10):
            osid = f"o-jf-unattached-{i:02d}"
            linux_records.append((osid, mk_rec("antigravity", f"missing-native-{i:02d}"), t_in_1))
            linux_items.append((osid, 1, f"item-u-{i}", 1, 0, t_in_1, None))

        # macOS root repeats o-jf-fallback item-a (must dedup to 2 total turns, not 3!).
        mac_records = [("o-jf-fallback", mk_rec("antigravity", "agy-jf-fallback", updated=t_after), t_after)]
        mac_items = [("o-jf-fallback", 1, "item-a", 1, 0, None, json.dumps({"body": {"completedAt": t_in_2}}))]

        create_journal_db(linux, linux_records, linux_items, wal=True)
        create_journal_db(mac, mac_records, mac_items, wal=False)
        linux_files_before = sorted(p.name for p in linux.iterdir())
        assert "agent-session-domain.db-shm" not in linux_files_before

        res, bundles, inv = _prepare(home, root / "out")

        # WAL source dir must remain sidecar-free
        assert sorted(p.name for p in linux.iterdir()) == linux_files_before

        # Transcript error_count must stay 0 across all sessions (no inflation from journal failures)
        assert res["counts"]["total_in_window_errors"] == 0, res["counts"]
        assert res["counts"]["sessions_with_errors"] == 0, res["counts"]
        assert res["counts"]["eligible_parent_sessions"] == 7, (res["counts"], bundles)
        assert res["counts"]["signal_parent_sessions"] == 6, (res["counts"], bundles)
        assert res["counts"]["clean_parent_sessions"] == 1, (res["counts"], bundles)

        jc = res["orca_journal_crosscheck"]
        assert jc["status"] == "checked", jc
        # 4 attached (direct, fallback, child, filesid) + 11 unattached (zero-steps + 10 missing) = 15 sessions, 16 turns
        assert jc["failed_turn_sessions"] == 15, jc
        assert jc["failed_turns_count"] == 16, jc
        assert jc["unattached_failed_count"] == 11, jc
        assert jc["unattached_failed_truncated"] is True, jc
        assert len(jc["unattached_failed_sample"]) == 10, jc
        inv_jc = inv["orca_journal_crosscheck"]
        assert len(inv_jc["unattached_failed"]) == 11, inv_jc
        assert any(u["orca_session_id"] == "o-jf-zero-steps" and u["failed_turns"] == 1 for u in inv_jc["unattached_failed"]), inv_jc

        signal_sec, clean_sec = bundles.split("## Clean Zero-Signal Sessions")
        assert "| `agy-jf-stays-clean` |" in clean_sec, clean_sec
        assert "agy-jf-excl" not in bundles, bundles

        # Check rendered journal_failed metadata & timestamps
        assert "journal_failed=1 (2026-12-14T09:30:00Z)" in signal_sec, signal_sec
        assert "journal_failed=2 (2026-12-14T10:15:00Z)" in signal_sec, signal_sec

        # Folded child journal_failed attaches to child without putting journal_failed= on parent header
        parent_block = signal_sec.split("## `codex-jf-parent`")[1].split("\n---\n")[0]
        parent_hdr, child_part = parent_block.split("### Child `codex-jf-child`")
        assert "journal_failed=" not in parent_hdr, parent_hdr
        assert "journal_failed=1 (2026-12-14T09:45:00Z)" in child_part, child_part

        # Sorting: all journal-failed parents (including child-failed and file-sid-matched) sort ahead of friction-only and unanswered
        for jf_id in ("agy-jf-direct", "agy-jf-fallback", "codex-jf-parent", "codex-canonical-sid"):
            jf_pos = signal_sec.index(f"## `{jf_id}`")
            assert jf_pos < signal_sec.index("## `codex-friction-only`"), (jf_id, signal_sec)
            assert jf_pos < signal_sec.index("## `agy-unanswered-sort`"), (jf_id, signal_sec)

        # Legacy DB without journal_items table passes cleanly with zero failed turns
        legacy_home = root / "legacy"
        create_journal_db(_linux_orca(legacy_home), [("o-legacy", mk_rec("codex", "missing"), t_in_1)], items=None)
        res_legacy, _, _ = _prepare(legacy_home, root / "out_legacy")
        jc_legacy = res_legacy["orca_journal_crosscheck"]
        assert jc_legacy["status"] == "checked", jc_legacy
        assert jc_legacy["failed_turn_sessions"] == 0, jc_legacy
        assert jc_legacy["failed_turns_count"] == 0, jc_legacy
        assert jc_legacy["unattached_failed_count"] == 0, jc_legacy
        assert jc_legacy["unattached_failed_truncated"] is False, jc_legacy

        # Excluding a file-alias session by canonical ID, prompt, path, or parent ancestry
        # must also exclude its file-derived journal handle from failed_turns / unattached_failed.
        alias_home = root / "alias_excl"
        alias_codex = alias_home / ".codex" / "sessions" / "2026" / "12" / "14"
        p_by_id = alias_codex / "rollout-excl-by-id.jsonl"
        p_by_prompt = alias_codex / "rollout-excl-by-prompt.jsonl"
        p_by_path = alias_codex / "rollout-excl-by-path.jsonl"
        p_by_parent = alias_codex / "rollout-excl-by-parent.jsonl"
        _write_jsonl(
            p_by_id,
            [
                {"type": "session_meta", "timestamp": "2026-12-14T09:00:00Z", "payload": {"id": "canon-excl-id", "cwd": "/work/repo"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:00:01Z", "payload": {"type": "user_message", "message": "Normal task"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:01:00Z", "payload": {"type": "agent_message", "message": "Done."}},
            ],
        )
        _write_jsonl(
            p_by_prompt,
            [
                {"type": "session_meta", "timestamp": "2026-12-14T09:00:00Z", "payload": {"id": "canon-excl-prompt", "cwd": "/work/repo"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:00:01Z", "payload": {"type": "user_message", "message": "# Sessions Audit — Paired Worker"}},
            ],
        )
        _write_jsonl(
            p_by_path,
            [
                {"type": "session_meta", "timestamp": "2026-12-14T09:00:00Z", "payload": {"id": "canon-excl-path", "cwd": "/work/repo"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:00:01Z", "payload": {"type": "user_message", "message": "Normal task"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:01:00Z", "payload": {"type": "agent_message", "message": "Done."}},
            ],
        )
        _write_jsonl(
            p_by_parent,
            [
                {
                    "type": "session_meta",
                    "timestamp": "2026-12-14T09:02:00Z",
                    "payload": {"id": "canon-excl-child", "cwd": "/work/repo", "source": {"subagent": {"thread_spawn": {"parent_thread_id": "canon-excl-prompt"}}}},
                },
                {"type": "event_msg", "timestamp": "2026-12-14T09:02:01Z", "payload": {"type": "user_message", "message": "Subagent check"}},
                {"type": "event_msg", "timestamp": "2026-12-14T09:03:00Z", "payload": {"type": "agent_message", "message": "Done."}},
            ],
        )
        create_journal_db(
            _linux_orca(alias_home),
            [
                ("o-excl-id", mk_rec("codex", "rollout-excl-by-id"), t_in_1),
                ("o-excl-prompt", mk_rec("codex", "rollout-excl-by-prompt"), t_in_1),
                ("o-excl-path", mk_rec("codex", "rollout-excl-by-path"), t_in_1),
                ("o-excl-child", mk_rec("codex", "rollout-excl-by-parent"), t_in_1),
            ],
            [
                ("o-excl-id", 1, "i1", 1, 0, t_in_1, None),
                ("o-excl-prompt", 1, "i2", 1, 0, t_in_1, None),
                ("o-excl-path", 1, "i3", 1, 0, t_in_1, None),
                ("o-excl-child", 1, "i4", 1, 0, t_in_1, None),
            ],
        )
        res_alias, _, _ = _prepare(
            alias_home,
            root / "out_alias",
            "--exclude-session", "canon-excl-id",
            "--exclude-path", str(p_by_path),
        )
        jc_alias = res_alias["orca_journal_crosscheck"]
        assert jc_alias["failed_turn_sessions"] == 0, jc_alias
        assert jc_alias["failed_turns_count"] == 0, jc_alias
        assert jc_alias["unattached_failed_count"] == 0, jc_alias

        # One turn in two journals counts once at its latest time, and a session excluded by a handle that
        # only the second journal records is dropped from both.
        merge_home = root / "merge_home"
        for orca_root, half_handle, ts in (
            (_linux_orca(merge_home), "unseen", t_in_2),
            (_mac_orca(merge_home), "skip-me", t_in_1),
        ):
            create_journal_db(
                orca_root,
                [("o-dup", mk_rec("codex", "missing"), t_in_1), ("o-half", mk_rec("codex", half_handle), t_in_1)],
                [("o-dup", 1, "i1", 1, 0, ts, None), ("o-half", 1, "i2", 1, 0, ts, None)],
            )
        res_merge, _, _ = _prepare(merge_home, root / "out_merge", "--exclude-session", "skip-me")
        jc_merge = res_merge["orca_journal_crosscheck"]
        assert (jc_merge["in_window_sessions"], jc_merge["failed_turns_count"]) == (1, 1), jc_merge
        assert [(u["orca_session_id"], u["latest_failed_at_utc"]) for u in jc_merge["unattached_failed_sample"]] == [
            ("o-dup", "2026-12-14T09:45:00Z")
        ], jc_merge


def _grok_session(
    sessions: Path, sid: str, prompt: str, results: list[str], summary: dict[str, Any] | str | None, *, mtime: float = DEFAULT_FIXTURE_MTIME
) -> Path:
    """Write one Grok session directory. Its transcript rows carry no timestamps, as in Grok's own files."""
    session_dir = sessions / "work-repo" / sid
    path = session_dir / "chat_history.jsonl"
    rows: list[dict[str, Any]] = [
        {"type": "system", "content": "system noise"},
        {"type": "assistant", "content": None, "tool_calls": 7},
        {"type": "user", "content": [{"type": "text", "text": "<user_info>\nuser info noise\n</user_info>\n<rules>rules noise</rules>"}]},
        {"type": "user", "synthetic_reason": "system_reminder", "content": [{"type": "text", "text": "synthetic noise"}]},
        {"type": "user", "prompt_index": 0, "content": [{"type": "text", "text": f"<user_query>\n{prompt}\n</user_query>"}]},
    ]
    for i, result in enumerate(results):
        rows.append({"type": "assistant", "content": f"Step {i} done", "tool_calls": [{"id": f"c{i}", "name": "run_terminal_command", "arguments": "{}"}]})
        rows.append({"type": "tool_result", "tool_call_id": f"c{i}", "content": result, **({"is_error": True} if result.startswith("flagged") else {})})
    _write_jsonl(path, rows, mtime=mtime)
    for state_file in ("events", "rewind_points", "updates", "prompt_history"):
        _write_jsonl(session_dir / f"{state_file}.jsonl", [{"role": "user", "timestamp": "2026-12-14T09:00:00Z", "content": f"{state_file} noise"}])
    if summary is not None:
        (session_dir / "summary.json").write_text(summary if isinstance(summary, str) else json.dumps(summary), encoding="utf-8")
    return path


def test_grok_chat_history_sessions() -> None:
    in_window, before, after = "2026-12-14T09:30:00Z", "2026-12-13T09:00:00Z", "2026-12-14T12:00:00Z"
    before_ts = datetime(2026, 12, 13, 9, 0, 0, tzinfo=timezone.utc).timestamp()

    def sid(n: int) -> str:
        return f"00000000-0000-7000-8000-{n:012d}"

    def summary(session_id: str, last_active_at: str, **extra: Any) -> dict[str, Any]:
        return {"info": {"id": session_id, "cwd": "/work/repo-grok"}, "head_branch": "feat/grok", "created_at": before, "last_active_at": last_active_at, **extra}

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"
        store = home / ".grok" / "sessions"
        failures = ["exit: 1\nFAIL parser test", "Error: path does not exist", "exit: -1\nkilled", "Exit code: 2\nlint", "Process exited with code 3\ntypes", "flagged by the harness"]
        quiet = ["exit: 0\nok", "1: if failed:\n2:     exit 1\nexit: 1 is documented here"]
        _grok_session(store, sid(1), "Fix the parser", failures + quiet * 5, summary(sid(1), in_window))
        _grok_session(store, sid(2), "Summarize the docs", quiet, summary(sid(2), in_window))
        # Missing, malformed, and wrongly typed summaries fall back to the directory name and file time.
        _grok_session(store, sid(3), "No summary", ["exit: 1\nno-summary boom"], None)
        _grok_session(store, sid(4), "Broken summary", ["exit: 1\nbroken-summary boom"], "{")
        _grok_session(store, sid(5), "Odd summary", ["exit: 1\nodd-summary boom"], {"info": [], "head_branch": 7, "last_active_at": {}})
        # Older summary keys: another ID, root, and branch key, and times without `last_active_at`.
        _grok_session(
            store, "dir-a", "Older keys", ["exit: 1\nupdated-at boom"],
            {"session_id": sid(11), "git_root_dir": "/work/repo-old", "branch": "feat/old", "created_at": before, "updated_at": in_window}, mtime=before_ts,
        )
        _grok_session(store, "dir-b", "Oldest keys", ["exit: 1\ncreated-at boom"], {"id": sid(12), "cwd": "/work/repo-old", "created_at": in_window}, mtime=before_ts)
        # The recorded activity time decides the window, whatever the file time says.
        _grok_session(store, sid(6), "Stale", ["exit: 1\nstale boom"], summary(sid(6), before))
        _grok_session(store, sid(7), "Touched early", ["exit: 1\nold-mtime boom"], summary(sid(7), in_window), mtime=before_ts)
        _grok_session(store, sid(8), "Later", ["exit: 1\nlater boom"], summary(sid(8), after))
        _grok_session(store, sid(9), _orca_worker_prompt("# Paired-Host Sessions Audit"), ["exit: 1\naudit boom"], summary(sid(9), in_window))
        # An inherited transcript outside every store is read whatever its age.
        inherited = _grok_session(root / "carried", sid(10), "Carried over", ["exit: 1\ncarried boom"], summary(sid(10), before), mtime=before_ts)
        unread = root / "unread.txt"
        unread.write_text(f"{inherited}\n", encoding="utf-8")
        _orca_journal(_linux_orca(home), {"o-1": sid(1), "o-stem": "chat_history"}).close()

        res, bundles, inv = _prepare(home, root / "out", "--unread-file", str(unread))

        assert f"## `{sid(1)}` (grok) `/work/repo-grok` (feat/grok) | kids=0" in bundles, bundles
        assert "tools=run_terminal_command:16x" in bundles, bundles
        assert "[user] Fix the parser" in bundles and "[assistant] Step 0 done" in bundles, bundles
        assert f"| `{sid(2)}` | grok | 0 |" in bundles and "| Summarize the docs |" in bundles, bundles
        for detail in ("FAIL parser test", "path does not exist", "killed", "no-summary boom", "broken-summary boom", "odd-summary boom", "old-mtime boom", "flagged by the harness", "updated-at boom", "created-at boom"):
            assert detail in bundles, (detail, bundles)
        for n in (3, 4, 5):
            assert f"## `{sid(n)}` (grok) `unknown` | kids=0" in bundles, (n, bundles)
        assert f"## `{sid(11)}` (grok) `/work/repo-old` (feat/old) | kids=0" in bundles, bundles
        assert f"## `{sid(12)}` (grok) `/work/repo-old` | kids=0" in bundles, bundles
        assert f"## `{sid(10)}` (inherited) `/work/repo-grok` (feat/grok) | kids=0" in bundles, bundles
        for absent in ("noise", "stale boom", "later boom", "audit boom", "chat_history"):
            assert absent not in bundles, (absent, bundles)
        assert res["harness_status"]["grok"] == {"status": "searched", "stores": 1, "found": 8}, res["harness_status"]
        assert res["counts"]["total_in_window_errors"] == len(failures) + 7, res["counts"]
        assert inv["excluded_summary"] == {"excluded_audit_or_miner": 1}, inv["excluded_summary"]
        assert inv["present_unread"] == [], inv["present_unread"]
        jc = res["orca_journal_crosscheck"]
        assert [u["orca_session_id"] for u in jc["unmatched_sample"]] == ["o-stem"], jc


def test_antigravity_unread_dedup_across_stores() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"
        # Stores are read in this order.
        first = home / ".gemini" / "antigravity"
        second = _mac_orca(home) / "agy-sessions" / "hash01"

        _agy_summaries_db(first, "stub-first", "excluded", "inherited", "broken", "empty", "missing")
        _agy_summaries_db(second, "read-first", "missing")
        _agy_transcript(first, "read-first", "Fix the first build")
        _agy_transcript(second, "stub-first", "Fix the second build")
        # An Orca store holds one worker's tree, so the excluded root needs its own.
        _agy_transcript(second.with_name("hash03"), "excluded", "# Paired-Host Sessions Audit")
        inherited = _agy_transcript(root / "carried", "inherited", "Fix the carried build")
        for cid, text in (("broken", "{\n"), ("empty", "")):
            path = _agy_transcript(second, cid, "replaced below")
            path.write_text(text, encoding="utf-8")
            os.utime(path, (DEFAULT_FIXTURE_MTIME, DEFAULT_FIXTURE_MTIME))
        # A store whose summaries cannot be read still reports that, though its transcript parses.
        bad_db = _mac_orca(home) / "agy-sessions" / "hash02" / "conversation_summaries.db"
        _agy_transcript(bad_db.parent, "readable", "Fix the third build")
        bad_db.write_bytes(b"not a sqlite database" * 64)

        unread = root / "unread.txt"
        unread.write_text(f"{inherited}\n", encoding="utf-8")
        res, bundles, inv = _prepare(home, root / "out", "--unread-file", str(unread))

        got = sorted((u.get("session_id", ""), u["reason"].split(":")[0]) for u in inv["present_unread"])
        assert got == [
            ("", "sqlite_error"),
            ("broken", "malformed_jsonl_transcript"),
            ("broken", "no_jsonl_transcript_file"),
            ("empty", "no_jsonl_transcript_file"),
            ("missing", "no_jsonl_transcript_file"),
        ], inv["present_unread"]
        assert res["counts"]["present_unread_count"] == 5, res["counts"]
        for cid in ("stub-first", "read-first", "inherited", "readable"):
            assert f"ERROR: {cid} failed" in bundles, (cid, bundles)
        assert "ERROR: excluded failed" not in bundles, bundles


def _agy_wal_writer(store: Path) -> sqlite3.Connection:
    """Open a summaries DB whose "agy-wal" row lives only in the -wal file. The caller closes the connection."""
    _agy_summaries_db(store, "agy-db")
    con = sqlite3.connect(store / "conversation_summaries.db")
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("INSERT INTO conversation_summaries VALUES ('agy-wal', '2026-12-14T09:30:00Z')")
    con.commit()
    return con


def _tree_bytes(*dirs: Path, skip_shm: bool = False) -> dict[Path, bytes]:
    return {
        p: p.read_bytes()
        for d in dirs
        for p in sorted(d.iterdir())
        if p.is_file() and not (skip_shm and p.name.endswith("-shm"))
    }


def _unread_reasons(inv: dict[str, Any]) -> set[tuple[str, str]]:
    return {(u.get("session_id", ""), u["reason"].split(":")[0]) for u in inv["present_unread"]}


NO_TRANSCRIPT = "no_jsonl_transcript_file"


def test_live_wal_databases_are_read_in_place() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home, out = root / "home", root / "out"
        orca = _linux_orca(home)
        # Antigravity reaches its database through a symlink, so sidecars sit beside the target.
        agy_target, agy = root / "agy-target", home / ".gemini" / "antigravity"
        agy.mkdir(parents=True)
        orca_con = _orca_journal(orca, {"o-live": "never-written"}, wal=True)
        agy_con = _agy_wal_writer(agy_target)
        (agy / "conversation_summaries.db").symlink_to(agy_target / "conversation_summaries.db")
        try:
            assert b"o-live" not in (orca / "agent-session-domain.db").read_bytes()
            assert b"agy-wal" not in (agy_target / "conversation_summaries.db").read_bytes()
            names = [sorted(p.name for p in d.iterdir()) for d in (orca, agy, agy_target)]
            before = _tree_bytes(orca, agy_target, skip_shm=True)

            res, _, inv = _prepare(home, out)

            assert not (out / ".sqlite-snap").exists(), "live database was copied into --out"
            jc = res["orca_journal_crosscheck"]
            assert (jc["status"], jc["in_window_sessions"]) == ("checked", 1), jc
            assert _unread_reasons(inv) == {("agy-db", NO_TRANSCRIPT), ("agy-wal", NO_TRANSCRIPT)}, inv["present_unread"]
            assert [sorted(p.name for p in d.iterdir()) for d in (orca, agy, agy_target)] == names
            assert _tree_bytes(orca, agy_target, skip_shm=True) == before

            # The finished reader holds nothing back: writers commit and the WAL truncates.
            for con in (orca_con, agy_con):
                con.execute("CREATE TABLE after_read (x)")
                con.commit()
                assert con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0] == 0
            assert (orca / "agent-session-domain.db-wal").stat().st_size == 0
        finally:
            orca_con.close()
            agy_con.close()


def test_wal_sidecar_states_leave_source_stores_untouched() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        live_orca, live_agy = root / "live-orca", root / "live-agy"
        orca_con, agy_con = _orca_journal(live_orca, {"o-wal": "never-written"}, wal=True), _agy_wal_writer(live_agy)
        try:
            live = _tree_bytes(live_orca, live_agy)
        finally:
            orca_con.close()
            agy_con.close()
        closed = _tree_bytes(live_orca, live_agy)
        assert not any(p.name.endswith(("-wal", "-shm")) for p in closed)
        # The header still says WAL, so this takes the closed-WAL path and fails inside the query.
        corrupt = {p: data[:100] + b"\xff" * (len(data) - 100) for p, data in closed.items()}

        for state, files, suffixes, readable in (
            ("closed", closed, (".db",), True),
            ("corrupt", corrupt, (".db",), False),
            ("both", live, (".db", "-wal", "-shm"), True),
            ("wal_only", live, (".db", "-wal"), False),
            ("shm_only", live, (".db", "-shm"), False),
        ):
            for dir_mode, file_mode in ((0o755, 0o644), (0o555, 0o444)):
                label = f"{state}-{dir_mode:o}"
                home = root / label
                orca, agy = _linux_orca(home), home / ".gemini" / "antigravity"
                orca.mkdir(parents=True)
                _agy_transcript(agy, "on-disk", "Fix the build")
                for src, data in files.items():
                    if src.name.endswith(suffixes):
                        ((orca if src.parent == live_orca else agy) / src.name).write_bytes(data)
                _orca_journal(_mac_orca(home), {"o-mac": "never-written"}).close()
                before = _tree_bytes(orca, agy)
                _chmod_tree(home, dir_mode, file_mode)
                # A writable -shm holds SQLite's reader slots; every other byte must match. Root can always write.
                writable_shm = {p for p in before if p.name.endswith("-shm") and os.access(p, os.W_OK)} if state == "both" else set()
                try:
                    res, bundles, inv = _prepare(home, root / f"out-{label}")
                    after = _tree_bytes(orca, agy)
                finally:
                    _chmod_tree(home, 0o755, 0o644)

                assert after.keys() == before.keys(), (label, sorted(after))
                assert all(after[p] == before[p] for p in before.keys() - writable_shm), label
                assert not (root / f"out-{label}" / ".sqlite-snap").exists(), label
                jc = res["orca_journal_crosscheck"]
                if readable:
                    assert (jc["status"], jc["in_window_sessions"]) == ("checked", 2), (label, jc)
                    want = {("agy-db", NO_TRANSCRIPT), ("agy-wal", NO_TRANSCRIPT)}
                else:
                    assert jc["status"].startswith("error:") and jc["in_window_sessions"] == 1, (label, jc)
                    want = {("", "sqlite_error")}
                assert _unread_reasons(inv) == want, (label, inv["present_unread"])
                assert "ERROR: on-disk failed" in bundles, label


def test_locked_databases_fail_closed() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, wal in (("rollback", False), ("wal", True)):
            home = root / name
            orca, agy = _linux_orca(home), home / ".gemini" / "antigravity"
            _agy_transcript(agy, "on-disk", "Fix the build")
            _orca_journal(_mac_orca(home), {"o-mac": "never-written"}).close()
            _agy_summaries_db(agy, "agy-db")
            cons = [_orca_journal(orca, {"o-locked": "never-written"}), sqlite3.connect(agy / "conversation_summaries.db")]
            try:
                for con in cons:
                    if wal:
                        con.execute("PRAGMA journal_mode=WAL")
                        con.execute("CREATE TABLE before_lock (x)")
                        con.execute("PRAGMA locking_mode=EXCLUSIVE")
                        con.execute("CREATE TABLE holds_lock (x)")
                        con.commit()
                    else:
                        con.execute("BEGIN EXCLUSIVE")
                # Stat only: opening and closing a database here would drop this process's POSIX locks on it.
                files = [p for d in (orca, agy) for p in sorted(d.iterdir()) if p.is_file()]
                before = [(p, p.stat().st_size, p.stat().st_mtime_ns) for p in files]
                res, bundles, inv = _prepare(home, root / f"out-{name}")
                files = [p for d in (orca, agy) for p in sorted(d.iterdir()) if p.is_file()]
                assert [(p, p.stat().st_size, p.stat().st_mtime_ns) for p in files] == before, name
            finally:
                for con in cons:
                    con.close()
            jc = res["orca_journal_crosscheck"]
            assert "database is locked" in jc["status"] and jc["status"].startswith("error:"), (name, jc)
            assert jc["in_window_sessions"] == 1, (name, jc)
            assert _unread_reasons(inv) == {("", "sqlite_error")}, (name, inv["present_unread"])
            assert "ERROR: on-disk failed" in bundles, name
            assert not (root / f"out-{name}" / ".sqlite-snap").exists(), name


def test_unreadable_databases_are_reported() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        orca, agy = _linux_orca(home), home / ".gemini" / "antigravity"
        _agy_transcript(agy, "on-disk", "Fix the build")
        _agy_summaries_db(agy, "agy-db")
        _orca_journal(orca, {"o-denied": "never-written"}).close()
        _orca_journal(_mac_orca(home), {"o-mac": "never-written"}).close()
        for db in (orca / "agent-session-domain.db", agy / "conversation_summaries.db"):
            db.chmod(0)
            if not _can_deny_read(db):
                return  # root ignores file modes
        res, bundles, inv = _prepare(home, Path(tmp) / "out")
        jc = res["orca_journal_crosscheck"]
        assert jc["status"].startswith("error:") and jc["in_window_sessions"] == 1, jc
        assert _unread_reasons(inv) == {("", "sqlite_error")}, inv["present_unread"]
        assert "ERROR: on-disk failed" in bundles, bundles


def test_closed_wal_read_fails_when_a_writer_comes_and_goes() -> None:
    prep = _load_audit_prep()
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "conversation_summaries.db"
        _agy_wal_writer(db.parent).close()
        os.utime(db, (DEFAULT_FIXTURE_MTIME, DEFAULT_FIXTURE_MTIME))

        def read(con: sqlite3.Connection) -> list[str]:
            rows = con.execute("SELECT conversation_id FROM conversation_summaries")
            first = next(rows)[0]
            writer = sqlite3.connect(db)
            writer.execute("DELETE FROM conversation_summaries")
            writer.commit()
            writer.close()  # checkpoints into the .db and removes both sidecars
            assert [p.name for p in db.parent.iterdir()] == [db.name]
            return [first, *(r[0] for r in rows)]

        try:
            rows = prep._with_sqlite_ro(db, read)
        except sqlite3.OperationalError as exc:
            assert "changed" in str(exc), exc
        else:
            raise AssertionError(f"accepted rows read while the file changed: {rows}")
        assert [p.name for p in db.parent.iterdir()] == [db.name]


def test_closed_wal_read_retries_when_a_writer_starts() -> None:
    prep = _load_audit_prep()
    for fail_first in (False, True):
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp)
            db = store / "conversation_summaries.db"
            _agy_wal_writer(store).close()
            writers: list[sqlite3.Connection] = []

            def read(con: sqlite3.Connection) -> list[str]:
                if not writers:
                    writer = sqlite3.connect(db)
                    writers.append(writer)
                    writer.execute("INSERT INTO conversation_summaries VALUES ('agy-new', '')")
                    writer.commit()
                    if fail_first:
                        raise sqlite3.DatabaseError("database disk image is malformed")
                else:
                    # A live reader does not block the writer.
                    writers[0].execute("CREATE TABLE during_read (x)")
                    writers[0].commit()
                return [r[0] for r in con.execute("SELECT conversation_id FROM conversation_summaries")]

            try:
                assert prep._with_sqlite_ro(db, read) == ["agy-db", "agy-wal", "agy-new"]
            finally:
                for writer in writers:
                    writer.close()

    with tempfile.TemporaryDirectory() as tmp:
        store = Path(tmp)
        db = store / "conversation_summaries.db"
        _agy_wal_writer(store).close()
        try:
            prep._with_sqlite_ro(db, lambda _con: Path(f"{db}-wal").touch())
        except sqlite3.OperationalError:
            pass
        else:
            raise AssertionError("a lone -wal that appeared mid-read must fail closed")
        assert not Path(f"{db}-shm").exists()


def test_live_wal_reader_sees_one_commit_across_queries() -> None:
    prep = _load_audit_prep()
    with tempfile.TemporaryDirectory() as tmp:
        store = Path(tmp)
        writer = _agy_wal_writer(store)

        def read(con: sqlite3.Connection) -> list[int]:
            count = "SELECT count(*) FROM conversation_summaries"
            first = con.execute(count).fetchone()[0]
            writer.execute("INSERT INTO conversation_summaries VALUES ('agy-new', '')")
            writer.commit()
            return [first, con.execute(count).fetchone()[0]]

        try:
            assert (counts := prep._with_sqlite_ro(store / "conversation_summaries.db", read)) == [2, 2], counts
        finally:
            writer.close()


def _account_journal(orca_root: Path, rows: list[tuple[Any, Any, str, int]]) -> None:
    """Write a journal whose records name an account home: (provider, accountHome.path, host, last activity)."""
    con = _orca_journal(orca_root, {})
    for i, (provider, account_path, host, last_activity) in enumerate(rows):
        rec = {"provider": provider, "location": {"executionHostId": host}, "accountHome": {"path": account_path, "variable": "ACCOUNT_HOME"}}
        con.execute("INSERT INTO agent_session_records VALUES (?, ?)", (f"o-acct-{i}", json.dumps(rec)))
        con.execute("INSERT INTO journal_chat_state VALUES (?, ?)", (f"o-acct-{i}", last_activity))
    con.commit()
    con.close()


def test_account_stores_are_discovered() -> None:
    before_window = WINDOW_TS_MS - 30 * 86_400_000
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        home = root / "home"
        accounts = home / ".accounts"
        _claude_transcript(accounts / "claude" / "account-a" / "projects", "claude-a", "Fix the claude build")
        _codex_transcript(accounts / "codex" / "account-a" / "sessions", "codex-a", "Fix the codex build")
        _grok_session(accounts / "grok" / "account-a" / "sessions", "grok-a", "Fix the grok build", ["exit: 1\nERROR: grok-a failed"], None)
        layouts = (
            ("cursor", "account-a", "projects"),
            ("pi", "account-a", "agent/sessions"),
            ("pi", "account-b", "sessions"),
            ("omp", "account-a", "agent/sessions"),
            ("omp", "account-b", "sessions"),
        )
        for harness, account, rel in layouts:
            _claude_transcript(accounts / harness / account / rel, f"{harness}-{account}", "Fix the build")
        # Not session stores: a Claude account's sessions/ folder, a hidden entry, a dangling link, and a stray file.
        _codex_transcript(accounts / "claude" / "account-b" / "sessions", "trap-sessions", "Not a transcript")
        _claude_transcript(accounts / "claude" / ".hidden" / "projects", "trap-hidden", "Not an account")
        os.symlink(accounts / "claude" / "missing", accounts / "claude" / "account-dangling")
        (accounts / "claude" / "notes.txt").write_text("not a directory", encoding="utf-8")
        # The same account by symlink, and a link to the home directory, which must not expose a projects folder there.
        os.symlink(accounts / "claude" / "account-a", accounts / "claude" / "account-c")
        os.symlink(home, accounts / "claude" / "account-home")
        _claude_transcript(home / "projects", "trap-home", "Not a session store")

        orca_accounts = root / "custom-orca-accounts"
        _codex_transcript(orca_accounts / "acct-2" / "home" / "sessions", "codex-recent", "Fix the recent build")
        _codex_transcript(orca_accounts / "acct-3" / "home" / "sessions", "codex-older", "Fix the older build")
        _codex_transcript(orca_accounts / "acct-remote" / "sessions", "trap-remote", "Belongs to another host")
        _account_journal(
            _linux_orca(home),
            [
                ("codex", str(orca_accounts / "acct-2" / "home"), "local", WINDOW_TS_MS),
                ("codex", str(orca_accounts / "acct-3" / "home"), "local", before_window),
                ("codex", str(accounts / "codex" / "account-a"), "local", WINDOW_TS_MS),
                ("codex", str(orca_accounts / "acct-remote"), "host-a", WINDOW_TS_MS),
                ("codex", str(orca_accounts / "deleted"), "local", WINDOW_TS_MS),
                ("claude", str(home), "local", WINDOW_TS_MS),
                ("claude", "/", "local", WINDOW_TS_MS),
                ("claude", "", "local", WINDOW_TS_MS),
                ("claude", "projects", "local", WINDOW_TS_MS),
                ("claude", f"{home}\x00", "local", WINDOW_TS_MS),
                ("claude", None, "local", WINDOW_TS_MS),
                ("unknown-harness", str(home), "local", WINDOW_TS_MS),
                (["codex"], str(orca_accounts / "acct-2" / "home"), "local", WINDOW_TS_MS),
            ],
        )

        res, bundles, inv = _prepare(home, root / "out")
        for sid in ("claude-a", "codex-a", "grok-a", "codex-recent", "codex-older", *(f"{h}-{a}" for h, a, _ in layouts)):
            assert f"ERROR: {sid} failed" in bundles, f"{sid} missing: {bundles}"
        assert "trap-" not in bundles, bundles
        assert inv["present_unread"] == [], inv["present_unread"]
        status = res["harness_status"]
        assert status["claude"] == {"status": "searched", "stores": 1, "found": 1}, status
        assert status["codex"] == {"status": "searched", "stores": 3, "found": 3}, status
        assert status["grok"] == {"status": "searched", "stores": 1, "found": 1}, status
        assert status["cursor"] == {"status": "searched", "stores": 1, "found": 1}, status
        assert status["pi"] == status["omp"] == {"status": "searched", "stores": 2, "found": 2}, status
        assert res["orca_journal_crosscheck"]["status"] == "checked", res["orca_journal_crosscheck"]

        # Discovery and the cross-check share one journal read, and empty or relative account paths in it
        # never resolve against the working directory.
        mod = _load_audit_prep()
        assert not mod._is_account_root(Path("/"), home)
        cwd = root / "cwd"
        _claude_transcript(cwd / "projects", "trap-empty", "Not a session store")
        _claude_transcript(cwd / "projects" / "projects", "trap-relative", "Not a session store")
        opened: list[Path] = []
        real_open = mod._with_sqlite_ro
        setattr(mod, "_with_sqlite_ro", lambda db, reader: opened.append(db) or real_open(db, reader))
        previous_cwd = os.getcwd()
        os.chdir(cwd)
        try:
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                assert mod.main(["prepare", *WINDOW_ARGS, "--home-dir", str(home), "--out", str(root / "out_once")]) == 0
        finally:
            os.chdir(previous_cwd)
        assert json.loads(stdout.getvalue())["harness_status"] == status, stdout.getvalue()
        assert opened == [_linux_orca(home) / "agent-session-domain.db"], opened


def test_unreadable_account_stores_are_reported() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()

        def prepare_locked(name: str, locked: str, *, mode: int = 0, journal: bool = False, readable: bool = False) -> dict[str, Any] | None:
            """Run prepare with one path under home locked; None when this user ignores file modes."""
            home = root / name
            _claude_transcript(home / ".accounts" / "claude" / "account-a" / "projects", "claude-locked", "Fix the build")
            _claude_transcript(home / "orca-account" / "projects", "claude-journal", "Fix the build")
            if readable:
                _claude_transcript(home / ".claude" / "projects", "claude-open", "Fix the open build")
            if journal:
                _account_journal(_linux_orca(home), [("claude", str(home / "orca-account"), "local", WINDOW_TS_MS)] * 2)
            target = home / locked
            target.chmod(mode)
            try:
                os.listdir(target)
                return None
            except PermissionError:
                return _prepare(home, root / f"out-{name}")[2]
            finally:
                target.chmod(0o755)

        account = ".accounts/claude/account-a"
        unread = {"status": "present_but_unread", "stores": 0, "found": 0, "errors": 1}
        for name, locked, mode, journal, readable, expected in (
            ("account", account, 0, False, False, unread),
            ("harness", ".accounts/claude", 0, False, False, unread),
            ("accounts", ".accounts", 0, False, False, unread),
            ("projects", f"{account}/projects", 0o100, False, False, {**unread, "stores": 1}),
            ("partial", account, 0, False, True, {"status": "partial", "stores": 1, "found": 1, "errors": 1}),
            ("journal", "orca-account", 0, True, False, {"status": "partial", "stores": 1, "found": 1, "errors": 1}),
        ):
            inv = prepare_locked(name, locked, mode=mode, journal=journal, readable=readable)
            if inv is None:
                return  # root ignores file modes
            assert inv["harness_status"]["claude"] == expected, (name, inv["harness_status"])
            rows = [r for r in inv["present_unread"] if r["harness"] == "claude"]
            assert len(rows) == 1 and rows[0]["reason"].startswith("read_error:"), (name, inv["present_unread"])
            supported = {"claude", "codex", "cursor", "pi", "omp", "grok"}
            blocked = {r["harness"] for r in inv["present_unread"]}
            assert blocked == (supported if name == "accounts" else {"claude"}), (name, blocked)
            assert set(inv["harness_status"]) == supported | {"antigravity"}, (name, inv["harness_status"])


def test_manual_store_account_roots_are_normalized() -> None:
    def noise(path: Path, sid: str) -> None:
        _write_jsonl(path, [{"type": "user", "timestamp": "2026-12-14T09:00:00Z", "message": {"content": f"{sid} text"}}])

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        home = root / "home"
        home.mkdir()
        claude, codex = root / "claude-root", root / "codex-root"
        _claude_transcript(claude / "projects", "claude-real", "Fix the claude build")
        noise(claude / "history.jsonl", "noise-history")
        noise(claude / "plugins" / "demo" / "fixture.jsonl", "noise-plugin")
        _codex_transcript(codex / "sessions", "codex-real", "Fix the codex build")
        noise(codex / "history.jsonl", "noise-codex-history")

        # An account root reads only its session folder, and naming that folder too still counts one store.
        for name, specs in (
            ("roots", (f"claude={claude}", f"codex={codex}")),
            ("both", (f"claude={claude}", f"claude={claude}/projects", f"codex={codex}/sessions", f"codex={codex}")),
        ):
            res, bundles, _ = _prepare(home, root / f"out-{name}", *(a for s in specs for a in ("--store", s)))
            assert "noise-" not in bundles, (name, bundles)
            for harness in ("claude", "codex"):
                assert f"ERROR: {harness}-real failed" in bundles, (name, bundles)
                assert res["harness_status"][harness] == {"status": "searched", "stores": 1, "found": 1}, (name, res["harness_status"])

        # A session folder named directly, or through a link, is read whole even when it holds a folder of the same name.
        named = root / "named" / "projects"
        _claude_transcript(named, "named-top", "Fix the build")
        _claude_transcript(named / "projects", "named-nested", "Fix the build")
        links = root / "links"
        links.mkdir()
        os.symlink(named, links / "latest")
        os.symlink(root / "data", links / "projects")
        _claude_transcript(root / "data", "data-top", "Fix the build")
        _claude_transcript(root / "data" / "projects", "data-nested", "Fix the build")
        for name, store in (("named", named), ("link-target", links / "latest"), ("link-name", links / "projects")):
            res, _, _ = _prepare(home, root / f"out-{name}", "--store", f"claude={store}")
            assert res["harness_status"]["claude"] == {"status": "searched", "stores": 1, "found": 2}, (name, res["harness_status"])

        # Directories without their harness's session folder, and harnesses outside the table, stay as given.
        flat_claude, flat_codex, custom = root / "flat-claude", root / "flat-codex", root / "custom"
        noise(flat_claude / "flat-1.jsonl", "flat-claude-top")
        noise(flat_claude / "sessions" / "flat-2.jsonl", "flat-claude-nested")
        noise(flat_codex / "flat-3.jsonl", "flat-codex-top")
        noise(custom / "top.jsonl", "custom-top")
        noise(custom / "projects" / "nested.jsonl", "custom-nested")
        res, _, _ = _prepare(
            home, root / "out-flat", "--store", f"claude={flat_claude}", "--store", f"codex={flat_codex}", "--store", f"customx={custom}"
        )
        found = {h: res["harness_status"][h]["found"] for h in ("claude", "codex", "customx")}
        assert found == {"claude": 2, "codex": 1, "customx": 2}, res["harness_status"]

        # A folder that cannot be checked is reported, and never falls back to reading the whole root.
        for name, locked, has_projects, expected in (
            ("root", ".", True, {"status": "present_but_unread", "stores": 0, "found": 0, "errors": 1}),
            ("nested", ".claude", False, {"status": "present_but_unread", "stores": 0, "found": 0, "errors": 1}),
            ("mixed", ".claude", True, {"status": "partial", "stores": 1, "found": 1, "errors": 1}),
        ):
            store = root / f"locked-{name}"
            noise(store / "history.jsonl", "noise-history")
            (store / ".claude").mkdir()
            if has_projects:
                _claude_transcript(store / "projects", "claude-real", "Fix the claude build")
            target = store / locked
            target.chmod(0)
            try:
                try:
                    os.listdir(target)
                    return  # root ignores file modes
                except PermissionError:
                    pass
                res, bundles, inv = _prepare(home, root / f"out-locked-{name}", "--store", f"claude={store}")
            finally:
                target.chmod(0o755)
            assert res["harness_status"]["claude"] == expected, (name, res["harness_status"])
            assert [r["path"] for r in inv["present_unread"]] == [str(target.resolve())], (name, inv["present_unread"])
            assert inv["present_unread"][0]["reason"].startswith("read_error:"), (name, inv["present_unread"])
            assert "noise-" not in bundles, (name, bundles)


def test_run_numbered_paired_workers_are_excluded() -> None:
    heading = "# Sessions Audit Run 54 — Paired Host Worker (host-a)"
    role = "You are the read-only paired-host worker for Sessions Audit Run 54 on host-a."
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"
        stores = _linux_orca(home) / "agy-sessions"
        for name, task, truncated in (
            ("heading", f"{heading}\n{role}", False),
            ("heading-truncated", f"{heading}\n{role}", True),
            ("role", role, False),
        ):
            prompt = _orca_worker_prompt(task)
            compact = _agy_transcript(stores / name, f"agy-a-{name}", prompt)
            _agy_transcript(stores / name, f"agy-b-{name}-kid", "Read one batch")
            if truncated:
                full_rows = [json.loads(line) for line in compact.read_text(encoding="utf-8").splitlines()]
                cut = {**full_rows[0], "content": full_rows[0]["content"][:3800], "truncated_fields": ["content"]}
                _write_jsonl(compact, [cut, *full_rows[1:]])
                _write_jsonl(compact.with_name("transcript_full.jsonl"), full_rows)
        ordinary = {
            "agy-quotes-heading": f'Fix why "{heading}" leaked',
            "agy-quotes-role": f'Fix why "{role}" leaked',
            "agy-action-heading": "# Sessions Audit: Fix the paired worker leak",
            "agy-later-line": f"Fix the leaked audit worker. Its prompt was:\n{role}",
        }
        for sid, task in ordinary.items():
            _agy_transcript(stores / sid, sid, _orca_worker_prompt(task))

        res, bundles, inv = _prepare(home, root / "out")
        assert inv["excluded_summary"] == {"excluded_audit_or_miner": 3, "parent_excluded": 3}, inv["excluded_summary"]
        assert res["counts"]["eligible_parent_sessions"] == len(ordinary), res["counts"]
        for sid in ordinary:
            assert f"ERROR: {sid} failed" in bundles, (sid, bundles)


UNPUSHED = "I haven't pushed this yet"
LONG_CLOSING = "Finished the parser change and ran the suite. " + "Every case passes | on both platforms. " * 12 + UNPUSHED


def _quiet_codex(sessions: Path, sid: str, request: str, closing: str, parent: str | None = None) -> None:
    """A Codex session with no errors: one request and one closing message."""
    source = {"source": {"subagent": {"thread_spawn": {"parent_thread_id": parent}}}} if parent else {}
    _write_jsonl(
        sessions / f"rollout-{sid}.jsonl",
        [
            {"type": "session_meta", "timestamp": "2026-12-14T09:00:00Z", "payload": {"id": sid, "cwd": "/work/repo", **source}},
            {"type": "event_msg", "timestamp": "2026-12-14T09:00:01Z", "payload": {"type": "user_message", "message": request}},
            {"type": "event_msg", "timestamp": "2026-12-14T09:01:00Z", "payload": {"type": "agent_message", "message": "Looking at it now."}},
            {"type": "event_msg", "timestamp": "2026-12-14T09:02:00Z", "payload": {"type": "agent_message", "message": closing}},
        ],
    )


def test_error_free_sessions_show_how_they_ended() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        sessions = root / "home" / ".codex" / "sessions"
        _quiet_codex(sessions, "quiet-parent", "Fix the parser", LONG_CLOSING)
        _quiet_codex(sessions, "quiet-kid", "Port the parser tests", LONG_CLOSING, parent="quiet-parent")
        _quiet_codex(sessions, "short-end", "Rename the flag", "Renamed and merged.")
        _codex_transcript(sessions, "failing-parent", "Fix the build")
        for n in range(5):
            _quiet_codex(sessions, f"failing-kid-{n}", f"Build part {n}", LONG_CLOSING, parent="failing-parent")

        res, bundles, _ = _prepare(root / "home", root / "out")
        assert (res["counts"]["clean_parent_sessions"], res["counts"]["eligible_child_sessions"]) == (2, 6), res["counts"]
        lines = bundles.splitlines()

        def only_line(marker: str) -> str:
            found = [ln for ln in lines if marker in ln]
            assert len(found) == 1, (marker, bundles)
            return found[0]

        for sid, request in (
            ("quiet-parent", "Fix the parser"),
            ("quiet-kid", "Port the parser tests"),
            *((f"failing-kid-{n}", f"Build part {n}") for n in range(5)),
        ):
            line = only_line(f"`{sid}`")
            assert request in line and "Finished the parser change" in line and UNPUSHED in line, line
            assert len(line) < 500, line
        for sid in ("quiet-parent", "quiet-kid", "short-end"):
            assert only_line(f"`{sid}`").count("|") == 8, "a pipe in a message must not add a table column"
        assert "| Rename the flag | Renamed and merged. |" in only_line("`short-end`")


CARD_WINDOW_START = datetime(2026, 12, 10, tzinfo=timezone.utc)


def _card(n: int, created: datetime = CARD_WINDOW_START) -> str:
    """A Loop card ID. Its first 48 bits are its creation time in milliseconds."""
    ms = f"{int(created.timestamp() * 1000):012x}"
    return f"{ms[:8]}-{ms[8:]}-7000-8000-{n:012d}"


def _answered(card: str) -> dict[str, Any]:
    return {"id": card, "title": "Ship it?", "state": "answered", "answer": {"answer": {"id": "yes", "kind": "option"}}}


def _items(*items: dict[str, Any], **extra: Any) -> str:
    return json.dumps({"items": list(items), **extra}, separators=(",", ":"))


def _claude_calls(
    projects: Path, sid: str, prompt: str, *calls: tuple[str, dict[str, Any], str | None], day: int = 14, mtime: float | None = DEFAULT_FIXTURE_MTIME
) -> Path:
    """A Claude session that makes each (tool, input, result) call in turn. A None result was never recorded."""
    rows: list[dict[str, Any]] = [{"type": "user", "timestamp": f"2026-12-{day}T09:00:00Z", "message": {"content": prompt}}]
    for i, (tool, tool_input, result) in enumerate(calls):
        stamp = f"2026-12-{day}T09:{i + 1:02d}:00Z"
        rows.append({"type": "assistant", "timestamp": stamp, "message": {"content": [{"type": "tool_use", "id": f"call-{i}", "name": tool, "input": tool_input}]}})
        if result is not None:
            rows.append({"type": "user", "timestamp": stamp, "message": {"content": [{"type": "tool_result", "tool_use_id": f"call-{i}", "content": [{"type": "text", "text": result}]}]}})
    path = projects / "work-repo" / f"{sid}.jsonl"
    _write_jsonl(path, rows, mtime=mtime)
    return path


CLAUDE_ANSWER = "mcp__impeccable__loop_answer"


def _agy_answer(store: Path, cid: str, prompt: str, card: str, result: str, *, name: str = "transcript.jsonl") -> Path:
    path = store / "brain" / cid / ".system_generated" / "logs" / name
    call = {"name": "call_mcp_tool", "args": {"ServerName": "impeccable", "ToolName": "loop_answer", "Arguments": {"id": card}}}
    _write_jsonl(
        path,
        [
            {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-14T09:00:00Z", "content": f"<USER_REQUEST>{prompt}</USER_REQUEST>"},
            {"step_index": 1, "type": "PLANNER_RESPONSE", "created_at": "2026-12-14T09:01:00Z", "tool_calls": [call]},
            {"step_index": 2, "type": "GENERIC", "created_at": "2026-12-14T09:01:01Z", "content": f"Created At: 2026-12-14T09:01:00Z\nCompleted At: 2026-12-14T09:01:01Z\n{result}"},
        ],
    )
    return path


def _check_cards(home: Path, cards: Sequence[str], *extra: str) -> tuple[dict[str, bool], dict[str, Any]]:
    res = run_cli("check-card-reads", "--card-ids", ",".join(cards), "--home-dir", str(home), *extra)
    return {c["id"]: c["answer_read"] for c in res["cards"]}, res


def test_card_answers_received_in_each_harness_count_as_read() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        projects, codex = home / ".claude" / "projects", home / ".codex" / "sessions"
        cards = [_card(n) for n in range(1, 15)]
        c = dict(enumerate(cards, start=1))

        _claude_calls(projects, "claude-by-id", "Ask", (CLAUDE_ANSWER, {"id": c[1]}, _items(_answered(c[1]))))
        # Without an ID the tool returns unread outcomes, each wrapped with its kind. A picture's text can follow.
        _claude_calls(projects, "claude-inbox", "Ask", (CLAUDE_ANSWER, {"wait_seconds": 20}, _items({"kind": "answered", "item": _answered(c[2])}, cursor="1") + " [n] mark"))
        # Antigravity keeps transcripts in a hidden folder, and shortens long results in the compact one.
        _agy_answer(home / ".gemini" / "antigravity-cli", "agy-hidden", "Ask", c[3], _items(_answered(c[3])))
        _agy_answer(_linux_orca(home) / "agy-sessions" / "a", "agy-short", "Ask", c[4], _items(_answered(c[4]))[:80])
        _agy_answer(_linux_orca(home) / "agy-sessions" / "a", "agy-short", "Ask", c[4], _items(_answered(c[4])), name="transcript_full.jsonl")
        _write_jsonl(
            codex / "rollout-codex-mcp.jsonl",
            [{"type": "event_msg", "timestamp": "2026-12-14T09:01:00Z", "payload": {"type": "item_completed", "item": {"type": "McpToolCall", "id": "m1", "server": "impeccable", "tool": "loop_answer", "arguments": {"id": c[5]}, "result": {"content": [{"type": "text", "text": _items(_answered(c[5]))}]}}}}],
        )
        _write_jsonl(
            home / ".codex" / "archived_sessions" / "rollout-codex-fn.jsonl",
            [
                {"type": "response_item", "timestamp": "2026-12-14T09:01:00Z", "payload": {"type": "function_call", "call_id": "f1", "name": CLAUDE_ANSWER, "arguments": json.dumps({"id": c[6]})}},
                {"type": "response_item", "timestamp": "2026-12-14T09:01:01Z", "payload": {"type": "function_call_output", "call_id": "f1", "output": _items(_answered(c[6]))}},
            ],
        )
        _write_jsonl(
            home / ".pi" / "agent" / "sessions" / "pi-1.jsonl",
            [
                {"type": "message", "timestamp": "2026-12-14T09:01:00Z", "message": {"role": "assistant", "content": [{"type": "toolCall", "id": "p1", "name": "loop_answer", "arguments": {"id": c[7]}}]}},
                {"type": "message", "timestamp": "2026-12-14T09:01:01Z", "message": {"role": "toolResult", "toolCallId": "p1", "content": [{"type": "text", "text": _items(_answered(c[7]))}]}},
            ],
        )
        _write_jsonl(
            home / ".grok" / "sessions" / "work" / "grok-1" / "chat_history.jsonl",
            [
                {"type": "assistant", "content": "", "tool_calls": [{"id": "g1", "name": "use_tool", "arguments": json.dumps({"tool_name": "impeccable__loop_answer", "tool_input": {"id": c[8]}})}]},
                {"type": "tool_result", "tool_call_id": "g1", "content": _items(_answered(c[8]))},
            ],
        )
        # Wakes: the Loop app's, one covering two cards, and the Linux listener's.
        wake = 'Impeccable Loop: your card "Ship it?" is answered (id {}); "Then?" is answered (id {}). Read it with loop.answer using that id, then continue.'
        _claude_calls(projects, "claude-woken", wake.format(c[9], c[10]))
        _agy_answer(home / ".gemini" / "antigravity", "agy-woken", f"Impeccable Loop: card {c[11]} was answered or got a reply. Read it with loop.answer and continue.", _card(99), "No card has that id.")
        # Read long before any audit window, but after the card was created.
        _claude_calls(projects, "claude-early", "Ask", (CLAUDE_ANSWER, {"id": c[12]}, _items(_answered(c[12]))), day=11, mtime=datetime(2026, 12, 11, 10, tzinfo=timezone.utc).timestamp())
        # Answered while the asking session still had an open copy.
        _claude_calls(projects, "claude-waits", "Ask", (CLAUDE_ANSWER, {"id": c[13]}, _items({"id": c[13], "state": "open"})), (CLAUDE_ANSWER, {"id": c[13]}, _items(_answered(c[13]))))
        # Claude also saves undated copies of earlier rows, which say nothing about when the card was open.
        replay = _claude_calls(projects, "claude-replays", "Ask", (CLAUDE_ANSWER, {"id": c[14]}, _items({"id": c[14], "state": "open"})), (CLAUDE_ANSWER, {"id": c[14]}, _items(_answered(c[14]))))
        rows = [json.loads(ln) for ln in replay.read_text(encoding="utf-8").splitlines()]
        copies = [{"type": "api-request-blob", "message": r["message"]} for r in rows[1:3]]
        _write_jsonl(replay, [*rows, *copies])

        before = _tree_bytes(home)
        read, res = _check_cards(home, [c[1].upper(), *cards[1:]])
        assert read == dict.fromkeys(cards, True), res
        assert (res["complete"], res["incomplete_reasons"]) == (True, []), res
        by_id = {row["id"]: row["read_by"] for row in res["cards"]}
        assert (by_id[c[3]]["harness"], by_id[c[3]]["session_id"], by_id[c[3]]["via"]) == ("antigravity", "agy-hidden", "loop.answer"), res
        assert by_id[c[9]]["via"] == "wake", res
        assert _tree_bytes(home) == before, "check-card-reads must not change a session store"


def test_card_reads_ignore_everything_but_a_received_answer() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        projects = home / ".claude" / "projects"
        cards = [_card(n) for n in range(1, 11)]
        posted, listed, mentioned, still_open, replied, reopened, own, kid, excluded, unasked = cards
        answer_text = _items(_answered(mentioned))

        _claude_calls(projects, "s-posted", "Ask", ("mcp__impeccable__loop_post", {"title": "Ship it?"}, json.dumps({"id": posted, "state": "open"})))
        _claude_calls(projects, "s-listed", "Ask", ("mcp__impeccable__loop_list", {}, _items({"id": listed, "state": "answered"}, complete=True)))
        # Quoted answers and wakes: in a shell result, a request, and a reply.
        _claude_calls(projects, "s-mentioned", f"Card {mentioned} is answered. loop.answer returned {answer_text}", ("Bash", {"command": "cat loop.answer.log"}, answer_text))
        _claude_calls(projects, "s-quoted-wake", f"Why did this arrive?\nImpeccable Loop: card {mentioned} was answered or got a reply. Read it with loop.answer and continue.")
        _claude_calls(projects, "s-open", "Ask", (CLAUDE_ANSWER, {"id": still_open}, _items({"id": still_open, "state": "open"})))
        # The Linux wake also fires for a thread reply; the read that follows shows which it was.
        _claude_calls(
            projects, "s-replied", f"Impeccable Loop: card {replied} was answered or got a reply. Read it with loop.answer and continue.",
            (CLAUDE_ANSWER, {"id": replied}, _items({"id": replied, "state": "open", "thread": [{"text": "Which one?"}]})),
        )
        _claude_calls(projects, "s-reply-wake", f'Impeccable Loop: your card "Ship it?" has a new reply in its thread (id {replied}). Read it with loop.answer using that id.')
        _claude_calls(projects, "s-closed-wake", f'Impeccable Loop: your card "Ship it?" is closed (id {unasked}). Read it with loop.answer using that id.')
        # Reopening a card retracts the answer an earlier session read.
        _claude_calls(projects, "s-old-answer", "Ask", (CLAUDE_ANSWER, {"id": reopened}, _items(_answered(reopened))), day=12)
        _claude_calls(projects, "s-saw-reopen", "Ask", (CLAUDE_ANSWER, {"wait_seconds": 5}, _items({"kind": "reopened", "item": {"id": reopened, "state": "open"}})), day=13)
        # The audit itself, a subagent of a paired worker started through hc, and a session excluded by ID.
        _claude_calls(projects, "s-audit", "Review AI sessions across the configured hosts and repositories.\nRun ID: n1", (CLAUDE_ANSWER, {"id": own}, _items(_answered(own))))
        _claude_calls(projects, "s-worker", '<hc from="t5 audit" reach="hc send t5"># Sessions audit: paired-host worker\nFollow the brief.</hc>')
        kid_path = _claude_calls(projects, "agent-kid", "Read one batch", (CLAUDE_ANSWER, {"id": kid}, _items(_answered(kid))))
        (projects / "work-repo" / "s-worker" / "subagents").mkdir(parents=True)
        kid_path.rename(projects / "work-repo" / "s-worker" / "subagents" / "agent-kid.jsonl")
        _claude_calls(projects, "s-excluded", "Ask", (CLAUDE_ANSWER, {"id": excluded}, _items(_answered(excluded))))

        read, res = _check_cards(home, cards, "--exclude-session", "s-excluded")
        assert read == dict.fromkeys(cards, False), res
        assert all(row["read_by"] is None for row in res["cards"]), res
        assert res["complete"] is True, res

        # Cards created before --since are named, not checked.
        old = _card(50, datetime(2026, 11, 1, tzinfo=timezone.utc))
        read, res = _check_cards(home, [old, posted], "--since", "2026-12-01T00:00:00Z")
        assert (read, res["created_before_since"]) == ({posted: False}, [old]), res
        # An ID that is not a card ID fails instead of reading as unread.
        for bad in ("not-a-card", ""):
            assert run_cli_raw("check-card-reads", "--card-ids", bad, "--home-dir", str(home)).returncode != 0, bad


def test_card_read_check_reports_what_it_could_not_search() -> None:
    card = _card(1)

    def expect_incomplete(home: Path, reason: str) -> None:
        read, res = _check_cards(home, [card])
        assert (read, res["complete"]) == ({card: False}, False), (reason, res)
        assert any(reason in r for r in res["incomplete_reasons"]), (reason, res)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "empty").mkdir()
        read, res = _check_cards(root / "empty", [card])
        assert (read, res["complete"]) == ({card: False}, True), res

        # An answer this host may have received but did not record in full.
        cut = root / "cut"
        _claude_calls(cut / ".claude" / "projects", "s-cut", "Ask", (CLAUDE_ANSWER, {"id": card}, _items(_answered(card))[:90]))
        expect_incomplete(cut, card)
        saved = root / "saved"
        _agy_answer(saved / ".gemini" / "antigravity-cli", "agy-saved", "Ask", card, "The output was large and was saved to: file:///work/output.txt")
        expect_incomplete(saved, card)
        # Cursor records the call but never its result.
        cursor = root / "cursor"
        _write_jsonl(
            cursor / ".cursor" / "projects" / "work" / "cursor-1.jsonl",
            [{"role": "assistant", "message": {"content": [{"type": "tool_use", "name": "CallMcpTool", "input": {"server": "impeccable", "toolName": "loop_answer", "arguments": {"id": card}}}]}}],
        )
        expect_incomplete(cursor, card)

        # A corrupt Orca journal can hide an account's store.
        journal = root / "journal"
        _linux_orca(journal).mkdir(parents=True)
        (_linux_orca(journal) / "agent-session-domain.db").write_bytes(b"not a sqlite database" * 64)
        expect_incomplete(journal, "Orca")

        # Folders and files this user cannot read, including one whose names list but whose files cannot be opened.
        for name, make, rel, mode in (
            ("store", lambda h: _claude_calls(h / ".claude" / "projects", "s1", "Ask"), ".claude/projects", 0o000),
            ("names", lambda h: _claude_calls(h / ".claude" / "projects", "s1", "Ask"), ".claude/projects/work-repo", 0o400),
            ("file", lambda h: _claude_calls(h / ".claude" / "projects", "s1", "Ask"), ".claude/projects/work-repo/s1.jsonl", 0o000),
            ("brain", lambda h: _agy_answer(h / ".gemini" / "antigravity-cli", "a1", "Ask", card, ""), ".gemini/antigravity-cli/brain", 0o000),
            ("hidden", lambda h: _agy_answer(h / ".gemini" / "antigravity-cli", "a1", "Ask", card, ""), ".gemini/antigravity-cli/brain/a1/.system_generated", 0o000),
            ("profiles", lambda h: _claude_calls(_linux_orca(h) / "claude-profiles" / "p" / "home" / "projects", "s1", "Ask"), ".config/orca/claude-profiles", 0o000),
            ("agy", lambda h: _agy_answer(_linux_orca(h) / "agy-sessions" / "a", "a1", "Ask", card, ""), ".config/orca/agy-sessions", 0o000),
        ):
            home = root / f"denied-{name}"
            make(home)
            blocked = home / rel
            restore = stat.S_IMODE(blocked.stat().st_mode)
            os.chmod(blocked, mode)
            try:
                if os.geteuid() != 0:  # root reads everything
                    expect_incomplete(home, blocked.name)
            finally:
                os.chmod(blocked, restore)


def _reads_and_completeness(home: Path, *cards: str) -> tuple[dict[str, bool], bool]:
    read, res = _check_cards(home, cards)
    return read, res["complete"]


def test_inbox_calls_without_a_full_result_leave_cards_unchecked() -> None:
    card, other, later = _card(1), _card(2), _card(3, datetime(2026, 12, 14, 9, 30, tzinfo=timezone.utc))
    saved = "Output too large (90 KB). Full output saved to: /work/output.txt"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, tool_input, result, complete in (
            ("saved", {"wait_seconds": 20}, saved, False),
            ("cut", {"wait_seconds": 20}, f'{{"items":[{{"id":"{other}",', False),
            # A session ID in the key, or a card ID in the cursor, does not make the call about one card.
            ("keyed", {"question_key": f"audit:x/{_card(8)}", "cursor": f"12:{other}"}, saved, False),
            # A call for one card says nothing about the rest.
            ("one-card", {"id": other}, saved, True),
            ("answered-in-full", {"wait_seconds": 20}, _items(), True),
        ):
            home = root / name
            _claude_calls(home / ".claude" / "projects", "s1", "Ask", (CLAUDE_ANSWER, tool_input, result))
            assert _reads_and_completeness(home, card) == ({card: False}, complete), name
        # No call made before a card existed could have returned its answer.
        assert _reads_and_completeness(root / "saved", later) == ({later: False}, True)

        cursor = root / "cursor"
        _write_jsonl(
            cursor / ".cursor" / "projects" / "work" / "cursor-1.jsonl",
            [{"role": "assistant", "message": {"content": [{"type": "tool_use", "name": "CallMcpTool", "input": {"server": "impeccable", "toolName": "loop_answer", "arguments": {"wait_seconds": 20}}}]}}],
        )
        assert _reads_and_completeness(cursor, card) == ({card: False}, False)

        # A dated wake for another card does not hide the Cursor call whose result is missing.
        mixed = root / "mixed"
        _write_jsonl(
            mixed / ".cursor" / "projects" / "work" / "cursor-1.jsonl",
            [
                {"role": "assistant", "message": {"content": [{"type": "tool_use", "name": "CallMcpTool", "input": {"toolName": "loop_answer", "arguments": {"id": card}}}]}},
                {"role": "user", "timestamp": "2026-12-14T09:00:00Z", "content": f"Impeccable Loop: card {other} was answered or got a reply. Read it with loop.answer and continue."},
            ],
        )
        assert _reads_and_completeness(mixed, card, other) == ({card: False, other: True}, False)
        # Nor does it date the call: a card created after that wake may still be in the missing result.
        mixed_inbox = root / "mixed-inbox"
        _write_jsonl(
            mixed_inbox / ".cursor" / "projects" / "work" / "cursor-1.jsonl",
            [
                {"role": "user", "timestamp": "2026-12-14T09:00:00Z", "content": f"Impeccable Loop: card {other} was answered or got a reply. Read it with loop.answer and continue."},
                {"role": "assistant", "message": {"content": [{"type": "tool_use", "name": "CallMcpTool", "input": {"toolName": "loop_answer", "arguments": {"wait_seconds": 20}}}]}},
            ],
        )
        assert _reads_and_completeness(mixed_inbox, later) == ({later: False}, False)

        # A call that waits can return a card created just after it started.
        during_wait = _card(4, datetime(2026, 12, 14, 9, 1, 20, tzinfo=timezone.utc))
        assert _reads_and_completeness(root / "saved", during_wait) == ({during_wait: False}, False)


def test_saved_results_are_read_only_from_the_session_folder() -> None:
    card, other = _card(1), _card(2)
    answer = _items(_answered(card))
    module = _load_audit_prep()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        def claude(name: str, stub: str, file: str = "output.txt") -> tuple[Path, Path]:
            """A home whose session got the stub as its result, and the path that the stub's {path} names."""
            home = root / name
            saved = home / ".claude" / "projects" / "work-repo" / "s1" / "tool-results" / file
            saved.parent.mkdir(parents=True)
            _claude_calls(home / ".claude" / "projects", "s1", "Ask", (CLAUDE_ANSWER, {"wait_seconds": 20}, stub.format(path=saved, uri=saved.as_uri())))
            return home, saved

        for name, stub, file in (
            ("plain", "Output too large (87.3KB). Full output saved to: {path}\n\nPreview (first 2KB):\n{{\"items\":[{{\"id\":", "output.txt"),
            ("period", "Output has been saved to {path}.\nRead it.", "output.txt"),
            ("size-after", "Full output saved to: {path} (120 KB)", "output.txt"),
            ("size-in-name", "Full output saved to: {path}", "output (120 KB)"),
            ("uri", "Full output saved to: {uri}.", "output file.txt"),
        ):
            home, saved = claude(name, stub, file)
            assert _reads_and_completeness(home, card) == ({card: False}, False), name
            saved.write_text(answer, encoding="utf-8")
            assert _reads_and_completeness(home, card, other) == ({card: True, other: False}, True), name

        # One call that hides many cards is one reason.
        saved.write_text("cut short", encoding="utf-8")
        _, res = _check_cards(home, [_card(n) for n in range(1, 40)])
        assert (res["complete"], len(res["incomplete_reasons"])) == (False, 1), res
        assert "39 cards" in res["incomplete_reasons"][0], res

        # A subagent's results are saved in its parent session's folder.
        home, saved = claude("subagent", "Full output saved to: {path}")
        saved.write_text(answer, encoding="utf-8")
        session = saved.parent.parent
        (session / "subagents").mkdir()
        os.rename(session.with_suffix(".jsonl"), session / "subagents" / "agent-1.jsonl")
        assert _reads_and_completeness(home, card) == ({card: True}, True)

        for wording in ("The output was large and was saved to: {uri}", "The tool's output was truncated due to being too long. You can find the full output in a file at {uri}.\n\nHere is a preview:\nnothing yet"):
            home = root / f"agy-{len(wording)}"
            store = home / ".gemini" / "antigravity-cli"
            saved = store / "brain" / "a1" / ".system_generated" / "steps" / "2" / "output.txt"
            _agy_answer(store, "a1", "Ask", card, wording.format(uri=saved.as_uri()))
            assert _reads_and_completeness(home, card) == ({card: False}, False), wording
            saved.parent.mkdir(parents=True)
            saved.write_text(answer, encoding="utf-8")
            assert _reads_and_completeness(home, card) == ({card: True}, True), wording

        # A path in a transcript is only a claim, so nothing outside the session's own results is opened.
        outside = root / "outside"
        outside.mkdir()
        (outside / "output.txt").write_text(answer, encoding="utf-8")
        home, _ = claude("elsewhere", f"Full output saved to: {outside / 'output.txt'}")
        assert _reads_and_completeness(home, card) == ({card: False}, False)
        home, saved = claude("dot-dot", "Full output saved to: {path}", "../../s2/tool-results/output.txt")
        saved.write_text(answer, encoding="utf-8")
        assert _reads_and_completeness(home, card) == ({card: False}, False)
        home, saved = claude("link", "Full output saved to: {path}")
        os.symlink(outside / "output.txt", saved)
        assert _reads_and_completeness(home, card) == ({card: False}, False)
        home, saved = claude("linked-folder", "Full output saved to: {path}")
        saved.parent.rmdir()
        os.symlink(outside, saved.parent)
        assert _reads_and_completeness(home, card) == ({card: False}, False)
        home, saved = claude("pipe", "Full output saved to: {path}")
        os.mkfifo(saved)
        assert _reads_and_completeness(home, card) == ({card: False}, False)
        home, saved = claude("huge", "Full output saved to: {path}")
        saved.write_text(answer, encoding="utf-8")
        os.truncate(saved, module.MAX_SAVED_RESULT_BYTES + 1)
        assert _reads_and_completeness(home, card) == ({card: False}, False)

        # An answer that is all there may itself talk about saved files.
        home, _ = claude("quoted", _items({**_answered(card), "title": "Report saved to: /work/report.md"}).replace("{", "{{").replace("}", "}}"))
        assert _reads_and_completeness(home, card) == ({card: True}, True)


def test_only_loop_answer_calls_supply_answers() -> None:
    card = _card(1)
    answer = _items(_answered(card))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for i, (tool, tool_input) in enumerate((
            ("Bash", {"command": "cat logs/loop.answer"}),
            ("Bash", {"command": "rg mcp__impeccable__loop_answer"}),
            ("Read", {"file_path": "/work/docs/loop_answer"}),
            ("Grep", {"pattern": "mcp__impeccable__loop_answer"}),
            ("loop_answer notes", {}),
        )):
            for result in (answer, "Full output saved to: /work/output.txt"):
                home = root / f"tool-{i}-{len(result)}"
                _claude_calls(home / ".claude" / "projects", "s1", "Ask", (tool, tool_input, result))
                assert _reads_and_completeness(home, card) == ({card: False}, True), (tool, tool_input, result)

        # Antigravity runs tools in parallel; each result belongs to the call at its position.
        loop_call = {"name": "call_mcp_tool", "args": {"ToolName": "loop_answer", "Arguments": {"id": card}}}
        shell_call = {"name": "run_command", "args": {"CommandLine": "cat notes"}}
        still_open = _items({"id": card, "state": "open"})
        for name, calls, results, expected in (
            ("shell-quotes", [loop_call, shell_call], [still_open, answer], (False, True)),
            ("shell-saved", [shell_call, loop_call], ["The output was large and was saved to: file:///work/o.txt", still_open], (False, True)),
            ("answer-second", [shell_call, loop_call], ["ok", answer], (True, True)),
        ):
            rows: list[dict[str, Any]] = [{"step_index": 1, "type": "PLANNER_RESPONSE", "created_at": "2026-12-14T09:01:00Z", "tool_calls": calls}]
            rows += [{"step_index": 2 + n, "type": "GENERIC", "created_at": f"2026-12-14T09:01:0{n + 1}Z", "content": r} for n, r in enumerate(results)]
            home = root / name
            _write_jsonl(home / ".gemini" / "antigravity-cli" / "brain" / "a1" / ".system_generated" / "logs" / "transcript.jsonl", rows)
            read, complete = _reads_and_completeness(home, card)
            assert (read[card], complete) == expected, name


def test_wake_that_does_not_name_the_tool_counts_as_read() -> None:
    card = _card(1)
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        _claude_calls(home / ".claude" / "projects", "s1", f"Impeccable Loop: your card {card} has an answer.")
        assert _reads_and_completeness(home, card) == ({card: True}, True)


def test_calls_with_no_recorded_result_leave_cards_unchecked() -> None:
    card, other = _card(1), _card(2)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, calls, cards, expected in (
            ("inbox", [({"wait_seconds": 25}, None)], [card], ([], False)),
            ("by-id", [({"id": card}, None)], [card], ([], False)),
            ("other-card", [({"id": other}, None)], [card], ([], True)),
            ("read-later", [({"id": card}, None), ({"id": card}, _items(_answered(card)))], [card], ([card], True)),
            # A call after the read cannot undo it, but it can hold the new answer of a card reopened since.
            ("read-before", [({"id": card}, _items(_answered(card))), ({"id": card}, None)], [card], ([card], True)),
            ("reopened", [({"id": card}, _items(_answered(card))), ({"id": card}, _items({"id": card, "state": "open"})), ({"id": card}, None)], [card], ([], False)),
        ):
            home = root / name
            _claude_calls(home / ".claude" / "projects", "s1", "Ask", *[(CLAUDE_ANSWER, tool_input, result) for tool_input, result in calls])
            read, complete = _reads_and_completeness(home, *cards)
            assert ([c for c in cards if read[c]], complete) == expected, name

        # Antigravity has moved past the call's step, or stopped at it.
        call = {"name": "call_mcp_tool", "args": {"ToolName": "loop_answer", "Arguments": {"id": card}}}
        rows: list[dict[str, Any]] = [
            {"step_index": 1, "type": "PLANNER_RESPONSE", "created_at": "2026-12-14T09:01:00Z", "tool_calls": [call]},
            {"step_index": 3, "type": "USER_INPUT", "created_at": "2026-12-14T09:02:00Z", "content": "<USER_REQUEST>Stop</USER_REQUEST>"},
            {"step_index": 4, "type": "PLANNER_RESPONSE", "created_at": "2026-12-14T09:03:00Z", "content": "Stopped."},
        ]
        for name, kept in (("moved-on", rows), ("stopped", rows[:1])):
            home = root / name
            _write_jsonl(home / ".gemini" / "antigravity-cli" / "brain" / "a1" / ".system_generated" / "logs" / "transcript.jsonl", kept)
            assert _reads_and_completeness(home, card) == ({card: False}, False), name


def test_codex_archives_are_searched_without_active_sessions() -> None:
    card = _card(1)

    def archive_answer(codex_home: Path) -> None:
        _write_jsonl(
            codex_home / "archived_sessions" / "rollout-archived.jsonl",
            [
                {"type": "response_item", "timestamp": "2026-12-14T09:01:00Z", "payload": {"type": "function_call", "name": "mcp__impeccable__loop_answer", "call_id": "f1", "arguments": json.dumps({"id": card})}},
                {"type": "response_item", "timestamp": "2026-12-14T09:01:01Z", "payload": {"type": "function_call_output", "call_id": "f1", "output": _items(_answered(card))}},
            ],
        )

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for i, rel in enumerate((".codex", ".accounts/codex/account-a", ".config/orca/codex-runtime-home/home")):
            home = root / f"home-{i}"
            archive_answer(home / rel)
            assert _reads_and_completeness(home, card) == ({card: True}, True), rel

        # A named store: the account folder, or its sessions folder with the archive beside it.
        empty, account = root / "empty", root / "codex-store"
        empty.mkdir()
        archive_answer(account)
        assert _check_cards(empty, [card], "--store", f"codex={account}")[0] == {card: True}
        (account / "sessions").mkdir()
        assert _check_cards(empty, [card], "--store", f"codex={account / 'sessions'}")[0] == {card: True}


def test_card_rows_date_the_latest_read_and_open_sightings() -> None:
    read_only, reopened, only_open, unseen = cards = [_card(n) for n in range(1, 5)]
    with tempfile.TemporaryDirectory() as tmp:
        projects = Path(tmp) / ".claude" / "projects"
        _claude_calls(projects, "s-first", "Ask", (CLAUDE_ANSWER, {"id": read_only}, _items(_answered(read_only))), (CLAUDE_ANSWER, {"id": reopened}, _items(_answered(reopened))), day=12)
        _claude_calls(projects, "s-again", "Ask", (CLAUDE_ANSWER, {"id": read_only}, _items(_answered(read_only))), day=13)
        _claude_calls(projects, "s-open", "Ask", (CLAUDE_ANSWER, {}, _items(*({"id": c, "state": "open"} for c in (reopened, only_open)))), day=13)
        _, res = _check_cards(Path(tmp), cards)
        rows = {c["id"]: (c["answer_read"], c["latest_read_at"], c["latest_open_at"]) for c in res["cards"]}
        assert rows == {
            read_only: (True, "2026-12-13T09:01:00.000Z", None),
            reopened: (False, "2026-12-12T09:02:00.000Z", "2026-12-13T09:01:00.000Z"),
            only_open: (False, None, "2026-12-13T09:01:00.000Z"),
            unseen: (False, None, None),
        }, res


def test_interrupted_call_does_not_parse_the_rest_of_the_transcript() -> None:
    card = _card(1)
    module = _load_audit_prep()
    with tempfile.TemporaryDirectory() as tmp:
        path = _claude_calls(
            Path(tmp), "s1", "Ask", (CLAUDE_ANSWER, {"wait_seconds": 25}, None), *[("Bash", {"command": "true"}, "ok")] * 40,
            (CLAUDE_ANSWER, {"id": card}, _items(_answered(card))),
        )
        parsed = 0
        real_loads = json.loads

        def counting_loads(*args: Any, **kwargs: Any) -> Any:
            nonlocal parsed
            parsed += 1
            return real_loads(*args, **kwargs)

        setattr(module, "json", type("CountingJson", (), {**vars(json), "loads": staticmethod(counting_loads)}))
        found = list(module._scan_card_evidence(module._Transcript("claude", "s1", path, 0.0), {card}))
        assert [f[:3] for f in found] == [(card, "read", "loop.answer"), (card, "unclear", "loop.answer")], found
        assert parsed < 10, parsed


def test_unreadable_symlink_hides_only_its_own_target() -> None:
    card = _card(1)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        locked = root / "locked"
        (locked / "sub").mkdir(parents=True)
        # Links into the locked folder: one beside real sessions, one standing in for Codex's archive.
        beside, archive = root / "beside", root / "archive"
        for home in (beside, archive):
            projects = home / ".claude" / "projects"
            _claude_calls(projects, "zzz-real", "Ask", (CLAUDE_ANSWER, {"id": card}, _items(_answered(card))), ("Bash", {"command": "false"}, "ok"))
        os.symlink(locked / "sub", beside / ".claude" / "projects" / "aaa-link")
        (archive / ".codex" / "sessions").mkdir(parents=True)
        os.symlink(locked / "sub", archive / ".codex" / "archived_sessions")
        os.chmod(locked, 0o000)
        try:
            if os.geteuid() == 0:  # root reads everything
                return
            for home, link in ((beside, "aaa-link"), (archive, "archived_sessions")):
                read, res = _check_cards(home, [card])
                assert (read, res["complete"]) == ({card: True}, False), (link, res)
                assert len(res["incomplete_reasons"]) == 1 and "Permission denied" in res["incomplete_reasons"][0], res
            res, _, inv = _prepare(beside, root / "out")
            assert res["harness_status"]["claude"] == {"status": "partial", "stores": 1, "found": 1, "errors": 1}, res["harness_status"]
            assert inv["present_unread"][0]["path"].endswith("aaa-link"), inv["present_unread"]
        finally:
            os.chmod(locked, 0o755)


def test_launcher_opening_texts_are_excluded() -> None:
    detect = _load_audit_prep().detect_exclusion_reason
    for opening in (
        "Review AI sessions across the configured hosts and repositories, including acme/widgets.\nRun ID: 2026-12-14",
        "# Sessions audit: paired-host worker\n\nRead and follow the brief.",
    ):
        for text in (
            opening,
            f'<hc from="t5 launcher" reach="hc send t5 when done or stuck">{opening}</hc>',
            f'\n\n<pasted_content id="1a2b">\n<hc from="t5 launcher">{opening}</hc>\n</pasted_content>',
        ):
            assert detect("sid", text, set(), set(), "") == "excluded_audit_or_miner", text
    prompt = PROMPT_DOC.read_text(encoding="utf-8")
    assert "```text\nReview AI sessions across the configured hosts and repositories" in prompt
    assert "`# Sessions audit: paired-host worker`" in prompt
    quoted = '<hc from="t5 lead">Fix the audit. Its worker brief opens with `# Sessions audit: paired-host worker`.</hc>'
    assert detect("sid", quoted, set(), set(), "") is None


def test_sessions_audit_prompt_launch_and_follow_through_rules() -> None:
    text = PROMPT_DOC.read_text(encoding="utf-8")
    prompt = text.partition("```text\n")[2].partition("\n```")[0]

    def block(start: str, end: str) -> str:
        assert start in prompt and end in prompt.partition(start)[2], (start, end)
        return prompt.partition(start)[2].partition(end)[0]

    orca = block("Paired-host setup with Orca", "Paired-host setup with Herdr")
    herdr = block("Paired-host setup with Herdr", "\n1. ")

    # Each block is complete, so the owner can delete the other one.
    for phrase in (
        "orca orchestration worker-start --on <paired host> --worktree <existing read-only workspace>",
        'orca orchestration check --wait --types "worker_done,escalation" --timeout-ms 1800000',
        "orca orchestration worker-stop --dispatch",
        "orca automations show",
    ):
        assert phrase in orca, phrase
        assert phrase not in herdr, phrase
    assert "hc " not in orca, orca
    for phrase in (
        "hc exec --on <paired host> mktemp -d",
        "hc run --bg --on <paired host>",
        "same agent, model, and effort",
        "hc wait",
        "30 minutes",
        "not the exit code of `hc wait`",
        "must end without creating `findings.md`",
        "hc kill",
        "hc rm",
        "even when the audit fails",
    ):
        assert phrase in herdr, phrase
    # `agy` exits on a bare positional prompt; `claude` and `codex` take one.
    assert '[agent command] "[first message]"' not in herdr, herdr
    for phrase in (
        '[agent command] [prompt flag] "[first message]"',
        "`-i` for `agy`",
        "nothing for `claude` or `codex`",
    ):
        assert phrase in herdr, phrase
    # Without a name, `hc` lists the paired-host worker only by its terminal ID.
    # `hc` refuses to start a worker whose name is invalid or already in use.
    for phrase in (
        "hc run --bg --on <paired host> --name [worker name] --cwd <existing read-only checkout>",
        "`[worker name]` is the launch message's `Run ID` if that starts with `sessions-audit-`",
        "at most 32 characters from `a-z`, `0-9`, `-`, and `_`",
        "no live terminal there already has it",
        "otherwise `sessions-audit-YYYYMMDD-HHMMSS` from the current UTC time",
    ):
        assert phrase in herdr, phrase
    # Naming a way to message the primary would invite the worker to use it.
    assert "hc send" not in prompt and "worker_done" not in herdr, herdr

    # Launcher contract.
    assert "`Run ID: [id]`" in prompt and "leave it out of follow-up reports" in prompt
    assert "With no run ID, add no such line" in prompt
    # Closing the old session first leaves its open cards with no chat to wake.
    after = next(ln for ln in text.splitlines() if ln.startswith("| After publishing |"))
    assert "starts the next run before it closes this session" in after, after
    assert "only once that run's report is published" in after, after

    # Another session's card is listed, never opened, and reported only the second time.
    for phrase in (
        "Never open one with `loop.answer`",
        "created in the past 7 days",
        "- 604800) * 1000",
        "`critique-arrived:`",
        "`journey:`",
        "`artifact:`",
        "audit_prep.py check-card-reads",
        "--since [7 days ago UTC]",
        "answered, not yet read",
        "the latest `latest_read_at` from any host is no earlier than the latest `latest_open_at` from any host",
        "only if the previous full report also listed it",
        '"unchecked"',
        "every scheduled night since the last full report",
        "every scheduler that host still uses",
        "how each one ended",
    ):
        assert phrase in prompt, phrase


def test_drift_subcommand_removed() -> None:
    proc = run_cli_raw("drift")
    assert proc.returncode != 0, "drift subcommand should not exist"


def main() -> int:
    tests = [
        test_history_and_query_decisions,
        test_one_line_decision_format,
        test_decisions_subbullets_dispositions_and_reopen_guards,
        test_report_summary_host_drift_and_unclipped_unread,
        test_prepare_window_slicing_folding_journal_and_signal_bundling,
        test_inherited_unread_schema_routing_and_prewindow,
        test_child_friction_parity,
        test_symlinked_directory_walk_cycle_and_dangling_guard,
        test_friction_230_clip_and_dynamic_fences,
        test_source_readonly_and_output_confinement,
        test_sessions_audit_prompt_contracts,
        test_review_regressions_multiharness_exclusion_and_resilience,
        test_cli_help_and_decisions_multiformat_and_raw_fallback,
        test_pr_review_hardening_regressions,
        test_macos_and_dual_root_orca_discovery,
        test_paired_audit_workers_are_excluded,
        test_case_insensitive_and_paired_worker_exclusions,
        test_antigravity_truncated_first_user_resolution_and_fallbacks,
        test_unanswered_inputs_promote_to_signal,
        test_orca_journal_failed_turns_surface_as_signal,
        test_grok_chat_history_sessions,
        test_antigravity_unread_dedup_across_stores,
        test_live_wal_databases_are_read_in_place,
        test_wal_sidecar_states_leave_source_stores_untouched,
        test_locked_databases_fail_closed,
        test_unreadable_databases_are_reported,
        test_closed_wal_read_fails_when_a_writer_comes_and_goes,
        test_closed_wal_read_retries_when_a_writer_starts,
        test_live_wal_reader_sees_one_commit_across_queries,
        test_account_stores_are_discovered,
        test_unreadable_account_stores_are_reported,
        test_manual_store_account_roots_are_normalized,
        test_run_numbered_paired_workers_are_excluded,
        test_error_free_sessions_show_how_they_ended,
        test_card_answers_received_in_each_harness_count_as_read,
        test_card_reads_ignore_everything_but_a_received_answer,
        test_card_read_check_reports_what_it_could_not_search,
        test_inbox_calls_without_a_full_result_leave_cards_unchecked,
        test_saved_results_are_read_only_from_the_session_folder,
        test_only_loop_answer_calls_supply_answers,
        test_wake_that_does_not_name_the_tool_counts_as_read,
        test_calls_with_no_recorded_result_leave_cards_unchecked,
        test_codex_archives_are_searched_without_active_sessions,
        test_card_rows_date_the_latest_read_and_open_sightings,
        test_interrupted_call_does_not_parse_the_rest_of_the_transcript,
        test_unreadable_symlink_hides_only_its_own_target,
        test_launcher_opening_texts_are_excluded,
        test_sessions_audit_prompt_launch_and_follow_through_rules,
        test_drift_subcommand_removed,
    ]
    for fn in tests:
        fn()
    print(f"sessions-audit checks: all {len(tests)} suites passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
