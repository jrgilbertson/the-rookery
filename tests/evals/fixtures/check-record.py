#!/usr/bin/env python3
"""Exercise the public record CLI against synthetic Promptfoo and session files."""
import json
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

TOOL = Path(__file__).resolve().parents[3] / "scripts/evals/record.py"


def cli(*args, ok=True):
    proc = subprocess.run([sys.executable, "-I", TOOL, *args], capture_output=True, text=True,
                          env={**os.environ, "USER": "case-operator", "LOGNAME": "case-operator"})
    assert (proc.returncode == 0) == ok, proc.stderr
    return proc.stdout.strip()


def check_hash(root):
    paths = ["cases/a/prompt.md", "fixture.py", "fixtures/sub/example", "suite-assertions.cjs", "suite-checks.mjs"]
    for name in paths:
        path = root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(name.encode())
    original = cli("hash", root)
    assert len(original) == 64
    for name in paths:
        path = root / name
        path.write_bytes(b"changed")
        assert cli("hash", root) != original
        path.write_bytes(name.encode())
    (root / "README.md").touch()
    assert cli("hash", root) == original
    (root / paths[0]).rename(root / "cases/a/renamed")
    assert cli("hash", root) != original
    (root / "cases/link").symlink_to(root / "README.md")
    cli("hash", root, ok=False)


def check_export(root, spelling):
    """Stage a run under root, name it to the CLI through spelling, and log both in the transcript."""
    work, out, named = root / "run", root / "draft", spelling / "run"
    logs = work / "claude-home/projects/project"
    logs.mkdir(parents=True)
    case_dir = work / "cases/one"
    case_dir.mkdir(parents=True)
    (case_dir / "prompt.md").write_text("Read the fixture")
    manifest = dict(suite="demo", revision="a"*40, skillTrees={"demo": "b"*40}, caseSetSha256=cli("hash", work), cases=["one"])
    (work / "manifest.json").write_text(json.dumps(manifest))
    session = "synthetic-session"
    response = dict(sessionId=session, tokenUsage={"prompt": 101, "completion": 12}, cost=0.15)
    result = {"response": response, "provider": {"label": "Claude with skill"}, "testCase": {"description": "one"}}
    (work / "results-one-claude-skill.json").write_text(json.dumps({"results": {"results": [result]}}))
    path = logs / f"{session}.jsonl"
    token = "gh" + "p_" + "synthetic" * 5
    private = [str(work), str(named), str(Path.home()), "/Users/" + "someone", "/home/" + "someone",
               "/private/var/" + "scratch", "/var/folders/" + "scratch", "case-operator", socket.gethostname(), token]
    rows = [
        {"type": "user", "sessionId": session, "message": {"role": "user", "content": "Read the fixture"}},
        {"type": "assistant", "sessionId": session, "message": {"role": "assistant", "content": [
            {"type": "thinking", "thinking": "hidden reasoning"}, {"type": "redacted_thinking", "data": "hidden bytes"},
            {"type": "tool_use", "id": "t1", "name": "Read", "input": {"path": str(named) + "/sample", "access_token": "fixture-structured"}},
        ]}},
        {"type": "user", "sessionId": session, "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "t1", "content": " ".join(private) + f" {work}/staged" + ' password="fixture-password two words" Authorization: Basic fixture-authorization'}]}},
        {"type": "assistant", "sessionId": session, "message": {"role": "assistant", "content": "finished"}},
    ]
    embedded = json.dumps({"password": 'prefix"private-password-suffix', "api_key": "single'quote-secret"})
    rows[2]["message"]["content"][0]["content"] += " " + embedded
    def save():
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    def export(target, ok=True):
        cli("export", named, "--out", target, ok=ok)

    save()
    (logs / "newest.jsonl").write_text("this is not the requested session")
    export(out)
    assert out.stat().st_mode & 0o777 == 0o700
    body = (out / "one-claude-skill.json").read_text()
    assert all(s not in body for s in [*private, "hidden", "thinking", "fixture-password", "two words", "fixture-authorization", "fixture-structured", "private-password-suffix", "quote-secret"])
    assert all(s in body for s in ["<run>/sample", "<run>/staged", "tool_result", "Read", "finished", "Read the fixture"])
    assert "101 | 12 | 0.15 | Pending" in (out / "README.md").read_text()
    assert "one / claude-baseline" in (out / "README.md").read_text()
    export(out, ok=False)
    assert (out / "one-claude-skill.json").read_text() == body
    # An SDK startup failure has no session. Keep its row beside successful evidence.
    failure = {"provider": {"label": "Claude baseline"}, "testCase": {"description": "one"},
               "response": {"error": "private authentication detail"}}
    failure_path = work / "results-one-claude-baseline.json"
    for index, variant in enumerate([failure, {k: v for k, v in failure.items() if k != "response"} | {"failureReason": 2},
                                     failure | {"response": None, "failureReason": 2},
                                     failure | {"response": {"error": "startup", "tokenUsage": None}}]):
        failure_path.write_text(json.dumps({"results": {"results": [variant]}}))
        mixed = root / f"mixed-{index}"
        export(mixed)
        readme = (mixed / "README.md").read_text()
        assert "Unmeasured (harness error)" in readme and "private authentication detail" not in readme
        assert "Unreported" in readme and "one / claude-baseline" not in readme
        assert (mixed / "one-claude-skill.json").read_text() == body
        assert not (mixed / "one-claude-baseline.json").exists()
    failure["response"] = {"output": "successful response with missing ID"}
    failure_path.write_text(json.dumps({"results": {"results": [failure]}}))
    export(root / "missing-id", ok=False)
    failure_path.unlink()
    bad = root / "bad"
    rows[-1]["message"]["content"] = "-----BEGIN " + "PRIVATE KEY-----"
    save()
    export(bad, ok=False)
    assert not bad.exists()
    rows[-1]["message"]["content"] = 'password="unterminated input'
    save()
    export(bad, ok=False)
    assert not bad.exists()
    rows[-1]["sessionId"] = "different"
    rows[-1]["message"]["content"] = "another conversation"
    save()
    export(bad, ok=False)
    path.unlink()
    export(bad, ok=False)
    outside = root / "outside.jsonl"
    outside.touch()
    path.symlink_to(outside)
    export(bad, ok=False)
    assert not bad.exists()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as name:
        scratch = Path(name)
        check_hash(scratch / "suite")
        # Transcripts may log a run through a linked parent, as macOS logs /var for /private/var.
        # The plain pair differs only where the scratch directory is linked, as on macOS.
        plain, real, linked = scratch / "plain", scratch / "real", scratch / "linked"
        plain.mkdir()
        real.mkdir()
        linked.symlink_to(real)
        check_export(plain, plain.resolve())
        check_export(real, linked)
    print("Record hash, session matching and private export passed")
