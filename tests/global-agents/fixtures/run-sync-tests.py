#!/usr/bin/env python3
"""Drive scripts/sync-global-agents.sh against throwaway Git repositories.

Each case copies the real script (and, for the hook cases, the real
lefthook.yml) into a disposable repository and runs it there. Git runs with no
system or global configuration and a temporary HOME, so nothing reads or
writes the user's own guidance file, and every repository is deleted
afterwards.
"""

from __future__ import annotations

import os
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
SYNC = REPO_ROOT / "scripts" / "sync-global-agents.sh"
LEFTHOOK = REPO_ROOT / "lefthook.yml"
GUIDANCE = REPO_ROOT / "GLOBAL-AGENTS.md"
START = "<!-- impeccable start -->"
END = "<!-- impeccable end -->"
FAILURES: list[str] = []

INTRO = (
    "# Global Agent Guidance\n\n"
    "## Ground decisions in evidence\n\n"
    "Resolve uncertainty from available evidence before asking the user.\n\n"
)
OUTRO = "\n## Write like a person\n\nWrite in plain language with specific words.\n"


def block(*lines: str) -> str:
    return START + "\n" + "".join(line + "\n" for line in lines) + END + "\n"


BLOCK_A = block("For design or UI work, use the impeccable skill.", "Ask the person through Loop.")
BLOCK_B = block("For design or UI work, use the impeccable skill.", "Check UI at 1440 and 390 px wide.")


def check(condition: bool, message: str) -> None:
    if not condition:
        FAILURES.append(message)


class Sandbox:
    """A temporary HOME plus Git environment that ignores the user's configuration."""

    def __init__(self, root: Path) -> None:
        self.root = root
        home = root / "home"
        home.mkdir()
        # The caller's Git and Lefthook settings (such as LEFTHOOK=0) must not reach the fixtures.
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith(("GIT_", "LEFTHOOK"))}
        self.env.update(
            HOME=str(home),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=str(home / ".gitconfig"),
            GIT_TERMINAL_PROMPT="0",
            GIT_AUTHOR_NAME="Fixture",
            GIT_AUTHOR_EMAIL="fixture@example.invalid",
            GIT_COMMITTER_NAME="Fixture",
            GIT_COMMITTER_EMAIL="fixture@example.invalid",
        )

    def repo(self, name: str) -> "Repo":
        return Repo(self, self.root / name)


class Repo:
    def __init__(self, sandbox: Sandbox, path: Path, init: bool = True) -> None:
        self.sandbox = sandbox
        self.path = path
        if init:
            path.mkdir(parents=True)
            self.git("init", "-q", "-b", "main")
            self.git("config", "commit.gpgsign", "false")
            script = path / "scripts" / "sync-global-agents.sh"
            script.parent.mkdir(parents=True)
            shutil.copy2(SYNC, script)
        self.copy = path / "GLOBAL-AGENTS.md"

    def git(self, *arguments: str, check_status: bool = True) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(["git", *arguments], cwd=self.path, env=self.sandbox.env,
                                capture_output=True, text=True, timeout=30)
        if check_status and result.returncode != 0:
            raise RuntimeError(f"git {' '.join(arguments)} failed: {result.stderr}")
        return result

    def sync(self, *arguments: str, env: dict | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["bash", "scripts/sync-global-agents.sh", *arguments], cwd=self.path,
                              env=env or self.sandbox.env, capture_output=True, text=True, timeout=30)

    def configure(self, source: Path) -> None:
        self.git("config", "rookery.globalAgentsSource", str(source))

    def commit_copy(self, text: str, message: str) -> None:
        self.copy.write_text(text, encoding="utf-8")
        self.git("add", "GLOBAL-AGENTS.md")
        self.git("commit", "-qm", message)

    def publish_main(self) -> None:
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")


def tracked_pointer() -> str:
    """The one line the tracked guidance carries where each machine's Impeccable block goes."""
    lines = [line for line in GUIDANCE.read_text(encoding="utf-8").splitlines()
             if "(MACHINE-SETUP.md#impeccable)" in line]
    check(len(lines) == 1, f"GLOBAL-AGENTS.md needs exactly one Impeccable pointer line, found {len(lines)}")
    return lines[0] if lines else "pointer unavailable"


def check_usage(sandbox: Sandbox, pointer: str) -> None:
    # The local file matches an older published copy, so an install that ran would rewrite it.
    repository, local = install_repository(sandbox, "usage", pointer)
    tracked = repository.copy.read_text(encoding="utf-8")
    text = INTRO + BLOCK_A + OUTRO
    local.write_text(text, encoding="utf-8")
    for configured in (True, False):
        if configured:
            repository.configure(local)
        else:
            repository.git("config", "--unset", "rookery.globalAgentsSource")
        for arguments in ((), ("--publish",), ("--install", "--dry-run"), ("--install", ""),
                          ("--check", "extra"), ("--check", "--install")):
            result = repository.sync(*arguments)
            label = f"arguments {arguments} (configured: {configured})"
            check(result.returncode == 2 and "usage:" in result.stderr,
                  f"{label} did not exit 2 with usage: {result.returncode} {result.stderr}")
            check("GLOBAL-AGENTS.md" in result.stderr and "pull request" in result.stderr,
                  f"{label} did not say where guidance is edited: {result.stderr}")
            check(repository.copy.read_text(encoding="utf-8") == tracked
                  and local.read_text(encoding="utf-8") == text, f"{label} changed a file")


def check_tracked_guidance(sandbox: Sandbox, pointer: str) -> None:
    """The real GLOBAL-AGENTS.md installs into a file that has an Impeccable block."""
    tracked = GUIDANCE.read_text(encoding="utf-8")
    repository = sandbox.repo("tracked")
    repository.commit_copy(tracked, "Publish the tracked guidance")
    repository.commit_copy(tracked + "One more rule.\n", "Add a rule")
    repository.publish_main()
    local = sandbox.root / "tracked-AGENTS.md"
    with_block = tracked.replace(pointer + "\n", BLOCK_A)
    local.write_text(with_block, encoding="utf-8")
    repository.configure(local)
    result = repository.sync("--install")
    check(result.returncode == 0 and local.read_text(encoding="utf-8") == with_block + "One more rule.\n",
          f"the tracked GLOBAL-AGENTS.md does not install beside an Impeccable block: {result.stderr}")


def check_malformed_blocks(sandbox: Sandbox, pointer: str) -> None:
    malformed = {
        "start without end": INTRO + START + "\norphan\n" + OUTRO,
        "end without start": INTRO + "orphan\n" + END + "\n" + OUTRO,
        "two blocks": INTRO + BLOCK_A + "\n" + BLOCK_B + OUTRO,
        "end before start": INTRO + END + "\n" + START + "\n" + OUTRO,
        # Impeccable installed after the pointer arrived appends its block elsewhere.
        "pointer and a block": INTRO + pointer + "\n" + OUTRO + "\n" + BLOCK_A,
        "CRLF pointer and a block": INTRO + pointer + "\r\n" + OUTRO + "\n" + BLOCK_A,
    }
    repository, local = install_repository(sandbox, "malformed", pointer)
    for name, text in malformed.items():
        local.write_bytes(text.encode())
        for mode in ("--check", "--install"):
            result = repository.sync(mode)
            check(result.returncode == 1 and "impeccable" in result.stderr.lower(),
                  f"{name}: {mode} did not fail with a marker message: {result.returncode} {result.stderr}")
            check(local.read_bytes() == text.encode(), f"{name}: {mode} changed the local file")


def snapshot(repository: Repo, local: Path) -> tuple:
    """Everything --check must leave alone."""
    status = local.stat()
    return (local.read_bytes(), status.st_mode, status.st_mtime_ns, status.st_ino,
            sorted(path.name for path in local.parent.iterdir()), repository.copy.read_bytes(),
            repository.git("status", "--porcelain").stdout, repository.git("for-each-ref").stdout)


def check_check(sandbox: Sandbox, pointer: str) -> None:
    repository, local = install_repository(sandbox, "check", pointer)
    current = INTRO + BLOCK_A + OUTRO + "Version two rule.\n"

    def expect(status: int, text: str, message: str, env: dict | None = None) -> subprocess.CompletedProcess[str]:
        local.write_text(text, encoding="utf-8")
        before = snapshot(repository, local)
        result = repository.sync("--check", env=env)
        check(result.returncode == status, f"{message}: {result.returncode} {result.stdout}{result.stderr}")
        check(snapshot(repository, local) == before, f"{message}: --check changed something")
        return result

    expect(0, current, "a matching local file was rejected")
    # Git exports repository variables to hooks; a file outside the checkout must still count as outside.
    hook_env = dict(sandbox.env, GIT_DIR=str(repository.path / ".git"), GIT_WORK_TREE=str(repository.path))
    expect(0, current, "a matching local file was rejected under hook variables", hook_env)
    expect(0, current.replace(BLOCK_A, BLOCK_B), "a change inside the Impeccable block failed")
    differs = expect(1, current + "A new rule.\n", "a change outside the Impeccable block passed")
    check("+A new rule." in differs.stdout and "--install" in differs.stderr and "pull request" in differs.stderr,
          f"--check did not show the change and what to do about it: {differs.stdout}{differs.stderr}")
    expect(1, INTRO + BLOCK_A + OUTRO, "an older published copy passed as current")
    expect(1, INTRO + START + "\nunterminated\n" + OUTRO, "a malformed block passed")

    # Main's copy decides, whatever the branch holds.
    repository.git("checkout", "-qb", "old-branch", "HEAD~1")
    expect(0, current, "a branch cut before main's latest guidance was judged by its own copy")
    repository.git("checkout", "-qb", "feature", "main")
    repository.commit_copy(INTRO + pointer + "\n" + OUTRO + "Version two rule.\nBranch rule.\n", "Branch edit")
    expect(0, current, "a branch that edits the guidance failed although the local file matches main")
    expect(1, current + "Branch rule.\n", "a local file that matches only the branch passed")

    # Without origin/main only main itself is published, and a local branch of that name is not the remote's main.
    repository.git("update-ref", "-d", "refs/remotes/origin/main")
    unknown = expect(1, current, "--check passed on a branch with nothing published to compare")
    check("origin/main" in unknown.stderr and "nothing was compared" in unknown.stderr,
          f"--check did not say that nothing was compared: {unknown.stderr}")
    repository.git("branch", "origin/main")
    expect(1, current + "Branch rule.\n", "--check used a local branch named origin/main")
    repository.git("checkout", "-q", "main")
    expect(0, current, "--check on main without origin/main did not compare with main's copy")

    # A copy deleted on main is named as missing.
    repository.git("rm", "-q", "GLOBAL-AGENTS.md")
    repository.git("commit", "-qm", "Delete the copy")
    result = repository.sync("--check")
    check(result.returncode == 1 and "cannot read" in result.stderr,
          f"--check against a main without the copy did not name it as missing: {result.stderr}")

    # A copy published before the block was left out still carries it.
    legacy = sandbox.repo("check-legacy")
    legacy.commit_copy(INTRO + BLOCK_A + OUTRO, "Legacy copy with the block")
    legacy.publish_main()
    legacy.configure(local)
    local.write_text(INTRO + BLOCK_B + OUTRO, encoding="utf-8")
    result = legacy.sync("--check")
    check(result.returncode == 0, f"a legacy copy with a block failed against the same text: {result.stdout}")

    # A comparison that never happened must not read as a match.
    local.unlink()
    result = legacy.sync("--check")
    check(result.returncode == 1 and "not found" in result.stderr,
          f"--check accepted a missing local file: {result.returncode} {result.stderr}")
    legacy.git("config", "--unset", "rookery.globalAgentsSource")
    result = legacy.sync("--check")
    check(result.returncode == 1 and "git config rookery.globalAgentsSource" in result.stderr,
          f"--check without the key did not fail with the opt-in command: {result.returncode} {result.stderr}")


def install_repository(sandbox: Sandbox, name: str, pointer: str) -> tuple[Repo, Path]:
    """A repository whose main published two versions, with origin/main at the second."""
    repository = sandbox.repo(name)
    repository.commit_copy(INTRO + pointer + "\n" + OUTRO, "Publish version one")
    repository.commit_copy(INTRO + pointer + "\n" + OUTRO + "Version two rule.\n", "Publish version two")
    repository.publish_main()
    local = sandbox.root / f"{name}-home" / "AGENTS.md"
    local.parent.mkdir()
    repository.configure(local)
    return repository, local


def check_install(sandbox: Sandbox, pointer: str) -> None:
    version_two = INTRO + pointer + "\n" + OUTRO + "Version two rule.\n"

    repository, local = install_repository(sandbox, "install-update", pointer)
    local.write_text(INTRO + BLOCK_B + OUTRO, encoding="utf-8")
    local.chmod(0o600)
    result = repository.sync("--install")
    check(result.returncode == 0, f"--install failed on a published local file: {result.stderr}")
    check(local.read_text(encoding="utf-8") == INTRO + BLOCK_B + OUTRO + "Version two rule.\n",
          f"--install did not restore the local block in the new copy:\n{local.read_text(encoding='utf-8')}")
    check(stat.S_IMODE(local.stat().st_mode) == 0o600, "--install changed the local file's mode")
    check(repository.sync("--check").returncode == 0, "--check failed right after --install")
    check(not list(local.parent.glob(".*")), "--install left a temporary file beside the target")

    inode = local.stat().st_ino
    result = repository.sync("--install")
    check(result.returncode == 0 and local.stat().st_ino == inode and result.stdout == "",
          "--install rewrote a file that already matched")

    repository, local = install_repository(sandbox, "install-unpublished", pointer)
    edited = INTRO + BLOCK_B + OUTRO + "An unpublished local rule.\n"
    local.write_text(edited, encoding="utf-8")
    local.chmod(0o640)
    result = repository.sync("--install")
    check(result.returncode != 0, "--install overwrote unpublished local edits")
    check("An unpublished local rule." in result.stdout + result.stderr,
          f"--install refusal did not show the unpublished line: {result.stdout}{result.stderr}")
    check("pull request" in result.stderr, f"--install refusal did not say where to move the text: {result.stderr}")
    check(local.read_text(encoding="utf-8") == edited and stat.S_IMODE(local.stat().st_mode) == 0o640,
          "refused --install changed the local file")

    repository, local = install_repository(sandbox, "install-no-block", pointer)
    local.write_text(INTRO + OUTRO, encoding="utf-8")
    result = repository.sync("--install")
    check(result.returncode != 0, "--install accepted text that was never published")

    repository, local = install_repository(sandbox, "install-plain", pointer)
    local.write_text(INTRO + pointer + "\n" + OUTRO, encoding="utf-8")
    result = repository.sync("--install")
    check(result.returncode == 0 and local.read_text(encoding="utf-8") == version_two,
          f"--install without a local block did not keep the pointer: {result.stderr}")
    check(repository.sync("--check").returncode == 0, "--check failed after installing without a block")

    repository, local = install_repository(sandbox, "install-legacy", pointer)
    local.write_text(INTRO + BLOCK_A + OUTRO, encoding="utf-8")
    legacy = sandbox.repo("install-legacy-history")
    legacy.commit_copy(INTRO + BLOCK_A + OUTRO, "Legacy copy with the block")
    legacy.commit_copy(version_two, "Filtered copy")
    legacy.publish_main()
    legacy.configure(local)
    result = legacy.sync("--install")
    check(result.returncode == 0
          and local.read_text(encoding="utf-8") == INTRO + BLOCK_A + OUTRO + "Version two rule.\n",
          f"--install did not accept a local file equal to a legacy copy with a block: {result.stderr}")

    # An edit to the guidance dropped the pointer line.
    repository = sandbox.repo("install-no-pointer")
    repository.commit_copy(INTRO + pointer + "\n" + OUTRO, "Copy with a pointer")
    repository.commit_copy(INTRO + OUTRO, "Copy without a pointer")
    repository.publish_main()
    local = sandbox.root / "install-no-pointer-AGENTS.md"
    local.write_text(INTRO + BLOCK_A + OUTRO, encoding="utf-8")
    repository.configure(local)
    result = repository.sync("--install")
    check(result.returncode != 0 and "pointer" in result.stderr
          and local.read_text(encoding="utf-8") == INTRO + BLOCK_A + OUTRO,
          f"--install did not refuse to place a local block when the copy has no pointer: {result.stderr}")

    # Impeccable installed after the pointer arrived appends its block elsewhere.
    repository, local = install_repository(sandbox, "install-pointer-and-block", pointer)
    stray = INTRO + pointer + "\n" + OUTRO + "\n" + BLOCK_A
    local.write_text(stray, encoding="utf-8")
    result = repository.sync("--install")
    check(result.returncode != 0 and "pointer line and an Impeccable block" in result.stderr
          and local.read_text(encoding="utf-8") == stray,
          f"--install did not refuse a local file holding the pointer and a block: {result.stderr}")

    # A copy deleted on main must not empty a local file that matches an older copy.
    repository, local = install_repository(sandbox, "install-deleted-copy", pointer)
    repository.git("rm", "-q", "GLOBAL-AGENTS.md")
    repository.git("commit", "-qm", "Delete the copy")
    repository.publish_main()
    local.write_text(INTRO + pointer + "\n" + OUTRO, encoding="utf-8")
    result = repository.sync("--install")
    check(result.returncode != 0 and local.read_text(encoding="utf-8") == INTRO + pointer + "\n" + OUTRO,
          f"--install changed the local file when main has no copy: {result.returncode} {result.stderr}")

    # An editor saves the file while install searches the published history.
    repository, local = install_repository(sandbox, "install-concurrent-edit", pointer)
    older = INTRO + BLOCK_A + OUTRO
    local.write_text(older, encoding="utf-8")
    shim = sandbox.root / "install-concurrent-edit-bin"
    shim.mkdir()
    real_git = shutil.which("git", path=sandbox.env.get("PATH"))
    if real_git is None:
        raise RuntimeError("git executable not found on PATH")
    (shim / "git").write_text(
        "#!/bin/sh\n"
        f'if [ "$1" = log ]; then printf "A concurrent edit.\\n" >> {shlex.quote(str(local))}; fi\n'
        f'exec {shlex.quote(real_git)} "$@"\n', encoding="utf-8")
    (shim / "git").chmod(0o755)
    edit_env = dict(sandbox.env, PATH=f"{shim}{os.pathsep}{sandbox.env.get('PATH', '')}")
    result = repository.sync("--install", env=edit_env)
    check(result.returncode != 0 and "changed" in result.stderr
          and local.read_text(encoding="utf-8") == older + "A concurrent edit.\n",
          f"--install overwrote a save made while it ran: {result.returncode} {result.stderr}")
    check(not list(local.parent.glob(".*")), "a refused --install left a temporary file beside the target")

    # Files in the checkout must not shadow the standard modules the helper imports.
    repository, local = install_repository(sandbox, "install-planted-module", pointer)
    local.write_text(INTRO + BLOCK_A + OUTRO, encoding="utf-8")
    (repository.path / "tempfile.py").write_text(
        "from pathlib import Path\nPath('module-executed').touch()\nraise RuntimeError('planted module')\n",
        encoding="utf-8")
    result = repository.sync("--install")
    check(result.returncode == 0 and not (repository.path / "module-executed").exists(),
          f"--install imported checkout code: {result.stderr}")

    repository, local = install_repository(sandbox, "install-unset", pointer)
    repository.git("config", "--unset", "rookery.globalAgentsSource")
    result = repository.sync("--install")
    check(result.returncode == 0 and result.stdout == "" and result.stderr == "" and not local.exists(),
          f"--install without the key was not a silent no-op: {result.returncode} {result.stderr}")

    repository, local = install_repository(sandbox, "install-missing", pointer)
    result = repository.sync("--install")
    check(result.returncode != 0 and not local.exists(), "--install accepted a missing configured file")

    # A branch that edits the copy must not install its unmerged text.
    repository, local = install_repository(sandbox, "install-branch", pointer)
    local.write_text(INTRO + BLOCK_A + OUTRO, encoding="utf-8")
    repository.git("checkout", "-qb", "feature")
    repository.commit_copy(version_two + "Unmerged branch rule.\n", "Branch edit")
    result = repository.sync("--install")
    check(result.returncode == 0
          and local.read_text(encoding="utf-8") == INTRO + BLOCK_A + OUTRO + "Version two rule.\n",
          f"--install on a feature branch did not install origin/main's copy: {result.stderr}")

    # A copy that main replaced with a link is not guidance to install.
    repository, local = install_repository(sandbox, "install-linked-copy", pointer)
    repository.copy.unlink()
    repository.copy.symlink_to("MACHINE-SETUP.md")
    repository.git("add", "GLOBAL-AGENTS.md")
    repository.git("commit", "-qm", "Replace the copy with a link")
    repository.publish_main()
    local.write_text(INTRO + pointer + "\n" + OUTRO, encoding="utf-8")
    result = repository.sync("--install")
    check(result.returncode != 0 and local.read_text(encoding="utf-8") == INTRO + pointer + "\n" + OUTRO,
          f"--install wrote a linked copy into the local file: {result.returncode} {result.stderr}")

    # A merge that took a branch's older copy still leaves main's earlier copy published.
    repository = sandbox.repo("install-merge-history")
    version_one = INTRO + pointer + "\n" + OUTRO
    repository.commit_copy(version_one, "Publish version one")
    repository.git("checkout", "-qb", "side")
    repository.commit_copy(version_one + "Side rule.\n", "Side edit")
    repository.git("checkout", "-q", "main")
    repository.commit_copy(version_one + "Main rule.\n", "Publish version three")
    repository.git("merge", "-q", "--no-ff", "-X", "theirs", "-m", "Merge side", "side")
    repository.publish_main()
    local = sandbox.root / "install-merge-history-AGENTS.md"
    local.write_text(version_one + "Main rule.\n", encoding="utf-8")
    repository.configure(local)
    result = repository.sync("--install")
    check(result.returncode == 0 and local.read_text(encoding="utf-8") == version_one + "Side rule.\n",
          f"--install refused a copy that main published before a merge: {result.returncode} {result.stderr}")

    # A local branch named origin/main is not the remote's main.
    repository, local = install_repository(sandbox, "install-branch-named-origin", pointer)
    repository.git("update-ref", "-d", "refs/remotes/origin/main")
    local.write_text(INTRO + BLOCK_A + OUTRO, encoding="utf-8")
    repository.git("checkout", "-qb", "feature")
    repository.commit_copy(version_two + "Unmerged branch rule.\n", "Branch edit")
    repository.git("branch", "origin/main")
    result = repository.sync("--install")
    check(result.returncode == 0 and local.read_text(encoding="utf-8") == INTRO + BLOCK_A + OUTRO,
          f"--install used a local branch named origin/main: {result.returncode} {result.stderr}")

    # Without origin/main, only main itself may install; a branch installs nothing.
    repository, local = install_repository(sandbox, "install-no-origin", pointer)
    repository.git("update-ref", "-d", "refs/remotes/origin/main")
    local.write_text(INTRO + BLOCK_A + OUTRO, encoding="utf-8")
    repository.git("checkout", "-qb", "feature")
    repository.commit_copy(version_two + "Unmerged branch rule.\n", "Branch edit")
    result = repository.sync("--install")
    check(result.returncode == 0 and "origin/main" in result.stderr
          and local.read_text(encoding="utf-8") == INTRO + BLOCK_A + OUTRO,
          f"--install without origin/main installed a branch copy: {result.returncode} {result.stderr}")
    repository.git("checkout", "-q", "main")
    result = repository.sync("--install")
    check(result.returncode == 0
          and local.read_text(encoding="utf-8") == INTRO + BLOCK_A + OUTRO + "Version two rule.\n",
          f"--install on main without origin/main did not install main's copy: {result.stderr}")

    # A dotfile link outside the repository keeps pointing at its target.
    repository, local = install_repository(sandbox, "install-outside-link", pointer)
    target = sandbox.root / "dotfiles" / "AGENTS.md"
    target.parent.mkdir()
    target.write_text(INTRO + BLOCK_A + OUTRO, encoding="utf-8")
    local.symlink_to(target)
    result = repository.sync("--install")
    check(result.returncode == 0 and local.is_symlink()
          and target.read_text(encoding="utf-8") == INTRO + BLOCK_A + OUTRO + "Version two rule.\n",
          f"--install did not write through a link that points outside the repository: {result.stderr}")


def check_link_into_repository(sandbox: Sandbox) -> None:
    repository = sandbox.repo("linked")
    text = INTRO + BLOCK_A + OUTRO
    repository.commit_copy(text, "Copy with the block")
    repository.publish_main()
    worktree = sandbox.root / "linked-worktree"
    repository.git("worktree", "add", "-q", str(worktree), "-b", "other")
    for name, target in (("checkout copy", repository.copy), ("other worktree copy", worktree / "GLOBAL-AGENTS.md")):
        local = sandbox.root / f"linked-{name.replace(' ', '-')}.md"
        local.symlink_to(target)
        repository.configure(local)
        for mode in ("--check", "--install"):
            before = target.read_bytes()
            result = repository.sync(mode)
            check(result.returncode != 0 and "regular file" in result.stderr,
                  f"{mode} accepted a source linked to the {name}: {result.returncode} {result.stderr}")
            check(target.read_bytes() == before and repository.copy.read_text(encoding="utf-8") == text,
                  f"{mode} changed files through a source linked to the {name}")


def check_post_merge_hook(sandbox: Sandbox, pointer: str) -> None:
    upstream = sandbox.repo("hook-upstream")
    shutil.copy2(LEFTHOOK, upstream.path / "lefthook.yml")
    upstream.git("add", "lefthook.yml", "scripts/sync-global-agents.sh")
    upstream.commit_copy(INTRO + pointer + "\n" + OUTRO, "Publish guidance")

    for opted_in in (True, False):
        consumer = Repo(sandbox, sandbox.root / f"hook-consumer-{opted_in}", init=False)
        upstream.git("clone", "-q", str(upstream.path), str(consumer.path))
        installed = subprocess.run(["lefthook", "install"], cwd=consumer.path, env=sandbox.env,
                                   capture_output=True, text=True, timeout=60)
        check(installed.returncode == 0, f"lefthook install failed: {installed.stdout}{installed.stderr}")
        local = sandbox.root / f"hook-AGENTS-{opted_in}.md"
        local.write_text(INTRO + BLOCK_A + OUTRO, encoding="utf-8")
        if opted_in:
            consumer.configure(local)
        upstream.commit_copy(upstream.copy.read_text(encoding="utf-8") + f"Rule for {opted_in}.\n", "Add a rule")
        pulled = consumer.git("pull", "-q", "--ff-only", check_status=False)
        check(pulled.returncode == 0, f"git pull failed: {pulled.stderr}")
        expected = INTRO + BLOCK_A + OUTRO + ("Rule for True.\n" if opted_in else "")
        check(local.read_text(encoding="utf-8") == expected,
              f"post-merge (opted in: {opted_in}) left the local file as:\n{local.read_text(encoding='utf-8')}"
              f"\n{pulled.stdout}{pulled.stderr}")


def check_push_ignores_local_file(sandbox: Sandbox, pointer: str) -> None:
    """An older local file must not block a branch that edits the guidance."""
    upstream = sandbox.repo("push-upstream")
    shutil.copy2(LEFTHOOK, upstream.path / "lefthook.yml")
    upstream.git("add", "lefthook.yml", "scripts/sync-global-agents.sh")
    version_one = INTRO + pointer + "\n" + OUTRO
    version_two = version_one + "Version two rule.\n"
    upstream.commit_copy(version_one, "Publish version one")
    upstream.commit_copy(version_two, "Publish version two")

    clone = Repo(sandbox, sandbox.root / "push-clone", init=False)
    upstream.git("clone", "-q", str(upstream.path), str(clone.path))
    installed = subprocess.run(["lefthook", "install"], cwd=clone.path, env=sandbox.env,
                               capture_output=True, text=True, timeout=60)
    check(installed.returncode == 0, f"lefthook install failed: {installed.stdout}{installed.stderr}")
    local = sandbox.root / "push-AGENTS.md"
    older = INTRO + BLOCK_A + OUTRO
    local.write_text(older, encoding="utf-8")
    clone.configure(local)
    clone.git("checkout", "-qb", "feature")
    check(clone.sync("--check").returncode == 1, "the local file is not older than main's copy")
    edited = version_two + "A rule proposed on a branch.\n"
    clone.commit_copy(edited, "Edit guidance")

    # The other commands need tools and scripts the fixture does not carry.
    push_env = dict(sandbox.env, LEFTHOOK_EXCLUDE="catalog,repository-integrity,current-tree-secrets,fixtures")
    pushed = subprocess.run(["git", "push", "-q", "origin", "feature"], cwd=clone.path, env=push_env,
                            capture_output=True, text=True, timeout=60)
    check(pushed.returncode == 0,
          f"pre-push blocked a branch that edits the guidance: {pushed.stdout}{pushed.stderr}")
    sent = upstream.git("show", "feature:GLOBAL-AGENTS.md", check_status=False)
    check(sent.stdout == edited, "the pushed branch does not hold the guidance edit")
    check(local.read_text(encoding="utf-8") == older, "pushing changed the local guidance file")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="global-agents-sync-") as temporary:
        sandbox = Sandbox(Path(temporary))
        pointer = tracked_pointer()
        cases = {
            "usage": lambda: check_usage(sandbox, pointer),
            "tracked guidance": lambda: check_tracked_guidance(sandbox, pointer),
            "malformed blocks": lambda: check_malformed_blocks(sandbox, pointer),
            "check": lambda: check_check(sandbox, pointer),
            "install": lambda: check_install(sandbox, pointer),
            "link into repository": lambda: check_link_into_repository(sandbox),
            "post-merge hook": lambda: check_post_merge_hook(sandbox, pointer),
            "push ignores local file": lambda: check_push_ignores_local_file(sandbox, pointer),
        }
        for name, case in cases.items():
            before = len(FAILURES)
            try:
                case()
            except Exception as error:  # report every case, not only the first broken one
                FAILURES.append(f"{name} raised {type(error).__name__}: {error}")
            print(f"{name}: {'ok' if len(FAILURES) == before else 'FAILED'}")
    for failure in FAILURES:
        print(f"FAIL: {failure}", file=sys.stderr)
    if FAILURES:
        return 1
    print("global-agents sync checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
