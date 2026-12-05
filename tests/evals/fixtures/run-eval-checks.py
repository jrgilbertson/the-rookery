#!/usr/bin/env python3
"""Run the offline gate, then prove it detects regressions in the shipped tools."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TOOLS = Path("scripts/evals")
SUITES = ["active-learning", "managing-issues", "managing-obsidian-tasks",
          "personal-chief-of-staff", "repo-captain", "reviewing-prs"]


def run(repo, *args, ok=True, env=None):
    result = subprocess.run(args, cwd=repo, capture_output=True, text=True, timeout=90, env=env)
    assert (result.returncode == 0) == ok, f"{args}: {result.stdout}\n{result.stderr}"
    return result.stdout.strip()


def discover_suites(evals):
    """Fail unless evals/ holds exactly SUITES, using check-fixtures.mjs's rule for what is a suite."""
    with os.scandir(evals) as entries:
        found = sorted(e.name for e in entries if e.is_dir(follow_symlinks=False) and e.name != "node_modules")
    assert found == sorted(SUITES), f"Suites under evals/ {found} differ from SUITES {sorted(SUITES)}"


def discovery_failures(temp):
    """An unlisted or missing suite directory fails discovery; package files and node_modules do not."""
    evals = temp / "evals"
    for name in [*SUITES, "node_modules"]:
        (evals / name).mkdir(parents=True)
    (evals / "package.json").touch()
    discover_suites(evals)
    unlisted, listed = evals / "unlisted-skill", evals / SUITES[0]
    for label, change, undo in [("an unlisted", unlisted.mkdir, unlisted.rmdir),
                                ("a missing", listed.rmdir, listed.mkdir)]:
        change()
        try:
            discover_suites(evals)
        except AssertionError:
            undo()
        else:
            raise AssertionError(f"Suite discovery accepted {label} suite")


def add_promptfoo_stub(work):
    stub = work / "node_modules/.bin/promptfoo"
    stub.parent.mkdir(parents=True, exist_ok=True)
    stub.write_text("#!/bin/sh\ntouch promptfoo-started\n")
    stub.chmod(0o700)
    return work / "promptfoo-started"


def check_timeout_fallback(repo, work, env):
    """Homebrew coreutils can be installed without timeout or gtimeout on PATH."""
    case = "caller-approved-item"
    marker = add_promptfoo_stub(work)
    # Every command the launcher needs, except the two timeout names.
    no_timeout = work.parent / "path-without-timeout"
    no_timeout.mkdir()
    for directory in env["PATH"].split(os.pathsep):
        for tool in Path(directory).glob("*") if Path(directory).is_dir() else []:
            link = no_timeout / tool.name
            if tool.name not in {"timeout", "gtimeout"} and not link.exists() and os.access(tool, os.X_OK):
                link.symlink_to(tool)
    env = {**env, "PATH": str(no_timeout), "HOME": str(work.parent / "caller"),
           "CLAUDE_CONFIG_DIR": str(work.parent / "caller/.claude")}
    stub = work.parent / "gnubin-timeout"
    stub.write_text('#!/bin/sh\necho "$1" > timeout-used\nshift\nexec "$@"\n')
    stub.chmod(0o700)
    launcher = repo / TOOLS / "run.sh"
    original = launcher.read_text()
    homebrew = ["/opt/homebrew/opt/coreutils/libexec/gnubin/timeout",
                "/usr/local/opt/coreutils/libexec/gnubin/timeout"]
    launch = ["bash", str(TOOLS / "run.sh"), str(work), "claude-skill", case]
    try:
        for found in [*homebrew, None]:
            edited = original
            for path in homebrew:
                assert path in original, f"run.sh does not look for Homebrew coreutils at {path}"
                edited = edited.replace(path, str(stub) if path == found else str(work.parent / "absent"))
            launcher.write_text(edited)
            result = subprocess.run(launch, cwd=repo, env=env, text=True, capture_output=True, timeout=30)
            if found:
                assert result.returncode == 0, (found, result.stderr)
                assert (work / "timeout-used").read_text() == "360\n" and marker.exists(), found
                (work / "timeout-used").unlink()
                marker.unlink()
            else:
                assert result.returncode == 2 and "Install timeout" in result.stderr, result.stderr
                assert not marker.exists(), "Promptfoo ran without a timeout"
    finally:
        launcher.write_text(original)


def check_edited_prompt(repo, work, env):
    case = "caller-approved-item"
    marker = add_promptfoo_stub(work)
    env = {**env, "HOME": str(work.parent / "caller"), "CLAUDE_CONFIG_DIR": str(work.parent / "caller/.claude")}
    launch = ["bash", str(TOOLS / "run.sh"), str(work), "claude-skill", case]
    run(repo, *launch, env=env)
    assert marker.exists()
    marker.unlink()

    row = {
        "provider": {"label": "Claude with skill"},
        "testCase": {"description": case},
        "response": {"error": "synthetic startup failure"},
    }
    (work / f"results-{case}-claude-skill.json").write_text(json.dumps({"results": {"results": [row]}}))
    export = [sys.executable, "-I", str(TOOLS / "record.py"), "export", str(work), "--out"]
    run(repo, *export, str(work.parent / "original-draft"), env=env)

    (work / "cases" / case / "prompt.md").write_text("Changed after preparation.\n")
    changed_draft = work.parent / "changed-draft"
    attempts = [subprocess.run(command, cwd=repo, env=env, text=True, capture_output=True, timeout=10)
                for command in (launch, [*export, str(changed_draft)])]
    assert all(p.returncode != 0 and "case-set digest" in p.stderr.lower() for p in attempts), [
        (p.args, p.returncode, p.stderr) for p in attempts
    ]
    assert not marker.exists(), "Promptfoo ran with changed inputs"
    assert not changed_draft.exists(), "Export stamped a changed prompt with the original digest"


def mutation_checks(repo):
    # Give the preparer a real, disposable Git revision to archive.
    shutil.copytree(ROOT / TOOLS, repo / TOOLS)
    for file in ["package.json", "package-lock.json"]:
        (repo / "evals").mkdir(exist_ok=True)
        shutil.copy2(ROOT / "evals" / file, repo / "evals" / file)
    for name in SUITES:
        shutil.copytree(ROOT / "skills" / name, repo / "skills" / name)
        shutil.copytree(ROOT / "evals" / name, repo / "evals" / name,
                        ignore=shutil.ignore_patterns("node_modules"))
    run(repo, "git", "init", "-q")
    run(repo, "git", "add", "skills")
    run(repo, "git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", "commit", "-qm", "Synthetic skill revision")
    check = ["node", str(TOOLS / "check-fixtures.mjs")]
    run(repo, *check)

    mutations = [
        ("promptfooconfig.cjs", "autoMemoryEnabled: false", "autoMemoryEnabled: true"),
        ("promptfooconfig.cjs", "CLAUDE_CODE_DISABLE_AUTO_MEMORY: '1'", "unused: '1'"),
        ("promptfooconfig.cjs", "...readTools, 'Write'", "...readTools, 'Bash', 'Write'"),
        ("promptfooconfig.cjs", "'Glob', 'Grep'", "'NotebookEdit', 'Grep'"),
        ("promptfooconfig.cjs", "timeoutMs: 300000", "timeoutMs: 0"),
        ("promptfooconfig.cjs", "apiKeyRequired: false", "apiKeyRequired: true"),
        ("promptfooconfig.cjs", "permission_mode: 'dontAsk'", "permission_mode: 'default'"),
        ("checks.mjs", "allowed.includes(call.name)", "true"),
        ("prepare.sh", "npm ci", "npm install"),
        ("run.sh", 'run_home="$work/home"', 'run_home="$HOME"'),
        ("run.sh", 'claude_home="$work/claude-home"', 'claude_home="$HOME/.claude"'),
    ]
    cases = [(TOOLS / file, old, new, "managing-obsidian-tasks") for file, old, new in mutations]
    chief = "personal-chief-of-staff"
    cases.extend([
        (TOOLS / "prepare.sh", 'cp -R "$work/skills/$name" "$target/"', 'cp -R "$work/skills/$suite" "$target/"', chief),
        (Path("evals") / chief / "cases/daily-review-playbooks/prompt.md", "\nTemplates/Playbook.md\n", "\n", chief),
        (Path("evals") / chief / "cases/next-and-think-playbooks/prompt.md", "## Scope", "## What This Is", chief),
        (Path("evals/managing-issues/suite-checks.mjs"), "Verification[- ]effort", "Verification effort", "managing-issues"),
        (Path("evals/repo-captain/fixture.py"), "Files: app/views/invoice-line.tsx", "Files: app/views/plan-name.tsx", "repo-captain"),
        (Path("evals/active-learning/fixture.py"), 'if case == "failing-card":', 'if case == "unknown":', "active-learning"),
    ])
    for relative, old, new, suite in cases:
        target = repo / relative
        original = target.read_text()
        assert old in original, f"Mutation anchor missing in {relative}: {old}"
        target.write_text(original.replace(old, new, 1))
        run(repo, *check, suite, ok=False)
        target.write_text(original)
    # The optional workspace path also works for a suite with no fixture builder.
    static = repo / "evals/managing-obsidian-tasks/cases/caller-approved-item/workspace"
    static.mkdir()
    (static / ".sample").write_bytes(b"before approval")
    tools_bin = repo.parent / "fake-bin"
    tools_bin.mkdir()
    npm = tools_bin / "npm"
    npm.write_text("#!/bin/sh\nexit 0\n")
    npm.chmod(0o700)
    env = {**os.environ, "TMPDIR": str(repo.parent), "PATH": str(tools_bin) + ":" + os.environ["PATH"]}
    target = Path(run(repo, "bash", str(TOOLS / "prepare.sh"), "managing-obsidian-tasks",
                      run(repo, "git", "rev-parse", "HEAD"), env=env))
    for arm in ["claude-skill", "claude-baseline"]:
        assert (target / "workspaces/caller-approved-item" / arm / ".sample").read_bytes() == b"before approval"
    check_timeout_fallback(repo, target, env)
    check_edited_prompt(repo, target, env)
    (static / ".claude").mkdir()
    run(repo, "bash", str(TOOLS / "prepare.sh"), "managing-obsidian-tasks", ok=False, env=env)

    (repo / "evals/package-lock.json").unlink()
    run(repo, *check, SUITES[0], ok=False)


def prepare_failures(repo, temp):
    env = {**os.environ, "TMPDIR": str(temp)}
    prepare = ["bash", str(TOOLS / "prepare.sh")]
    for name in ["../active-learning", ".", "foo/bar", "_invalid", "unknown"]:
        run(repo, *prepare, name, ok=False, env=env)
    run(repo, *prepare, SUITES[0], "missing-revision", ok=False, env=env)
    run(repo, *prepare, SUITES[0], ok=False, env={**env, "TMPDIR": str(repo)})
    # A failed install cleans up the run; only our disposable npm exists on this path first.
    stub = temp / "npm"
    stub.write_text("#!/bin/sh\nexit 9\n")
    stub.chmod(0o700)
    env["PATH"] = str(temp) + ":" + env["PATH"]
    run(repo, *prepare, SUITES[0], ok=False, env=env)
    assert list(temp.iterdir()) == [stub]


def main():
    with tempfile.TemporaryDirectory() as scratch:
        discovery_failures(Path(scratch))
    discover_suites(ROOT / "evals")
    for suite in SUITES:
        source = ROOT / "evals" / suite
        assert (source / "cases").is_dir(), f"Missing required suite {suite}"
        digest = run(ROOT, sys.executable, "-I", str(TOOLS / "record.py"), "hash", str(source))
        assert digest in (source / "README.md").read_text(), f"Stale case-set digest for {suite}"
    print(run(ROOT, "node", str(TOOLS / "check-fixtures.mjs")), flush=True)
    print(run(ROOT, sys.executable, "-I", "tests/evals/fixtures/check-record.py"), flush=True)
    with tempfile.TemporaryDirectory() as scratch:
        temp = Path(scratch)
        repo = temp / "repo"
        repo.mkdir()
        failure_dir = temp / "failed-installs"
        failure_dir.mkdir()
        prepare_failures(ROOT, failure_dir)
        mutation_checks(repo)
    print("Shared harness and suite regression mutations rejected")


if __name__ == "__main__":
    main()
