#!/usr/bin/env python3
"""Deterministic offline tests for scripts/sessions-audit/audit_prep.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "scripts" / "sessions-audit" / "audit_prep.py"
SYNTHETIC_OWNER_UUID = "00000000-0000-7000-8000-000000000001"
SYNTHETIC_OWNER_UUID_2 = "00000000-0000-7000-8000-000000000002"
AUTOMATIONS_README_BOILERPLATE = """# Automation runs

1. Clone the private repository if needed, then run
   `git -C ~/.local/state/automation-runs pull --rebase --autostash`.
   Read the owner's Loop identity and Loop workspace mappings recorded in this
   README, plus the slug's decisions and three newest reports across hosts for
   audit context (Loop catch-up queries Loop across all earlier runs rather than
   limiting lookup to those three reports). Give each repository target its own
   `<slug>-<repository name>`. When migrating a live job from a bare slug,
   record that predecessor in the pasted prompt and read its history for this
   target alongside the new slug's. Write new records under the new slug.
2. Mark repeat findings and check whether earlier fixes held. Revisit a
   declined item only with materially new evidence and a deferred item when
   its recorded condition is met.
3. Save each report under `<slug>/runs/YYYY-MM-DD-HHMMSS-[host].md`.
   Use UTC and the short host name (`hostname -s`). Include the window and
   numbered findings with stable titles. Create a new file every time.
4. Commit only the files for this run, pull with rebase and autostash, and
   push.
5. Append each answered finding to `<slug>/decisions.md` once.
"""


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

        (hist / "README.md").write_text(
            AUTOMATIONS_README_BOILERPLATE
            + "\n"
            + f"- Owner Loop identity: `{SYNTHETIC_OWNER_UUID}`\n"
            + "- Personal Loop workspace: `owner-personal`\n"
            + "- Repository `acme/widgets` Loop workspace: `acme-team`\n",
            encoding="utf-8",
        )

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

        assert brief["readme"]["has_owner_identity"] is True
        assert brief["readme"]["owner_loop_ids"] == [SYNTHETIC_OWNER_UUID]
        assert brief["readme"]["personal_workspaces"] == ["owner-personal"]
        assert brief["readme"]["repo_workspaces"] == {"acme/widgets": "acme-team"}
        assert brief["readme"]["needs_raw_read"] is False, brief["readme"]
        assert brief["readme"]["readme_path"] == str((hist / "README.md").resolve())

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


def test_readme_layouts_and_raw_fallback() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # 1. Heading-scoped + 3-column table + storage boilerplate + fenced decoy
        h1 = root / "h1"
        (h1 / "sessions-audit" / "runs").mkdir(parents=True)
        (h1 / "README.md").write_text(
            AUTOMATIONS_README_BOILERPLATE
            + "\n## Owner Loop identity\n\n"
            + f"- `{SYNTHETIC_OWNER_UUID}`\n"
            + f"- {SYNTHETIC_OWNER_UUID_2}\n\n"
            + "## Personal Loop workspace\n\n"
            + "- owner-personal\n\n"
            + "## Repository Loop workspaces\n\n"
            + "| Repository | Loop workspace | Notes |\n"
            + "| --- | --- | --- |\n"
            + "| `acme/widgets` | `acme-team` | primary repo |\n"
            + "| acme/gadgets | gadgets-ws | bare tokens |\n\n"
            + "```markdown\n"
            + "- Owner Loop identity: `99999999-9999-7999-8999-999999999999`\n"
            + "- Personal Loop workspace: `decoy-personal`\n"
            + "| decoy/repo | decoy-ws | ignored |\n"
            + "```\n",
            encoding="utf-8",
        )
        b1 = run_cli("history", "--history-dir", str(h1), "--out", str(root / "o1"))
        r1 = b1["readme"]
        assert r1["owner_loop_ids"] == [SYNTHETIC_OWNER_UUID, SYNTHETIC_OWNER_UUID_2], r1
        assert r1["personal_workspaces"] == ["owner-personal"], r1
        assert r1["repo_workspaces"] == {"acme/widgets": "acme-team", "acme/gadgets": "gadgets-ws"}, r1
        assert r1["needs_raw_read"] is False, r1
        assert r1["readme_path"] == str((h1 / "README.md").resolve())

        # 2. Key-value table layout
        h2 = root / "h2"
        (h2 / "sessions-audit" / "runs").mkdir(parents=True)
        (h2 / "README.md").write_text(
            "# Automation runs\n\n"
            "| Setting | Value |\n"
            "| --- | --- |\n"
            f"| Owner Loop identity | `{SYNTHETIC_OWNER_UUID}` |\n"
            "| Personal Loop workspace | `owner-personal` |\n"
            "| Repository `acme/widgets` workspace | `acme-team` |\n",
            encoding="utf-8",
        )
        b2 = run_cli("history", "--history-dir", str(h2), "--out", str(root / "o2"))
        r2 = b2["readme"]
        assert r2["owner_loop_ids"] == [SYNTHETIC_OWNER_UUID], r2
        assert r2["personal_workspaces"] == ["owner-personal"], r2
        assert r2["repo_workspaces"] == {"acme/widgets": "acme-team"}, r2
        assert r2["needs_raw_read"] is False, r2

        # 3. Partial-category README (personal parses, repo uses unrecognized prose)
        h3 = root / "h3"
        (h3 / "sessions-audit" / "runs").mkdir(parents=True)
        (h3 / "README.md").write_text(
            "# Automation runs\n\n"
            f"- Owner Loop identity: `{SYNTHETIC_OWNER_UUID}`\n"
            "- Personal Loop workspace: `owner-personal`\n"
            "- Repository workspaces are stored in the team handbook.\n",
            encoding="utf-8",
        )
        b3 = run_cli("history", "--history-dir", str(h3), "--out", str(root / "o3"))
        r3 = b3["readme"]
        assert r3["personal_workspaces"] == ["owner-personal"], r3
        assert r3["repo_workspaces"] == {}, r3
        assert r3["needs_raw_read"] is True, r3
        assert r3["readme_path"] == str((h3 / "README.md").resolve())

        # 4. Mixed-format README (1 recognized repo + 1 unrecognized mapping-bearing line)
        h4 = root / "h4"
        (h4 / "sessions-audit" / "runs").mkdir(parents=True)
        (h4 / "README.md").write_text(
            "# Automation runs\n\n"
            f"- Owner Loop identity: `{SYNTHETIC_OWNER_UUID}`\n"
            "- Personal Loop workspace: `owner-personal`\n"
            "- Repository `acme/widgets` Loop workspace: `acme-team`\n"
            "- Secondary repo workspace: configured via external vault\n",
            encoding="utf-8",
        )
        b4 = run_cli("history", "--history-dir", str(h4), "--out", str(root / "o4"))
        r4 = b4["readme"]
        assert r4["repo_workspaces"] == {"acme/widgets": "acme-team"}, r4
        assert r4["needs_raw_read"] is True, r4
        assert r4["readme_path"] == str((h4 / "README.md").resolve())

        # 5. Missing README sets missing: true and needs_raw_read: false
        h5 = root / "h5"
        (h5 / "sessions-audit" / "runs").mkdir(parents=True)
        b5 = run_cli("history", "--history-dir", str(h5), "--out", str(root / "o5"))
        r5 = b5["readme"]
        assert r5.get("missing") is True, r5
        assert r5["needs_raw_read"] is False, r5


def test_decisions_subbullets_dispositions_and_reopen_guards() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        hist = root / "history"
        slug = hist / "sessions-audit"
        (slug / "runs").mkdir(parents=True)
        (hist / "README.md").write_text(
            f"- Owner Loop identity: `{SYNTHETIC_OWNER_UUID}`\n"
            "- Personal Loop workspace: `owner-personal`\n"
            "- Repository `acme/widgets` Loop workspace: `acme-team`\n",
            encoding="utf-8",
        )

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
        (hist / "README.md").write_text(
            f"- Owner Loop identity: `{SYNTHETIC_OWNER_UUID}`\n"
            "- Personal Loop workspace: `owner-personal`\n"
            "- Repository `acme/widgets` Loop workspace: `acme-team`\n",
            encoding="utf-8",
        )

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


def test_drift_subcommand_removed() -> None:
    proc = run_cli_raw("drift")
    assert proc.returncode != 0, "drift subcommand should not exist"


def main() -> int:
    tests = [
        test_history_and_query_decisions,
        test_readme_layouts_and_raw_fallback,
        test_decisions_subbullets_dispositions_and_reopen_guards,
        test_report_summary_host_drift_and_unclipped_unread,
        test_drift_subcommand_removed,
    ]
    for fn in tests:
        fn()
    print(f"sessions-audit checks: all {len(tests)} suites passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
