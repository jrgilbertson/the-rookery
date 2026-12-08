#!/usr/bin/env python3
"""Dependency-free checks for repository text, JSON, and relative links."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from bisect import bisect_left
from itertools import chain
from pathlib import Path
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[2]
TEXT_EXTENSIONS = frozenset(
    {
        ".ambiguous",
        ".empty",
        ".failure",
        ".json",
        ".markdown",
        ".md",
        ".partial",
        ".py",
        ".rb",
        ".sh",
        ".svg",
        ".trace",
        ".txt",
        ".yaml",
        ".yml",
    }
)
TEXT_FILENAMES = frozenset({".gitignore", ".gitleaksignore", "LICENSE"})
TRANSIENT_PATHS = (
    ":(top)plans/**",
    ":(top)docs/plans/**",
    ":(top)docs/brainstorms/**",
    ":(top)docs/ideation/**",
    ":(top)docs/dogfood-reports/**",
    ":(top)docs/reports/**",
    ":(top)docs/pulse-reports/**",
    ":(top)outputs/**",
    ":(top)tmp/**",
)
MARKDOWN_REFERENCE = re.compile(
    r"^\s{0,3}\[(?:[^\]\\]|\\.)+\]:\s*(<[^>]*>|\S+)",
    re.MULTILINE,
)
HOME_PATH = re.compile(
    r"(?<![\w./\\-])(?:(?i:file://(?:localhost)?)?/(?:Users|home)/[\w.@-]+|"
    r"(?i:[A-Z]:[/\\]+Users[/\\]+)[\w.@-]+|~/[\w.@-]+)"
    r"(?:[/\\][^\s<>\"'`|,;:!?()\[\]{}]*)?"
)
# Reviewed portable setup examples, scoped to their owning file and exact path.
# Split the home prefix so the allowlist itself contains no local-path literals.
HOME_PATH_EXAMPLES = {
    "evals/active-learning/records/2026-11-25-opus-5-5-active-learning/single-note-with_skill-round1.json": {"~" + "/.obsidian-cli.sock"},
    "MACHINE-SETUP.md": {
        "~" + "/.agents/skills/impeccable",
        "~" + "/.codex/AGENTS.md",
        "~" + "/.codex/config.toml",
        "~" + "/.claude/CLAUDE.md",
        "~" + "/.claude/plugins/marketplaces/compound-engineering-plugin",
        "~" + "/.gemini/config/AGENTS.md",
        "~" + "/.gemini/config/hooks.json",
        "~" + "/.gemini/config/mcp_config.json",
        "~" + "/.gemini/config/plugins",
        "~" + "/.gemini/config/plugins/compound-engineering",
        "~" + "/.gemini/antigravity/mcp_config.json",
        "~" + "/.grok/AGENTS.md",
        "~" + "/.impeccable/agy-loop-wake/",
        "~" + "/.local",
        "~" + "/.local/bin/impeccable-loop-agy-hook",
        "~" + "/.local/bin/impeccable-mcp-agy",
        "~" + "/.cursor/rules/global-agents.mdc",
    },
    "WORKFLOWS.md": {"~" + "/.codex/AGENTS.md"},
    "scripts/sync-global-agents.sh": {"~" + "/.codex/AGENTS.md"},
    "docs/solutions/best-practices/blind-cross-model-grading-through-native-schema-flags.md": {
        "~" + "/.grok/auth.json",
    },
}
# Reviewed portable examples allowed in every Markdown file directly inside a
# directory, so adding or retiring an automation prompt needs no edit here.
HOME_PATH_DIRECTORY_EXAMPLES = {
    "automations": {"~" + "/.local/state/automation-runs"},
}
LIVE_REPOSITORY_MARKERS = ("AGENTS.md", "CHANGELOG.md", "lefthook.yml")


RULE_HEADING = "## Rank by leverage"
RULE_SOURCE = "PRIORITIZATION.md"
RULE_COPIES = (
    "GLOBAL-AGENTS.md",
    "skills/managing-issues/references/prioritization.md",
)

# Each skill ships its own copy of the review contract, because a package
# cannot read another package's files. The copies must stay byte-identical.
CONTRACT_COPIES = (
    "skills/reviewing-prs/references/review-contract.md",
    "skills/repo-captain/references/review-contract.md",
)


def candidate_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    return [ROOT / path.decode() for path in result.stdout.split(b"\0") if path]


def check_tracked_transient_paths(errors: list[str]) -> None:
    result = subprocess.run(
        ["git", "ls-files", "--cached", "-z", "--", *TRANSIENT_PATHS],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    for raw_path in result.stdout.split(b"\0"):
        if raw_path:
            errors.append(
                f"{raw_path.decode()}: transient working artifact must not be tracked"
            )


# Root compatibility symlink for Compound Engineering's ce-compound, which
# hardcodes CONCEPTS.md. Symbolic links remain forbidden everywhere else.
ALLOWED_ROOT_SYMLINKS = {
    "CONCEPTS.md": "GLOSSARY.md",
}


def allowed_root_symlink(path: Path, relative: Path) -> bool:
    if len(relative.parts) != 1:
        return False
    expected_target = ALLOWED_ROOT_SYMLINKS.get(relative.name)
    if expected_target is None:
        return False
    try:
        if os.readlink(path) != expected_target:
            return False
        target = ROOT / expected_target
        if target.is_symlink():
            return False
        resolved = path.resolve(strict=True)
        resolved.relative_to(ROOT)
        return resolved == target.resolve(strict=True) and resolved.is_file()
    except (FileNotFoundError, OSError, ValueError):
        return False


def safe_regular_file(path: Path, errors: list[str]) -> bool:
    try:
        relative = path.relative_to(ROOT)
    except ValueError:
        errors.append(f"{path!s}: repository path escapes the repository")
        return False
    current = ROOT
    for component in relative.parts:
        current /= component
        if current.is_symlink():
            if current == path and allowed_root_symlink(path, relative):
                return False
            errors.append(f"{relative}: symbolic link is not allowed")
            return False
    try:
        resolved = path.resolve(strict=True)
        resolved.relative_to(ROOT)
    except FileNotFoundError:
        return False
    except (OSError, ValueError):
        errors.append(f"{relative}: resolved path leaves repository or cannot be verified")
        return False
    return resolved.is_file()


def readable_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None


def home_path_directory(relative: str) -> str | None:
    directory, _, name = relative.rpartition("/")
    if name.endswith(".md") and directory in HOME_PATH_DIRECTORY_EXAMPLES:
        return directory
    return None


def check_text(
    path: Path,
    text: str,
    errors: list[str],
    directory_examples_used: dict[str, set[str]],
) -> None:
    relative = path.relative_to(ROOT)
    home_path_examples = HOME_PATH_EXAMPLES.get(relative.as_posix())
    directory = home_path_directory(relative.as_posix())
    matched_examples: set[str] = set()
    if text and not text.endswith("\n"):
        errors.append(f"{relative}: missing final newline")
    for number, line in enumerate(text.splitlines(), start=1):
        if line.endswith((" ", "\t")):
            errors.append(f"{relative}:{number}: trailing whitespace")
        for match in HOME_PATH.finditer(line):
            matched = match.group()
            allowed = False
            if home_path_examples is not None and matched in home_path_examples:
                matched_examples.add(matched)
                allowed = True
            if directory is not None and matched in HOME_PATH_DIRECTORY_EXAMPLES[directory]:
                directory_examples_used.setdefault(directory, set()).add(matched)
                allowed = True
            if not allowed:
                errors.append(f"{relative}:{number}: local home-directory path is not allowed")
    if home_path_examples is not None:
        if not home_path_examples:
            errors.append(f"{relative}: stale HOME_PATH_EXAMPLES entry (no paths listed)")
        for unused in sorted(home_path_examples - matched_examples):
            errors.append(
                f"{relative}: stale HOME_PATH_EXAMPLES entry (unused path): {unused}"
            )


def check_home_path_example_files(
    checked_files: set[str],
    directory_examples_used: dict[str, set[str]],
    errors: list[str],
) -> None:
    live = any((ROOT / marker).is_file() for marker in LIVE_REPOSITORY_MARKERS)
    covered_directories = {home_path_directory(path) for path in checked_files}
    for directory, examples in sorted(HOME_PATH_DIRECTORY_EXAMPLES.items()):
        rule = f"{directory}/*.md"
        if directory not in covered_directories:
            if live:
                errors.append(
                    f"{rule}: stale HOME_PATH_DIRECTORY_EXAMPLES entry (no checked files)"
                )
            continue
        if not examples:
            errors.append(f"{rule}: stale HOME_PATH_DIRECTORY_EXAMPLES entry (no paths listed)")
        for unused in sorted(examples - directory_examples_used.get(directory, set())):
            errors.append(
                f"{rule}: stale HOME_PATH_DIRECTORY_EXAMPLES entry (unused path): {unused}"
            )
    if not live:
        return
    for relative_path in sorted(HOME_PATH_EXAMPLES):
        if relative_path not in checked_files:
            errors.append(
                f"{relative_path}: stale HOME_PATH_EXAMPLES entry (file is missing or unchecked)"
            )


def reject_json_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant: {value}")


def check_json(path: Path, text: str, errors: list[str]) -> None:
    if path.suffix != ".json":
        return
    try:
        # Preserve Python's integer-conversion safety limit while accepting
        # deliberate large-integer parser fixtures as syntactically valid JSON.
        json.loads(
            text,
            parse_int=str,
            parse_constant=reject_json_constant,
        )
    except json.JSONDecodeError as exc:
        errors.append(f"{path.relative_to(ROOT)}:{exc.lineno}:{exc.colno}: {exc.msg}")
    except ValueError as exc:
        errors.append(f"{path.relative_to(ROOT)}: {exc}")


def link_target(raw_target: str) -> str:
    target = raw_target.strip()
    if target.startswith("<") and ">" in target:
        return target[1 : target.index(">")]
    return target.split(maxsplit=1)[0]


def inline_links(text: str):
    """Yield the existing inline-link grammar without rescanning failed suffixes."""
    position = 0
    while True:
        opening = text.find("[", position)
        if opening < 0:
            return
        closing = text.find("]", opening + 1)
        if closing < 0:
            return
        if text[closing + 1 : closing + 2] == "(":
            end = text.find(")", closing + 2)
            if end < 0:
                return
            if end > closing + 2:
                start = opening - 1 if opening > position and text[opening - 1] == "!" else opening
                yield start, text[closing + 2 : end]
                position = end + 1
                continue
        # All opening brackets before this closing bracket share its failed suffix.
        position = closing + 1


# Frozen record READMEs link to three retired suite files at commit 344c7bc.
# Suite indexes link to that snapshot. Bind the exception to both path and
# contents so a new record or any edit to an old one receives full checking.
ARCHIVED_EVAL_RECORDS = {
    "6b7ccc9d7e2537cdd08f7d457938188d2b1160641c7344e745b5752f100305aa",  # active-learning/2026-11-26-promptfoo
    "16f25bf661f763222643e0fd848ec4fe4c1ff43f81bdfd1df8f3738f921ac2a4",  # active-learning/2026-11-28-promptfoo
    "b6082029897592faaa5a142ccafdd8c9fb829ebb1eb1a9992745ec6f5d15cb3d",  # active-learning/2026-11-30-promptfoo
    "23f51d8b17c689f83c861191fc885fb139ab7f6292cf2e26ff07f8aac10bf5be",  # managing-issues/2026-11-28-promptfoo
    "0cb02d2d81efe47e7e254f31b654cb8a71935d29c70b1e2f1c69913845aba6d0",  # managing-obsidian-tasks/2026-11-28-promptfoo
    "448bae6547e9c53d431ffa8b12cc49a8a9c8fe4d6d02bdf1372f88ca8453f7cd",  # personal-chief-of-staff/2026-11-28-promptfoo
    "475343898ba0a782e221e30d13b48661f4e0ddf703333a1c9b9ae447d9fbae8f",  # personal-chief-of-staff/2026-11-29-promptfoo
    "ac1cdded189a5b88fb206fd647bd0a22d5c63ac958e5992ab553bb3b8e02aca4",  # personal-chief-of-staff/2026-11-30-promptfoo
    "872e0cd535ea65df322ccccacffb33f9a9ef184b8bbad30b4585b98db10b5b3d",  # personal-chief-of-staff/2026-11-30-promptfoo-playbook-rules
    "5b5624c109884e98b04cb483de9a82bbf1667546096b5ac170ac6f27668968d5",  # repo-captain/2026-11-28-promptfoo
    "2ffda17dfecf65f36b66451be00f881a9a5fd514632aa8a1a74af28424dc0b35",  # reviewing-prs/2026-11-28-promptfoo
}


def check_links(path: Path, text: str, errors: list[str]) -> None:
    if path.suffix.lower() not in {".md", ".markdown"}:
        return
    relative = path.relative_to(ROOT)
    skill_root = (
        (ROOT / "skills" / relative.parts[1]).resolve()
        if len(relative.parts) >= 3 and relative.parts[0] == "skills"
        else None
    )
    archived_record = relative.match("evals/*/records/*/README.md") and hashlib.sha256(
        relative.as_posix().encode() + b"\0" + text.encode()
    ).hexdigest() in ARCHIVED_EVAL_RECORDS
    newlines = [offset for offset, character in enumerate(text) if character == "\n"]
    for start, raw_target in chain(
        inline_links(text),
        ((match.start(), match.group(1)) for match in MARKDOWN_REFERENCE.finditer(text)),
    ):
        target = link_target(raw_target)
        if not target or target.startswith(("#", "http://", "https://", "mailto:")):
            continue
        target = unquote(target.split("#", 1)[0].split("?", 1)[0])
        if not target or "{" in target:
            continue
        resolved = (
            ROOT / target.lstrip("/") if target.startswith("/") else path.parent / target
        ).resolve()
        try:
            resolved.relative_to(ROOT)
        except ValueError:
            line = bisect_left(newlines, start) + 1
            errors.append(f"{relative}:{line}: relative link leaves repository: {target}")
            continue
        if skill_root is not None and (
            target.startswith("/") or not resolved.is_relative_to(skill_root)
        ):
            line = bisect_left(newlines, start) + 1
            errors.append(
                f"{relative}:{line}: relative link leaves skill package: {target}"
            )
            continue
        if archived_record and target in {"../../prepare.sh", "../../run.sh", "../../checks.mjs"}:
            continue
        if not resolved.exists():
            line = bisect_left(newlines, start) + 1
            errors.append(f"{relative}:{line}: broken relative link: {target}")


def rule_section(text: str) -> str | None:
    lines = text.splitlines()
    if lines.count(RULE_HEADING) != 1:
        return None
    start = lines.index(RULE_HEADING)
    end = next(
        (index for index in range(start + 1, len(lines)) if re.match(r"#{1,2} ", lines[index])),
        len(lines),
    )
    return "\n".join(lines[start:end]).rstrip()


def check_rule_copies(errors: list[str]) -> None:
    source = ROOT / RULE_SOURCE
    copies = [ROOT / copy for copy in RULE_COPIES]
    if not any(path.exists() for path in (source, *copies)):
        return

    def section_of(path: Path) -> str | None:
        relative = path.relative_to(ROOT)
        if path.is_symlink():
            return None  # main() reports the symbolic link itself
        if not path.is_file():
            errors.append(f"{relative}: missing; it must hold the '{RULE_HEADING}' section")
            return None
        text = readable_text(path)
        section = rule_section(text) if text is not None else None
        if section is None:
            errors.append(f"{relative}: expected exactly one '{RULE_HEADING}' section")
        return section

    source_section = section_of(source)
    for copy, path in zip(RULE_COPIES, copies):
        section = section_of(path)
        if source_section is not None and section is not None and section != source_section:
            errors.append(f"{copy}: '{RULE_HEADING}' section differs from {RULE_SOURCE}")


def check_contract_copies(errors: list[str]) -> None:
    paths = [ROOT / copy for copy in CONTRACT_COPIES]
    if not any(path.exists() for path in paths):
        return
    contents: list[bytes | None] = []
    for copy, path in zip(CONTRACT_COPIES, paths):
        if path.is_symlink():
            contents.append(None)  # main() reports the symbolic link itself
        elif not path.is_file():
            errors.append(f"{copy}: missing; it must be a copy of the shared review contract")
            contents.append(None)
        else:
            contents.append(path.read_bytes())
    first = contents[0]
    for copy, content in zip(CONTRACT_COPIES[1:], contents[1:]):
        if first is not None and content is not None and content != first:
            errors.append(f"{copy}: differs from {CONTRACT_COPIES[0]}")


def check_contract_factor_lines(errors: list[str]) -> None:
    source = ROOT / RULE_SOURCE
    if source.is_symlink() or not source.is_file():
        return
    text = readable_text(source)
    section = rule_section(text) if text is not None else None
    if section is None:
        return  # check_rule_copies reports a missing or repeated section
    factors = [line for line in section.splitlines() if line.startswith("- ")]
    for copy in CONTRACT_COPIES:
        path = ROOT / copy
        if path.is_symlink() or not path.is_file():
            continue
        contract = readable_text(path)
        if contract is not None and any(line not in contract.splitlines() for line in factors):
            errors.append(f"{copy}: its factor lines differ from the '{RULE_HEADING}' section of {RULE_SOURCE}")


def main() -> int:
    errors: list[str] = []
    check_tracked_transient_paths(errors)
    check_rule_copies(errors)
    check_contract_copies(errors)
    check_contract_factor_lines(errors)
    checked_files: set[str] = set()
    directory_examples_used: dict[str, set[str]] = {}
    for path in candidate_files():
        if not safe_regular_file(path, errors):
            continue
        text = readable_text(path)
        if text is None:
            if path.suffix.lower() in TEXT_EXTENSIONS or path.name in TEXT_FILENAMES:
                errors.append(f"{path.relative_to(ROOT)}: invalid UTF-8")
            continue
        checked_files.add(path.relative_to(ROOT).as_posix())
        check_text(path, text, errors, directory_examples_used)
        check_json(path, text, errors)
        check_links(path, text, errors)
    check_home_path_example_files(checked_files, directory_examples_used, errors)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("repository: text, JSON, and relative-link checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
