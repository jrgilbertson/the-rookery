#!/usr/bin/env python3
"""Dependency-free checks for repository text, JSON, and relative links."""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import subprocess
import sys
import unicodedata
from bisect import bisect_left
from collections import deque
from collections.abc import Iterator
from itertools import chain, islice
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
MARKDOWN_EXTENSIONS = frozenset({".md", ".markdown"})
BLOCKQUOTE_STEP = re.compile(r" {0,3}>[ \t]?")
CONTAINER_STEP = re.compile(r" {0,3}(?:>[ \t]?|(?:[-+*]|\d{1,9}[.)])[ \t]+)")
LIST_MARKER = re.compile(r"([-+*]|\d{1,9}[.)])(?:[ \t]+|$)")
FENCE_OPEN = re.compile(r" {0,3}(`{3,}|~{3,})(.*)$")
ATX_HEADING = re.compile(r" {0,3}#{1,6}(?:[ \t]+(.*))?$")
REF_LINK_OR_IMAGE = re.compile(r"!?\[([^\[\]]*)\]\[[^\[\]]*\]")
INLINE_HTML_TAG = re.compile(r"</?[A-Za-z][^<>]*>")
HTML_OPEN_TAG = re.compile(r"<([A-Za-z][A-Za-z0-9:-]*)(?=\s|/?>)([^<>]*)>")
HTML_ATTR_TOKEN = re.compile(
    r"""([A-Za-z_:][A-Za-z0-9_.:-]*)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?"""
)
MARKDOWN_REFERENCE = re.compile(
    r"^[ \t]{0,3}\[(?:[^\]\\]|\\.)+\]:\s*(<[^>]*>|\S+)",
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
        "~" + "/.agents/skills/impeccable/scripts/impeccable",
        "~" + "/.codex/AGENTS.md",
        "~" + "/.codex/config.toml",
        "~" + "/.claude/CLAUDE.md",
        "~" + "/.claude/plugins/marketplaces/compound-engineering-plugin",
        "~" + "/.claude/skills/playwright-cli",
        "~" + "/.config/systemd/user",
        "~" + "/.config/systemd/user/impeccable-loop-listen.service",
        "~" + "/.gemini/config/AGENTS.md",
        "~" + "/.gemini/config/plugins",
        "~" + "/.gemini/config/plugins/compound-engineering",
        "~" + "/.grok/AGENTS.md",
        "~" + "/.local",
        "~" + "/.playwright",
        "~" + "/.playwright/cli.config.json",
        "~" + "/.cursor/rules/global-agents.mdc",
    },
    "WORKFLOWS.md": {"~" + "/.codex/AGENTS.md"},
    "scripts/sync-global-agents.sh": {"~" + "/.codex/AGENTS.md"},
    "skills/captain/SKILL.md": {
        "~" + "/.config/herdr-core/templates/captain.md",
        "~" + "/worktrees/",
    },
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

CONTRACT = "skills/repo-captain/references/review-contract.md"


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
    "48de649429f8e51588adf21d3425e19e03d50486adf1a64c4629837e1040d838",  # repo-captain/2026-11-28-promptfoo
}


def blockquote_prefix(line: str) -> tuple[int, int]:
    depth = 0
    pos = 0
    while True:
        match = BLOCKQUOTE_STEP.match(line, pos)
        if match is None:
            return depth, pos
        depth += 1
        pos = match.end()


def container_prefix_end(line: str) -> int:
    pos = 0
    while True:
        match = CONTAINER_STEP.match(line, pos)
        if match is None:
            return pos
        pos = match.end()


def advance_whitespace(text: str, pos: int, col: int) -> tuple[int, int]:
    length = len(text)
    while pos < length:
        ch = text[pos]
        if ch == " ":
            col += 1
        elif ch == "\t":
            col += 4 - (col % 4)
        else:
            break
        pos += 1
    return pos, col


def iter_markdown_content_lines(text: str) -> Iterator[str]:
    lines = text.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        for idx in range(1, len(lines)):
            if lines[idx].strip() in {"---", "..."}:
                start = idx + 1
                break
    fence_char = ""
    fence_len = 0
    fence_bq_depth = 0
    fence_min_indent = 0
    list_indents: list[int] = []
    list_bq_depth = 0
    for line in islice(lines, start, None):
        bq_depth, bq_end = blockquote_prefix(line)
        if fence_char:
            if bq_depth < fence_bq_depth:
                fence_char = ""
                fence_len = 0
                fence_bq_depth = 0
                fence_min_indent = 0
                list_indents.clear()
                list_bq_depth = bq_depth
            else:
                pos, col = advance_whitespace(line, bq_end, 0)
                if pos == len(line):
                    continue
                if col < fence_min_indent:
                    fence_char = ""
                    fence_len = 0
                    fence_bq_depth = 0
                    fence_min_indent = 0
                else:
                    if col - fence_min_indent <= 3:
                        tail = line[pos:].rstrip(" \t")
                        if len(tail) >= fence_len and not tail.strip(fence_char):
                            fence_char = ""
                            fence_len = 0
                            fence_bq_depth = 0
                            fence_min_indent = 0
                    continue
        if bq_depth != list_bq_depth:
            list_indents.clear()
            list_bq_depth = bq_depth
        pos, col = advance_whitespace(line, bq_end, 0)
        if pos == len(line):
            yield line
            continue
        while list_indents and col < list_indents[-1]:
            list_indents.pop()
        base_col = list_indents[-1] if list_indents else 0
        while col - base_col <= 3:
            marker_match = LIST_MARKER.match(line, pos)
            if marker_match is None:
                break
            marker_text_end = marker_match.end(1)
            marker_col = col + (marker_text_end - pos)
            after_pos, after_col = advance_whitespace(line, marker_text_end, marker_col)
            spaces_width = after_col - marker_col
            if after_pos == len(line) or spaces_width > 4:
                new_indent = marker_col + 1
            else:
                new_indent = after_col
            list_indents.append(new_indent)
            base_col = new_indent
            pos = after_pos
            col = after_col
        if col - base_col <= 3:
            fence_match = FENCE_OPEN.match(line, pos)
            if fence_match is not None:
                marker, info = fence_match.group(1), fence_match.group(2)
                if marker[0] == "~" or "`" not in info:
                    fence_char = marker[0]
                    fence_len = len(marker)
                    fence_bq_depth = bq_depth
                    fence_min_indent = base_col
                    continue
        yield line


def iter_code_span_ranges(text: str) -> Iterator[tuple[int, int, int]]:
    runs: list[tuple[int, int]] = []
    by_length: dict[int, deque[int]] = {}
    index = 0
    length = len(text)
    while index < length:
        if text[index] == "`":
            end = index + 1
            while end < length and text[end] == "`":
                end += 1
            run_len = end - index
            run_idx = len(runs)
            runs.append((index, run_len))
            by_length.setdefault(run_len, deque()).append(run_idx)
            index = end
        else:
            index += 1
    run_pos = 0
    while run_pos < len(runs):
        start, run_len = runs[run_pos]
        backslashes = 0
        pos = start - 1
        while pos >= 0 and text[pos] == "\\":
            backslashes += 1
            pos -= 1
        if backslashes % 2 == 1:
            if run_len == 1:
                run_pos += 1
                continue
            start += 1
            run_len -= 1
        queue = by_length.get(run_len)
        if queue is None:
            run_pos += 1
            continue
        while queue and queue[0] <= run_pos:
            queue.popleft()
        if not queue:
            run_pos += 1
            continue
        close_idx = queue.popleft()
        close_start, _ = runs[close_idx]
        yield start, close_start, run_len
        run_pos = close_idx + 1


def extract_code_spans(text: str) -> tuple[str, list[str]]:
    sanitized = text.replace("\x00", "")
    if "`" not in sanitized:
        return sanitized, []
    pieces: list[str] = []
    spans: list[str] = []
    cursor = 0
    for start, close_start, run_len in iter_code_span_ranges(sanitized):
        pieces.append(sanitized[cursor:start])
        inner = sanitized[start + run_len : close_start]
        if (
            len(inner) >= 2
            and inner.startswith(" ")
            and inner.endswith(" ")
            and inner.strip(" ")
        ):
            inner = inner[1:-1]
        pieces.append(f"\x00{len(spans)}\x00")
        spans.append(inner)
        cursor = close_start + run_len
    pieces.append(sanitized[cursor:])
    return "".join(pieces), spans


def mask_inline_code_spans(text: str) -> str:
    if "`" not in text:
        return text
    masked_lines: list[str] = []
    for line in text.splitlines(keepends=True):
        if "`" not in line:
            masked_lines.append(line)
            continue
        container_end = container_prefix_end(line)
        fence_match = FENCE_OPEN.match(line.rstrip("\r\n"), container_end)
        if fence_match is not None and (
            fence_match.group(1)[0] == "~" or "`" not in fence_match.group(2)
        ):
            masked_lines.append(line)
            continue
        pieces: list[str] = []
        cursor = 0
        for start, close_start, run_len in iter_code_span_ranges(line):
            end = close_start + run_len
            pieces.append(line[cursor:start])
            pieces.append(" " * (end - start))
            cursor = end
        pieces.append(line[cursor:])
        masked_lines.append("".join(pieces))
    return "".join(masked_lines)


def strip_underscore_emphasis(text: str) -> str:
    if "_" not in text:
        return text
    runs: list[tuple[int, int, bool, bool]] = []
    length = len(text)
    index = 0
    while index < length:
        if text[index] == "_":
            end = index + 1
            while end < length and text[end] == "_":
                end += 1
            prev_ch = text[index - 1] if index > 0 else ""
            next_ch = text[end] if end < length else ""
            escaped = prev_ch == "\\"
            can_open = (
                not escaped
                and (not prev_ch or not (prev_ch.isalnum() or prev_ch == "_"))
                and bool(next_ch)
                and not next_ch.isspace()
            )
            can_close = (
                not escaped
                and bool(prev_ch)
                and not prev_ch.isspace()
                and (not next_ch or not (next_ch.isalnum() or next_ch == "_"))
            )
            runs.append((index, end, can_open, can_close))
            index = end
        else:
            index += 1
    removed = bytearray(length)
    openers: list[tuple[int, int]] = []
    for start, end, can_open, can_close in runs:
        remaining = end - start
        if can_close:
            close_pos = start
            while remaining > 0 and openers:
                open_start, open_len = openers[-1]
                take = min(remaining, open_len)
                open_cut = open_start + open_len - take
                removed[open_cut : open_cut + take] = b"\x01" * take
                removed[close_pos : close_pos + take] = b"\x01" * take
                close_pos += take
                remaining -= take
                if take == open_len:
                    openers.pop()
                else:
                    openers[-1] = (open_start, open_len - take)
        if remaining > 0 and can_open:
            openers.append((end - remaining, remaining))
    return "".join(ch for idx, ch in enumerate(text) if not removed[idx])


def strip_inline_links(text: str) -> str:
    if "](" not in text:
        return text
    matching_paren: dict[int, int] = {}
    paren_stack: list[int] = []
    idx = 0
    length = len(text)
    while idx < length:
        ch = text[idx]
        if ch == "\\" and idx + 1 < length:
            idx += 2
            continue
        if ch == "(":
            paren_stack.append(idx)
        elif ch == ")" and paren_stack:
            matching_paren[paren_stack.pop()] = idx
        idx += 1

    pieces: list[str] = []
    cursor = 0
    pos = 0
    while pos < length:
        open_bracket = text.find("[", pos)
        if open_bracket < 0:
            break
        close_bracket = text.find("]", open_bracket + 1)
        if close_bracket < 0:
            break
        nested_open = text.rfind("[", open_bracket + 1, close_bracket)
        if nested_open >= 0:
            open_bracket = nested_open
        if close_bracket + 1 < length and text[close_bracket + 1] == "(":
            paren_open = close_bracket + 1
            dest_end = matching_paren.get(paren_open)
            if dest_end is None and paren_open + 1 < length and text[paren_open + 1] == "<":
                scan = paren_open + 2
                while scan < length:
                    ch = text[scan]
                    if ch == "\\" and scan + 1 < length:
                        scan += 2
                        continue
                    if ch == "<":
                        break
                    if ch == ">":
                        after = scan + 1
                        while after < length and text[after] in (" ", "\t"):
                            after += 1
                        if after < length and text[after] == ")":
                            dest_end = after
                        break
                    scan += 1
            if dest_end is not None:
                link_start = (
                    open_bracket - 1
                    if open_bracket > cursor and text[open_bracket - 1] == "!"
                    else open_bracket
                )
                pieces.append(text[cursor:link_start])
                pieces.append(text[open_bracket + 1 : close_bracket])
                cursor = dest_end + 1
                pos = cursor
                continue
        pos = close_bracket + 1
    if cursor == 0:
        return text
    pieces.append(text[cursor:])
    return "".join(pieces)


def heading_slug(raw_heading: str) -> str:
    trimmed = raw_heading.rstrip(" \t")
    without_hashes = trimmed.rstrip("#")
    cleaned = (
        without_hashes.strip()
        if (not without_hashes or without_hashes[-1] in (" ", "\t"))
        else trimmed.strip()
    )
    if not cleaned:
        return ""
    text, code_spans = extract_code_spans(cleaned)
    if "[" in text:
        for _ in range(2):
            updated = strip_inline_links(text)
            updated = REF_LINK_OR_IMAGE.sub(r"\1", updated)
            if updated == text:
                break
            text = updated
    if "<" in text:
        text = INLINE_HTML_TAG.sub("", text)
    text = strip_underscore_emphasis(text)
    if "&" in text:
        text = html.unescape(text)
    if code_spans:
        text = re.sub(
            r"\x00(\d+)\x00",
            lambda match: code_spans[int(match.group(1))],
            text,
        )
    chars: list[str] = []
    for ch in text.lower():
        if ch == " ":
            chars.append("-")
        elif ch in ("-", "_") or unicodedata.category(ch)[0] in ("L", "N", "M"):
            chars.append(ch)
    return "".join(chars)


def markdown_anchors(text: str) -> set[str]:
    anchors: set[str] = set()
    seen_headings: set[str] = set()
    for line in iter_markdown_content_lines(text):
        heading_match = ATX_HEADING.match(line, container_prefix_end(line))
        if heading_match is not None:
            raw_heading = heading_match.group(1) or ""
            base = heading_slug(raw_heading)
            if base:
                candidate = base
                if candidate in seen_headings:
                    suffix = 1
                    while f"{base}-{suffix}" in seen_headings:
                        suffix += 1
                    candidate = f"{base}-{suffix}"
                seen_headings.add(candidate)
                anchors.add(candidate)
        if "<" in line:
            outside_code, _ = extract_code_spans(line)
            for tag_match in HTML_OPEN_TAG.finditer(outside_code):
                tag_name = tag_match.group(1).lower()
                attrs = tag_match.group(2).rstrip()
                if attrs.endswith("/"):
                    attrs = attrs[:-1]
                pos = 0
                attrs_len = len(attrs)
                while pos < attrs_len:
                    while pos < attrs_len and attrs[pos].isspace():
                        pos += 1
                    if pos >= attrs_len:
                        break
                    attr_match = HTML_ATTR_TOKEN.match(attrs, pos)
                    if attr_match is None:
                        pos += 1
                        continue
                    pos = attr_match.end()
                    attr_name = attr_match.group(1).lower()
                    attr_value = (
                        attr_match.group(2)
                        or attr_match.group(3)
                        or attr_match.group(4)
                    )
                    if attr_value and (
                        attr_name == "id"
                        or (attr_name == "name" and tag_name == "a")
                    ):
                        anchors.add(html.unescape(attr_value))
    return anchors


def file_anchors(
    resolved: Path,
    anchor_cache: dict[Path, set[str] | None],
    text: str | None = None,
) -> set[str] | None:
    if resolved in anchor_cache:
        return anchor_cache[resolved]
    if text is None:
        if not resolved.is_file():
            anchor_cache[resolved] = None
            return None
        text = readable_text(resolved)
        if text is None:
            anchor_cache[resolved] = None
            return None
    anchors = markdown_anchors(text)
    anchor_cache[resolved] = anchors
    return anchors


def check_links(
    path: Path,
    text: str,
    errors: list[str],
    anchor_cache: dict[Path, set[str] | None] | None = None,
) -> None:
    if path.suffix.lower() not in MARKDOWN_EXTENSIONS:
        return
    if anchor_cache is None:
        anchor_cache = {}
    relative = path.relative_to(ROOT)
    resolved_self: Path | None = None
    skill_root = (
        (ROOT / "skills" / relative.parts[1]).resolve()
        if len(relative.parts) >= 3 and relative.parts[0] == "skills"
        else None
    )
    archived_record = relative.match("evals/*/records/*/README.md") and hashlib.sha256(
        relative.as_posix().encode() + b"\0" + text.encode()
    ).hexdigest() in ARCHIVED_EVAL_RECORDS
    newlines = [offset for offset, character in enumerate(text) if character == "\n"]
    scan_text = mask_inline_code_spans(text)
    for start, raw_target in chain(
        inline_links(scan_text),
        ((match.start(), match.group(1)) for match in MARKDOWN_REFERENCE.finditer(scan_text)),
    ):
        raw_link = link_target(raw_target)
        if not raw_link or raw_link.startswith(("http://", "https://", "mailto:")):
            continue
        path_part, _, raw_fragment = raw_link.partition("#")
        target = unquote(path_part.split("?", 1)[0])
        decoded_fragment = unquote(html.unescape(raw_fragment))
        target_text: str | None = None
        if target:
            if "{" in target:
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
                continue
            if resolved.suffix.lower() not in MARKDOWN_EXTENSIONS:
                continue
        else:
            if archived_record or not decoded_fragment or "{" in decoded_fragment:
                continue
            if resolved_self is None:
                resolved_self = path.resolve()
            resolved = resolved_self
            target_text = text
        if archived_record or not decoded_fragment or "{" in decoded_fragment:
            continue
        target_anchors = file_anchors(resolved, anchor_cache, text=target_text)
        if target_anchors is not None and decoded_fragment not in target_anchors:
            line = bisect_left(newlines, start) + 1
            errors.append(
                f"{relative}:{line}: broken relative anchor: {target}#{decoded_fragment}"
            )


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


def check_contract_factor_lines(errors: list[str]) -> None:
    source = ROOT / RULE_SOURCE
    if source.is_symlink() or not source.is_file():
        return
    text = readable_text(source)
    section = rule_section(text) if text is not None else None
    if section is None:
        return  # check_rule_copies reports a missing or repeated section
    factors = [line for line in section.splitlines() if line.startswith("- ")]
    path = ROOT / CONTRACT
    if path.is_symlink() or not path.is_file():
        return
    contract = readable_text(path)
    if contract is not None and any(line not in contract.splitlines() for line in factors):
        errors.append(f"{CONTRACT}: its factor lines differ from the '{RULE_HEADING}' section of {RULE_SOURCE}")


def main() -> int:
    errors: list[str] = []
    check_tracked_transient_paths(errors)
    check_rule_copies(errors)
    check_contract_factor_lines(errors)
    checked_files: set[str] = set()
    directory_examples_used: dict[str, set[str]] = {}
    anchor_cache: dict[Path, set[str] | None] = {}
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
        check_links(path, text, errors, anchor_cache)
    check_home_path_example_files(checked_files, directory_examples_used, errors)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("repository: text, JSON, and relative-link checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
