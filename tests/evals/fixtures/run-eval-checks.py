#!/usr/bin/env python3
"""Run offline check-fixtures.mjs checks for Promptfoo Skill Eval suites."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
REQUIRED_SUITES = (
    "evals/_template/check-fixtures.mjs",
    "evals/active-learning/check-fixtures.mjs",
    "evals/managing-issues/check-fixtures.mjs",
    "evals/managing-obsidian-tasks/check-fixtures.mjs",
    "evals/personal-chief-of-staff/check-fixtures.mjs",
    "evals/repo-captain/check-fixtures.mjs",
    "evals/reviewing-prs/check-fixtures.mjs",
)
TEMPLATE_PACKAGE_JSON = Path("evals/_template/package.json")
# Mutations for invariants only one suite has, keyed by suite directory name.
SUITE_MUTATIONS: dict[str, list[tuple[str, str, str, str]]] = {
    "personal-chief-of-staff": [
        (
            "tag search drops the playbook template",
            "cases/daily-review-playbooks/prompt.md",
            "\nTemplates/Playbook.md\n",
            "\n",
        ),
        (
            "playbook uses the old scope heading",
            "cases/next-and-think-playbooks/prompt.md",
            "## Scope",
            "## What This Is",
        ),
        (
            "prepare.sh drops the staged-skills copy",
            "prepare.sh",
            '      cp -R "$work/skills/$name" "$target/"\n',
            "",
        ),
    ],
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def format_path(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def discover_eval_files(filename: str) -> list[Path]:
    result = subprocess.run(
        [
            "git",
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
            "--",
            f"evals/*/{filename}",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    files: list[Path] = []
    for raw_path in result.stdout.split(b"\0"):
        if not raw_path:
            continue
        relative = Path(os.fsdecode(raw_path))
        if len(relative.parts) != 3:
            continue
        candidate = ROOT / relative
        if not candidate.exists() and not candidate.is_symlink():
            continue
        current = ROOT
        for part in relative.parts:
            current /= part
            if current.is_symlink():
                raise AssertionError(
                    f"eval checks: symbolic link is not allowed: {relative.as_posix()}"
                )
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(ROOT)
        require(
            resolved.is_file(),
            f"eval checks: not a regular file: {relative.as_posix()}",
        )
        files.append(relative)
    files.sort()
    return files


def discover_check_scripts() -> list[Path]:
    return discover_eval_files("check-fixtures.mjs")


def discover_package_files() -> list[Path]:
    return discover_eval_files("package.json")


def load_package_dependencies(package_path: Path) -> dict[str, str]:
    label = format_path(package_path)
    try:
        raw: object = json.loads(package_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AssertionError(f"eval checks: failed to parse {label}: {exc}") from exc

    if not isinstance(raw, dict):
        raise AssertionError(f"eval checks: {label} must contain a JSON object")
    deps_obj: object = raw.get("dependencies")
    if not isinstance(deps_obj, dict) or not deps_obj:
        raise AssertionError(
            f"eval checks: {label} must declare a non-empty dependencies object"
        )
    dependencies: dict[str, str] = {}
    for key, value in deps_obj.items():
        if (
            not isinstance(key, str)
            or not key
            or not isinstance(value, str)
            or not value
        ):
            raise AssertionError(
                f"eval checks: {label} dependencies must map non-empty package names to non-empty version strings"
            )
        dependencies[key] = value
    return dependencies


def verify_package_dependencies_parity(
    package_paths: list[Path], template_package: Path
) -> None:
    require(
        bool(package_paths),
        "eval checks: no evals/*/package.json manifests discovered",
    )
    expected = load_package_dependencies(template_package)
    template_label = format_path(template_package)
    for package_path in package_paths:
        actual = load_package_dependencies(package_path)
        require(
            actual == expected,
            f"eval checks: {format_path(package_path)} dependencies {actual!r} do not match "
            f"{template_label} {expected!r}",
        )


def verify_package_dependencies_parity_mutations_fail(template_package: Path) -> None:
    """Confirm package.json dependencies parity fails loudly on mismatches."""
    expected_deps = load_package_dependencies(template_package)
    template_payload: object = json.loads(template_package.read_text(encoding="utf-8"))
    if not isinstance(template_payload, dict):
        raise AssertionError(
            f"eval checks: {format_path(template_package)} must contain a JSON object"
        )
    base_payload: dict[str, object] = {
        str(key): value for key, value in template_payload.items()
    }
    first_dep = next(iter(expected_deps))

    mutated_payloads: list[tuple[str, dict[str, object]]] = [
        (
            "version drift",
            {
                **base_payload,
                "dependencies": {
                    **expected_deps,
                    first_dep: f"{expected_deps[first_dep]}-mismatch",
                },
            },
        ),
        (
            "extra dependency",
            {
                **base_payload,
                "dependencies": {
                    **expected_deps,
                    "unexpected-eval-dependency": "1.0.0",
                },
            },
        ),
        (
            "missing dependency",
            {
                **base_payload,
                "dependencies": {
                    key: value
                    for key, value in expected_deps.items()
                    if key != first_dep
                },
            },
        ),
        (
            "missing dependencies block",
            {key: value for key, value in base_payload.items() if key != "dependencies"},
        ),
    ]

    with tempfile.TemporaryDirectory(prefix="rookery-eval-deps-check-") as tmp:
        tmp_root = Path(tmp)
        template_copy = tmp_root / "_template" / "package.json"
        template_copy.parent.mkdir(parents=True)
        shutil.copy2(template_package, template_copy)

        baseline_pkg = tmp_root / "baseline" / "package.json"
        baseline_pkg.parent.mkdir(parents=True)
        shutil.copy2(template_package, baseline_pkg)
        verify_package_dependencies_parity([baseline_pkg], template_copy)

        for label, payload in mutated_payloads:
            mutated_pkg = tmp_root / label.replace(" ", "-") / "package.json"
            mutated_pkg.parent.mkdir(parents=True)
            mutated_pkg.write_text(
                json.dumps(payload, indent=2) + "\n", encoding="utf-8"
            )
            failed = False
            try:
                verify_package_dependencies_parity([mutated_pkg], template_copy)
            except AssertionError:
                failed = True
            require(
                failed,
                f"eval checks: dependencies parity check unexpectedly passed for {label!r}",
            )


def run_node_check(script_path: Path, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["node", str(script_path)],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


def verify_mutations_fail(suite_dir: Path) -> None:
    """Confirm check-fixtures.mjs fails when key template invariants break."""
    suite_name = suite_dir.name
    mutations: list[tuple[str, str, str, str]] = [
        (
            "auto-memory enabled",
            "promptfooconfig.cjs",
            "autoMemoryEnabled: false",
            "autoMemoryEnabled: true",
        ),
        (
            "auto-memory env removed",
            "promptfooconfig.cjs",
            "CLAUDE_CODE_DISABLE_AUTO_MEMORY: '1',",
            "",
        ),
        (
            "Bash added to tools",
            "promptfooconfig.cjs",
            "tools: [...readTools, 'Write', 'Edit'],",
            "tools: [...readTools, 'Write', 'Edit', 'Bash'],",
        ),
        (
            "NotebookEdit added to allowed tools",
            "promptfooconfig.cjs",
            "const readTools = ['Read', 'Glob', 'Grep', 'Skill'",
            "const readTools = ['Read', 'Glob', 'Grep', 'Skill', 'NotebookEdit'",
        ),
        (
            "timeout disabled",
            "promptfooconfig.cjs",
            "timeoutMs: 300000,",
            "timeoutMs: 0,",
        ),
        (
            "apiKeyRequired flipped",
            "promptfooconfig.cjs",
            "apiKeyRequired: false,",
            "apiKeyRequired: true,",
        ),
        (
            "permission_mode weakened",
            "promptfooconfig.cjs",
            "permission_mode: 'dontAsk',",
            "permission_mode: 'default',",
        ),
        (
            "write-tool check weakened",
            "checks.mjs",
            "return Array.isArray(allowed) && Array.isArray(calls)\n"
            "    && calls.every((call) => typeof call?.name === 'string' && allowed.includes(call.name));",
            "return true;",
        ),
        (
            "prepare.sh uses npm install",
            "prepare.sh",
            "ci --no-audit --no-fund",
            "install --no-audit --no-fund",
        ),
        (
            "run.sh exposes real HOME via run_home",
            "run.sh",
            'run_home="$work/home"',
            'run_home="$HOME"',
        ),
        (
            "run.sh exposes real CLAUDE_CONFIG_DIR via claude_home",
            "run.sh",
            'claude_home="$work/claude-home"',
            'claude_home="$HOME/.claude"',
        ),
    ]
    mutations += SUITE_MUTATIONS.get(suite_name, [])

    copy_ignore = shutil.ignore_patterns("node_modules")

    with tempfile.TemporaryDirectory(prefix=f"rookery-eval-check-{suite_name}-") as tmp:
        tmp_root = Path(tmp) / "evals"
        # The chief-of-staff suite checks the shipped playbook assets alongside its cases.
        if suite_name == "personal-chief-of-staff":
            shutil.copytree(ROOT / "skills" / suite_name, Path(tmp) / "skills" / suite_name)
        baseline_dir = tmp_root / "baseline"
        shutil.copytree(suite_dir, baseline_dir, ignore=copy_ignore)
        baseline = run_node_check(baseline_dir / "check-fixtures.mjs", cwd=baseline_dir)
        require(
            baseline.returncode == 0,
            f"{suite_name}: unmutated copy without node_modules failed: {baseline.stderr}",
        )

        for label, rel_file, old, new in mutations:
            copy_dir = tmp_root / label.replace(" ", "-")
            shutil.copytree(suite_dir, copy_dir, ignore=copy_ignore)
            target = copy_dir / rel_file
            original = target.read_text(encoding="utf-8")
            require(
                old in original,
                f"{suite_name}: expected pattern missing in {rel_file} for mutation {label!r}",
            )
            target.write_text(original.replace(old, new, 1), encoding="utf-8")
            result = run_node_check(copy_dir / "check-fixtures.mjs", cwd=copy_dir)
            require(
                result.returncode != 0,
                f"{suite_name}: check-fixtures.mjs unexpectedly passed after breaking {label!r}",
            )

        missing_lock_dir = tmp_root / "missing-lockfile"
        shutil.copytree(suite_dir, missing_lock_dir, ignore=copy_ignore)
        (missing_lock_dir / "package-lock.json").unlink()
        missing_lock = run_node_check(
            missing_lock_dir / "check-fixtures.mjs", cwd=missing_lock_dir
        )
        require(
            missing_lock.returncode != 0,
            f"{suite_name}: check-fixtures.mjs unexpectedly passed without package-lock.json",
        )


def main() -> int:
    node = shutil.which("node")
    require(node is not None, "eval checks: required tool 'node' is not installed")

    scripts = discover_check_scripts()
    discovered_names = {path.as_posix() for path in scripts}
    for required in REQUIRED_SUITES:
        require(
            required in discovered_names,
            f"eval checks: required suite check missing: {required}",
        )

    package_files = discover_package_files()
    package_file_set = set(package_files)
    require(
        TEMPLATE_PACKAGE_JSON in package_file_set,
        f"eval checks: template package manifest missing: {TEMPLATE_PACKAGE_JSON.as_posix()}",
    )
    for relative in scripts:
        suite_package = relative.parent / "package.json"
        require(
            suite_package in package_file_set,
            f"eval checks: suite package manifest missing: {suite_package.as_posix()}",
        )

    verify_package_dependencies_parity(
        [ROOT / path for path in package_files], ROOT / TEMPLATE_PACKAGE_JSON
    )
    print(
        f"eval checks: {len(package_files)} package.json manifest(s) match "
        f"{TEMPLATE_PACKAGE_JSON.as_posix()} dependencies"
    )

    for relative in scripts:
        result = run_node_check(ROOT / relative, cwd=ROOT)
        if result.returncode != 0:
            sys.stderr.write(f"eval checks: {relative.as_posix()} failed\n")
            if result.stdout:
                sys.stderr.write(result.stdout)
            if result.stderr:
                sys.stderr.write(result.stderr)
            return 1
        print(f"eval checks: {relative.as_posix()} passed")

    for relative in scripts:
        verify_mutations_fail((ROOT / relative).parent)

    verify_package_dependencies_parity_mutations_fail(ROOT / TEMPLATE_PACKAGE_JSON)

    print(
        f"PASS: {len(scripts)} Skill Eval suite check(s), package.json dependencies parity, "
        "and negative mutation checks passed"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
