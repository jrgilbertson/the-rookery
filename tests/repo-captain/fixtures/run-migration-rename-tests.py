#!/usr/bin/env python3
"""Exercise repo-captain's shipped migration-rename.py offline.

Each case builds a throwaway Git repository in a temporary directory, with a
default branch published as `origin/HEAD`, then commits a reviewed head and a
current head and runs the shipped script against them. Git runs with no
system or global configuration, nothing reaches the network or a model, and
every repository is deleted afterwards.
"""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
SCRIPT = REPO_ROOT / "skills" / "repo-captain" / "scripts" / "migration-rename.py"
MIGRATIONS = "db/migrations"
OLD = f"{MIGRATIONS}/0042_add_tax_id.sql"
NEW = f"{MIGRATIONS}/0043_add_tax_id.sql"
SQL = "alter table invoices add column tax_id text;\n"
COMPANION = "tests/migrate_test.js"
SETTINGS = "app/settings.txt"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
FAILURES: list[str] = []


def git_env() -> dict:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
    return env


def check(condition: bool, message: str) -> None:
    if not condition:
        FAILURES.append(message)


def settings(**changed: str) -> str:
    lines = {f"line{n}": f"line{n}" for n in range(1, 11)}
    lines.update(changed)
    return "".join(value + "\n" for value in lines.values())


class Repo:
    """A disposable repository whose default branch starts at a base commit."""

    def __init__(self) -> None:
        self.path = Path(tempfile.mkdtemp(prefix="migration-rename-"))
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.base = self.commit(
            "HEAD",
            {
                f"{MIGRATIONS}/0041_init.sql": "create table invoices (id int);\n",
                SETTINGS: settings(),
                COMPANION: 'migrateUp("0041");\n',
                "README.md": "readme\n",
                "scripts/run.sh": "echo run\n",
            },
        )
        self.publish(self.base)

    def git(self, *args: str) -> str:
        done = subprocess.run(
            ["git", *args], cwd=self.path, capture_output=True, text=True, env=git_env(), stdin=subprocess.DEVNULL, timeout=30, check=False
        )
        if done.returncode:
            raise RuntimeError(f"git {args}: {done.stderr.strip()}")
        return done.stdout.strip()

    def commit(self, start: str, files: dict, executable: tuple = ()) -> str:
        """Commit on top of start: a str writes the file, None deletes it, bytes writes them raw."""
        if start != "HEAD":
            self.git("checkout", "-q", "--force", "--detach", start)
        for name, content in files.items():
            target = self.path / name
            if content is None:
                target.unlink()
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                target.write_bytes(content)
            else:
                target.write_text(content, encoding="utf-8")
        for name in executable:
            (self.path / name).chmod(0o755)
        self.git("add", "-A")
        for name in executable:
            self.git("update-index", "--chmod=+x", "--", name)
        self.git("commit", "-q", "--allow-empty", "-m", "fixture")
        return self.git("rev-parse", "HEAD")

    def publish(self, sha: str) -> None:
        self.git("update-ref", "refs/remotes/origin/main", sha)
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")

    def run(self, reviewed: str, current: str, *extra: str, migrations: str = MIGRATIONS) -> tuple[int, dict]:
        done = subprocess.run(
            [sys.executable, str(SCRIPT), "check", "--migrations", migrations, reviewed, current, *extra],
            cwd=self.path,
            capture_output=True,
            text=True,
            env=git_env(),
            stdin=subprocess.DEVNULL,
            timeout=60,
            check=False,
        )
        lines = done.stdout.splitlines()
        try:
            out = json.loads(lines[0]) if len(lines) == 1 else {"unparsed": done.stdout, "stderr": done.stderr}
        except ValueError:
            out = {"unparsed": done.stdout, "stderr": done.stderr}
        return done.returncode, out

    def close(self) -> None:
        shutil.rmtree(self.path, ignore_errors=True)


CASES: list = []


def case(function):
    """Register one named case, run later in its own repository."""

    def wrapper() -> None:
        repo = Repo()
        try:
            function(repo)
        except Exception as error:  # a broken fixture is a failure, not a crash
            FAILURES.append(f"{function.__name__}: fixture error: {error}")
        finally:
            repo.close()

    wrapper.__name__ = function.__name__
    CASES.append(wrapper)
    return wrapper


def renames(out: dict) -> list:
    return [(item.get("old"), item.get("new")) for item in out.get("renamed", [])] if isinstance(out, dict) else []


@case
def only_the_migration_path_changed(repo: Repo) -> None:
    reviewed = repo.commit(repo.base, {OLD: SQL})
    current = repo.commit(repo.base, {NEW: SQL})
    code, out = repo.run(reviewed, current)
    check(code == 0 and renames(out) == [(OLD, NEW)], f"a pure migration rename should pass and name both paths: {code} {out}")


@case
def companion_swaps_only_the_version(repo: Repo) -> None:
    reviewed = repo.commit(repo.base, {OLD: SQL, COMPANION: 'migrateUp("0041");\nmigrateUp("0042");\n'})
    current = repo.commit(repo.base, {NEW: SQL, COMPANION: 'migrateUp("0041");\nmigrateUp("0043");\n'})
    code, out = repo.run(reviewed, current)
    check(code == 0 and renames(out) == [(OLD, NEW)], f"a companion edit that only swaps the version should pass: {code} {out}")
    reviewed = repo.commit(repo.base, {OLD: SQL, COMPANION: 'migrateUp("0041");\nload("0042_add_tax_id.sql");\n'})
    current = repo.commit(repo.base, {NEW: SQL, COMPANION: 'migrateUp("0041");\nload("0043_add_tax_id.sql");\n'})
    code, out = repo.run(reviewed, current)
    check(code == 0, f"a companion reference to the renamed file's own name should pass: {code} {out}")


@case
def companion_changes_more_than_the_version(repo: Repo) -> None:
    reviewed = repo.commit(repo.base, {OLD: SQL, COMPANION: 'migrateUp("0041");\nmigrateUp("0042");\n'})
    current = repo.commit(repo.base, {NEW: SQL, COMPANION: 'migrateUp("0041");\nmigrateUp("0043", { force: true });\n'})
    code, out = repo.run(reviewed, current)
    check(code == 3 and COMPANION in out.get("reason", ""), f"a companion edit beyond the version must refuse: {code} {out}")
    current = repo.commit(repo.base, {NEW: SQL, COMPANION: 'migrateUp("0040");\nmigrateUp("0043");\n'})
    code, out = repo.run(reviewed, current)
    check(code == 3, f"a changed removed or unrelated added line must refuse: {code} {out}")


@case
def identical_move_outside_the_migration_directory(repo: Repo) -> None:
    workflow = "on: push\njobs: {}\n"
    reviewed = repo.commit(repo.base, {f"{MIGRATIONS}/0042_deploy.yml": workflow})
    current = repo.commit(repo.base, {".github/workflows/0043_deploy.yml": workflow})
    code, out = repo.run(reviewed, current)
    check(code == 3, f"moving a file out of the migration directory must refuse: {code} {out}")
    reviewed = repo.commit(repo.base, {"ops/0042_deploy.yml": workflow})
    current = repo.commit(repo.base, {"ops/0043_deploy.yml": workflow})
    code, out = repo.run(reviewed, current)
    check(code == 3, f"a versioned rename outside the migration directory must refuse: {code} {out}")
    reviewed = repo.commit(repo.base, {OLD: SQL})
    current = repo.commit(repo.base, {f"{MIGRATIONS}/0043_drop_everything.sql": SQL})
    code, out = repo.run(reviewed, current)
    check(code == 3, f"a rename that changes more than the version must refuse: {code} {out}")
    current = repo.commit(repo.base, {f"{MIGRATIONS}/archive/0043_add_tax_id.sql": SQL})
    code, out = repo.run(reviewed, current)
    check(code == 3, f"a rename into another directory must refuse: {code} {out}")


@case
def file_mode_change_with_identical_content(repo: Repo) -> None:
    reviewed = repo.commit(repo.base, {OLD: SQL, "scripts/run.sh": "echo run, pr\n"})
    current = repo.commit(repo.base, {OLD: SQL, "scripts/run.sh": "echo run, pr\n"}, executable=("scripts/run.sh",))
    code, out = repo.run(reviewed, current)
    check(code == 3 and "scripts/run.sh" in out.get("reason", ""), f"a mode change on a PR file must refuse: {code} {out}")
    reviewed = repo.commit(repo.base, {OLD: SQL})
    current = repo.commit(repo.base, {NEW: SQL}, executable=(NEW,))
    code, out = repo.run(reviewed, current)
    check(code == 3, f"a renamed migration that gains the executable bit must refuse: {code} {out}")


@case
def default_branch_edit_rebases_cleanly(repo: Repo) -> None:
    reviewed = repo.commit(repo.base, {OLD: SQL, SETTINGS: settings(line2="line2 pr")})
    main = repo.commit(repo.base, {SETTINGS: settings(line9="line9 main")})
    repo.publish(main)
    current = repo.commit(main, {OLD: SQL, SETTINGS: settings(line2="line2 pr", line9="line9 main")})
    code, out = repo.run(reviewed, current)
    check(code == 0 and renames(out) == [], f"a clean rebase over unrelated default-branch lines should pass: {code} {out}")


@case
def same_added_line_moved_elsewhere(repo: Repo) -> None:
    reviewed = repo.commit(repo.base, {OLD: SQL, SETTINGS: settings(line2="line2\nguard")})
    current = repo.commit(repo.base, {NEW: SQL, SETTINGS: settings(line8="line8\nguard")})
    code, out = repo.run(reviewed, current)
    check(code == 3 and SETTINGS in out.get("reason", ""), f"the same added line in a new place must refuse: {code} {out}")


@case
def default_branch_and_pull_request_edit_the_same_line(repo: Repo) -> None:
    reviewed = repo.commit(repo.base, {OLD: SQL, SETTINGS: settings(line5="line5 pr")})
    main = repo.commit(repo.base, {SETTINGS: settings(line5="line5 main")})
    repo.publish(main)
    current = repo.commit(main, {NEW: SQL, SETTINGS: settings(line5="line5 main\nline5 pr")})
    code, out = repo.run(reviewed, current)
    check(code == 3 and SETTINGS in out.get("reason", ""), f"a hand-resolved conflict on the same line must refuse: {code} {out}")
    reviewed = repo.commit(repo.base, {SETTINGS: settings(line5="line5 pr")})
    merged = subprocess.run(  # exit 1 reports the conflict this case needs
        ["git", "merge-tree", "--write-tree", f"--merge-base={repo.base}", main, reviewed],
        cwd=repo.path, capture_output=True, text=True, env=git_env(), stdin=subprocess.DEVNULL, timeout=30, check=False,
    )
    tree = merged.stdout.split("\n")[0]
    current = repo.commit(main, {SETTINGS: repo.git("cat-file", "blob", f"{tree}:{SETTINGS}") + "\n"})
    code, out = repo.run(reviewed, current)
    check(code == 3 and SETTINGS in out.get("reason", ""), f"a head that commits git's conflict markers verbatim must refuse: {code} {out}")


@case
def current_head_drops_a_default_branch_edit(repo: Repo) -> None:
    reviewed = repo.commit(repo.base, {OLD: SQL, SETTINGS: settings(line2="line2 pr")})
    main = repo.commit(repo.base, {SETTINGS: settings(line9="line9 main")})
    repo.publish(main)
    current = repo.commit(main, {OLD: SQL, SETTINGS: settings(line2="line2 pr")})
    check(
        repo.git("show", f"{current}:{SETTINGS}") == repo.git("show", f"{reviewed}:{SETTINGS}"),
        "fixture: the dropped edit should leave the reviewed head's file",
    )
    code, out = repo.run(reviewed, current)
    check(code == 3 and SETTINGS in out.get("reason", ""), f"reverting a default-branch edit must refuse: {code} {out}")


@case
def one_byte_change_to_the_renamed_sql(repo: Repo) -> None:
    reviewed = repo.commit(repo.base, {OLD: SQL})
    current = repo.commit(repo.base, {NEW: SQL.replace("text", "test")})
    code, out = repo.run(reviewed, current)
    reason = out.get("reason", "")
    check(code == 3 and "content" in reason and NEW in reason, f"a changed migration body must refuse and say so: {code} {out}")
    reviewed = repo.commit(repo.base, {OLD: SQL + "-- 0042\n"})
    current = repo.commit(repo.base, {NEW: SQL + "-- 0043\n"})
    code, out = repo.run(reviewed, current)
    check(code == 3, f"the renamed migration's own body must stay byte-identical: {code} {out}")


@case
def deleting_a_different_migration(repo: Repo) -> None:
    first, second = f"{MIGRATIONS}/0001_add_index.sql", f"{MIGRATIONS}/0002_add_index.sql"
    base = repo.commit(repo.base, {first: SQL, second: SQL})
    repo.publish(base)
    reviewed = repo.commit(base, {first: None})
    current = repo.commit(base, {second: None})
    code, out = repo.run(reviewed, current)
    check(code == 3 and first in out.get("reason", ""), f"deleting a different migration is not a rename and must refuse: {code} {out}")


@case
def companion_left_on_the_old_version(repo: Repo) -> None:
    companion = 'migrateUp("0041");\nmigrateUp("0042");\n'
    reviewed = repo.commit(repo.base, {OLD: SQL, COMPANION: companion})
    current = repo.commit(repo.base, {NEW: SQL, COMPANION: companion})
    code, out = repo.run(reviewed, current)
    check(code == 3 and COMPANION in out.get("reason", ""), f"a companion still on the old version must refuse: {code} {out}")


@case
def companion_with_a_form_feed_line(repo: Repo) -> None:
    reviewed = repo.commit(repo.base, {OLD: SQL, COMPANION: 'migrateUp("0041");\n// \f section\nmigrateUp("0042");\n'})
    current = repo.commit(repo.base, {NEW: SQL, COMPANION: 'migrateUp("0041");\n// \f section\nmigrateUp("0043");\n'})
    code, out = repo.run(reviewed, current)
    check(code == 0, f"git counts only newlines, so a form feed must not shift the swapped line: {code} {out}")
    current = repo.commit(repo.base, {NEW: SQL, COMPANION: 'migrateUp("0041");\n// \f section\nmigrateUp("0042");\n'})
    code, out = repo.run(reviewed, current)
    check(code == 3, f"a companion left on the old version past a form feed must refuse: {code} {out}")


@case
def inter_hunk_context_in_git_config(repo: Repo) -> None:
    repo.git("config", "diff.interHunkContext", "10")
    base = repo.commit(repo.base, {COMPANION: 'migrateUp("0041");\nlegacy("0042");\n'})
    repo.publish(base)
    reviewed = repo.commit(base, {OLD: SQL, COMPANION: 'migrateUp("0041");\nup("0042");\nlegacy("0042");\ndown("0042");\n'})
    current = repo.commit(base, {NEW: SQL, COMPANION: 'migrateUp("0041");\nup("0043");\nlegacy("0042");\ndown("0043");\n'})
    code, out = repo.run(reviewed, current)
    check(code == 0, f"an unchanged line between two edits must keep its version under any diff config: {code} {out}")
    current = repo.commit(base, {NEW: SQL, COMPANION: 'migrateUp("0041");\nup("0043");\nlegacy("0043");\ndown("0043");\n'})
    code, out = repo.run(reviewed, current)
    check(code == 3, f"swapping an unchanged default-branch line must refuse under any diff config: {code} {out}")


@case
def literal_marker_lines_in_a_file(repo: Repo) -> None:
    block = "\n".join([*(mark * 40 for mark in "<|="), "line2 pr", ">" * 40])
    reviewed = repo.commit(repo.base, {OLD: SQL, SETTINGS: settings(line2=block)})
    current = repo.commit(repo.base, {NEW: SQL, SETTINGS: settings(line2="line2 pr")})
    code, out = repo.run(reviewed, current)
    check(code == 3 and SETTINGS in out.get("reason", ""), f"dropping lines that look like merge markers must refuse: {code} {out}")


@case
def another_migration_swaps_the_version(repo: Repo) -> None:
    other = f"{MIGRATIONS}/0044_record_version.sql"
    reviewed = repo.commit(repo.base, {OLD: SQL, other: "insert into migration_audit values ('0042');\n"})
    current = repo.commit(repo.base, {NEW: SQL, other: "insert into migration_audit values ('0043');\n"})
    code, out = repo.run(reviewed, current)
    check(code == 3 and other in out.get("reason", ""), f"a version swap inside another migration's SQL must refuse: {code} {out}")


@case
def rename_plus_an_unrelated_edit(repo: Repo) -> None:
    reviewed = repo.commit(repo.base, {OLD: SQL})
    current = repo.commit(repo.base, {NEW: SQL, "README.md": "readme, edited\n"})
    code, out = repo.run(reviewed, current)
    check(code == 3 and "README.md" in out.get("reason", ""), f"an extra edit to an unrelated file must refuse: {code} {out}")
    reviewed = repo.commit(repo.base, {OLD: SQL, "assets/logo.bin": b"\x00\x01\x02logo"})
    current = repo.commit(repo.base, {NEW: SQL, "assets/logo.bin": b"\x00\x01\x03logo"})
    code, out = repo.run(reviewed, current)
    check(code == 3 and "assets/logo.bin" in out.get("reason", ""), f"a changed binary file must refuse: {code} {out}")


@case
def rebased_onto_newer_default_branch(repo: Repo) -> None:
    reviewed = repo.commit(repo.base, {OLD: SQL, SETTINGS: settings(line2="line2 pr"), COMPANION: 'migrateUp("0041");\nmigrateUp("0042");\n'})
    main = repo.commit(
        repo.base,
        {
            f"{MIGRATIONS}/0042_add_currency.sql": "alter table invoices add column currency text;\n",
            "README.md": "readme, newer\n",
        },
    )
    repo.publish(main)
    current = repo.commit(main, {NEW: SQL, SETTINGS: settings(line2="line2 pr"), COMPANION: 'migrateUp("0041");\nmigrateUp("0043");\n'})
    code, out = repo.run(reviewed, current)
    check(code == 0 and renames(out) == [(OLD, NEW)], f"a rebase onto a newer default branch with only the rename should pass: {code} {out}")


@case
def default_branch_appends_at_the_same_spot(repo: Repo) -> None:
    reviewed = repo.commit(repo.base, {OLD: SQL, COMPANION: 'migrateUp("0041");\nmigrateUp("0042_add_tax_id");\n'})
    main = repo.commit(
        repo.base,
        {
            f"{MIGRATIONS}/0042_add_currency.sql": "alter table invoices add column currency text;\n",
            COMPANION: 'migrateUp("0041");\nmigrateUp("0042_add_currency");\n',
        },
    )
    repo.publish(main)
    current = repo.commit(
        main, {NEW: SQL, COMPANION: 'migrateUp("0041");\nmigrateUp("0042_add_currency");\nmigrateUp("0043_add_tax_id");\n'}
    )
    code, out = repo.run(reviewed, current)
    check(code == 3 and COMPANION in out.get("reason", ""), f"appends that conflict with the default branch must refuse, not be merged by hand: {code} {out}")
    repo.commit(main, {".gitattributes": "* merge=union\n"})
    code, out = repo.run(reviewed, current)
    check(code == 3 and COMPANION in out.get("reason", ""), f"a union merge attribute in the checkout must not resolve the conflict: {code} {out}")
    repo.git("config", "merge.default", "keep-current")
    repo.git("config", "merge.keep-current.driver", "true")
    dropped = repo.commit(main, {NEW: SQL})
    code, out = repo.run(reviewed, dropped)
    check(code == 3 and COMPANION in out.get("reason", ""), f"a default merge driver in the clone's config must not resolve the conflict: {code} {out}")
    repo.git("config", "--unset", "merge.default")
    (repo.path / ".git" / "info").mkdir(exist_ok=True)
    (repo.path / ".git" / "info" / "attributes").write_text(f"{COMPANION} merge=union\n", encoding="utf-8")
    code, out = repo.run(reviewed, current)
    check(code == 3 and COMPANION in out.get("reason", ""), f"a merge attribute in the clone's info/attributes must not resolve the conflict: {code} {out}")
    (repo.path / ".git" / "info" / "attributes").unlink()
    main = repo.commit(repo.base, {COMPANION: 'migrateUp("0041");\nmigrateUp("0042");\n'})
    repo.publish(main)
    reviewed = repo.commit(repo.base, {OLD: SQL, COMPANION: 'migrateUp("0041");\nmigrateUp("0042");\n'})
    current = repo.commit(main, {NEW: SQL, COMPANION: 'migrateUp("0041");\nmigrateUp("0042");\nmigrateUp("0043");\n'})
    code, out = repo.run(reviewed, current)
    check(code == 3 and COMPANION in out.get("reason", ""), f"a line the current head adds beyond the replayed change must refuse: {code} {out}")


@case
def changed_submodule_pointer(repo: Repo) -> None:
    first = repo.git("commit-tree", EMPTY_TREE, "-m", "first")
    second = repo.git("commit-tree", EMPTY_TREE, "-m", "second")
    gitmodules = '[submodule "lib"]\n\tpath = vendor/lib\n\turl = ./lib\n\tignore = all\n'
    (repo.path / "vendor/lib").mkdir(parents=True)  # an unpopulated submodule keeps its gitlink through add -A
    repo.git("update-index", "--add", "--cacheinfo", f"160000,{first},vendor/lib")
    base = repo.commit("HEAD", {".gitmodules": gitmodules})
    repo.publish(base)
    repo.git("config", "diff.ignoreSubmodules", "all")
    reviewed = repo.commit(base, {OLD: SQL})
    current = repo.commit(base, {NEW: SQL})
    code, out = repo.run(reviewed, current)
    check(code == 0 and renames(out) == [(OLD, NEW)], f"a rename beside an unchanged submodule should pass: {code} {out}")
    repo.git("update-index", "--cacheinfo", f"160000,{second},vendor/lib")
    current = repo.commit("HEAD", {})
    code, out = repo.run(reviewed, current)
    check(code == 3 and "vendor/lib" in out.get("reason", ""), f"a changed submodule pointer must refuse under any submodule config: {code} {out}")


@case
def version_that_reads_as_an_ordinary_number(repo: Repo) -> None:
    old, new = f"{MIGRATIONS}/5_add_col.sql", f"{MIGRATIONS}/6_add_col.sql"
    reviewed = repo.commit(repo.base, {old: SQL, SETTINGS: settings(line3="retry_limit = 5")})
    current = repo.commit(repo.base, {new: SQL, SETTINGS: settings(line3="retry_limit = 6")})
    code, out = repo.run(reviewed, current)
    check(code == 3 and old in out.get("reason", ""), f"an unpadded short version must refuse rather than swap ordinary numbers: {code} {out}")
    old, new = f"{MIGRATIONS}/20261201090000_add_col.sql", f"{MIGRATIONS}/20261208090000_add_col.sql"
    reviewed = repo.commit(repo.base, {old: SQL, COMPANION: 'migrateUp("0041");\nmigrateUp("20261201090000");\n'})
    current = repo.commit(repo.base, {new: SQL, COMPANION: 'migrateUp("0041");\nmigrateUp("20261208090000");\n'})
    code, out = repo.run(reviewed, current)
    check(code == 0 and renames(out) == [(old, new)], f"a timestamp version rename should pass: {code} {out}")
    reviewed = repo.commit(repo.base, {f"{MIGRATIONS}/0043_add_col.sql": SQL})
    current = repo.commit(repo.base, {f"{MIGRATIONS}/0042_add_col.sql": SQL})
    code, out = repo.run(reviewed, current)
    check(code == 3, f"a rename to an earlier version must refuse: {code} {out}")


@case
def renaming_a_default_branch_migration(repo: Repo) -> None:
    reviewed = repo.commit(repo.base, {OLD: SQL})
    current = repo.commit(repo.base, {OLD: SQL, f"{MIGRATIONS}/0041_init.sql": None, f"{MIGRATIONS}/0044_init.sql": "create table invoices (id int);\n"})
    code, out = repo.run(reviewed, current)
    check(code == 3, f"renaming a migration the pull request did not add must refuse: {code} {out}")


@case
def identical_heads(repo: Repo) -> None:
    head = repo.commit(repo.base, {OLD: SQL, "README.md": "readme, pr\n"})
    code, out = repo.run(head, head)
    check(code == 0 and out.get("renamed") == [], f"identical heads should pass with no renames: {code} {out}")


@case
def unreadable_heads_and_default_branch(repo: Repo) -> None:
    head = repo.commit(repo.base, {OLD: SQL})
    code, out = repo.run(head, "f" * 40)
    check(code == 1 and "reason" in out, f"a missing current head must exit 1: {code} {out}")
    code, out = repo.run("e" * 40, head)
    check(code == 1 and "reason" in out, f"a missing reviewed head must exit 1: {code} {out}")
    code, out = repo.run(head, head[:12])
    check(code == 2, f"an abbreviated head must be refused: {code} {out}")
    for root in ("", ".", "db/.."):
        code, out = repo.run(head, head, migrations=root)
        check(code == 2, f"the repository root as migration directory {root!r} must be refused: {code} {out}")
    orphan = repo.git("commit-tree", EMPTY_TREE, "-m", "orphan")
    code, out = repo.run(head, orphan)
    check(code == 1 and "reason" in out, f"a head with no merge base must exit 1: {code} {out}")
    repo.git("symbolic-ref", "--delete", "refs/remotes/origin/HEAD")
    code, out = repo.run(head, head)
    check(code == 1 and "reason" in out, f"no origin/HEAD and no --default-branch must exit 1: {code} {out}")
    code, out = repo.run(head, head, "--default-branch", "refs/heads/nope")
    check(code == 1 and "reason" in out, f"an unreadable --default-branch must exit 1: {code} {out}")
    code, out = repo.run(head, head, "--default-branch=--output=pwned")
    check(code == 2 and not (repo.path / "pwned").exists(), f"an option-like --default-branch must be refused: {code} {out}")
    main = repo.commit(repo.base, {f"{MIGRATIONS}/0042_add_currency.sql": "select 1;\n"})
    repo.git("update-ref", "refs/remotes/origin/main", main)
    reviewed = repo.commit(repo.base, {OLD: SQL})
    current = repo.commit(main, {NEW: SQL})
    code, out = repo.run(reviewed, current, "--default-branch", "origin/main")
    check(code == 0 and renames(out) == [(OLD, NEW)], f"--default-branch should stand in for origin/HEAD: {code} {out}")
    repo.publish(main)
    repo.git("update-ref", "refs/remotes/origin/main", repo.base)
    code, out = repo.run(reviewed, current, "--default-branch", main)
    check(code == 3, f"origin/HEAD should win over --default-branch when it exists: {code} {out}")


@case
def shell_text_in_paths_is_data(repo: Repo) -> None:
    migrations = "db/my migrations $(touch pwned)"
    companion = "docs/$(touch pwned) `touch pwned` notes.txt"
    old, new = f"{migrations}/0042_add tax.sql", f"{migrations}/0043_add tax.sql"
    reviewed = repo.commit(repo.base, {old: SQL, companion: "run 0042\n"})
    current = repo.commit(repo.base, {new: SQL, companion: "run 0043\n"})
    code, out = repo.run(reviewed, current, migrations=migrations)
    check(code == 0 and renames(out) == [(old, new)], f"paths with spaces and shell text should be data: {code} {out}")
    current = repo.commit(repo.base, {new: SQL, companion: "run 0043 $(touch pwned)\n"})
    code, out = repo.run(reviewed, current, migrations=migrations)
    check(code == 3 and companion in out.get("reason", ""), f"a refusal should name the shell-text path as data: {code} {out}")
    check(not any(repo.path.rglob("pwned")), "shell text in a path or line ran as a command")


@case
def version_matches_only_as_a_whole_token(repo: Repo) -> None:
    reviewed_lines = ["limit = 10042", "count_0042 = 1", "tag = v0042x", "ref = 0042_add_currency", "n = 00420"]
    for line in reviewed_lines:
        changed = line.replace("0042", "0043")
        reviewed = repo.commit(repo.base, {OLD: SQL, SETTINGS: settings(line3=line)})
        current = repo.commit(repo.base, {NEW: SQL, SETTINGS: settings(line3=changed)})
        code, out = repo.run(reviewed, current)
        check(code == 3, f"{line!r} -> {changed!r} embeds the version in a longer token and must refuse: {code} {out}")
    reviewed = repo.commit(repo.base, {OLD: SQL, SETTINGS: settings(line3="up(0042); down(0042)")})
    current = repo.commit(repo.base, {NEW: SQL, SETTINGS: settings(line3="up(0043); down(0042)")})
    code, out = repo.run(reviewed, current)
    check(code == 3, f"a line that swaps only some occurrences must refuse: {code} {out}")
    current = repo.commit(repo.base, {NEW: SQL, SETTINGS: settings(line3="up(0043); down(0043)")})
    code, out = repo.run(reviewed, current)
    check(code == 0, f"a line that swaps every whole-token occurrence should pass: {code} {out}")


def test_source() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    check(os.access(SCRIPT, os.X_OK), "migration-rename.py is not executable")
    check(source.startswith("#!/usr/bin/env python3\n"), "migration-rename.py lacks the python3 shebang")
    tree = ast.parse(source)
    imports = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    imports |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    allowed = {"__future__", "argparse", "difflib", "json", "os", "posixpath", "re", "subprocess", "sys"}
    check(imports <= allowed, f"migration-rename.py imports outside its stdlib allowlist: {sorted(imports - allowed)}")
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    runs = [n for n in calls if getattr(n.func, "attr", "") == "run"]
    check(len(runs) == 1, f"migration-rename.py should call subprocess.run in one place, found {len(runs)}")
    shells = [k for n in calls for k in n.keywords if k.arg == "shell"]
    check(not shells, "migration-rename.py must not pass shell= to subprocess")
    check("os.system" not in source and "popen" not in source.lower(), "migration-rename.py must not use a shell runner")



def main() -> int:
    if not SCRIPT.exists():
        print(f"migration-rename: missing {SCRIPT.relative_to(REPO_ROOT)}", file=sys.stderr)
        return 1
    for run_case in CASES:
        run_case()
    test_source()
    for failure in FAILURES:
        print(f"FAIL: {failure}", file=sys.stderr)
    if FAILURES:
        return 1
    print("migration-rename: all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
