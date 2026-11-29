#!/usr/bin/env python3
"""Check the structure of the shipped managing-obsidian-tasks assets.

Python has no YAML parser here, so these are text checks on the shipped files.
Set TASKS_ASSETS_DIR to check a different copy of the assets directory.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

DEFAULT_ASSETS = Path(__file__).resolve().parents[3] / "skills" / "managing-obsidian-tasks" / "assets"
ASSETS = Path(os.environ.get("TASKS_ASSETS_DIR", DEFAULT_ASSETS))

VIEWS = ("Triage", "Todo", "In progress", "Waiting for", "Blocked", "History", "All tasks")
TEMPLATE_PROPERTIES = (
    "execution_shape",
    "goal",
    "human_energy",
    "priority",
    "source_type",
    "status",
    "task_type",
)
TEMPLATE_SECTIONS = (
    "Context",
    "Definition of done",
    "Inputs",
    "Constraints",
    "Source",
    "Deliverables",
    "Result",
    "Work log",
)


def check_base(text: str) -> list[str]:
    problems = []
    if not re.search(r"^filters:\n", text, re.M):
        problems.append("tasks.base: missing top-level filters")
    if not re.search(r"^views:\n", text, re.M):
        problems.append("tasks.base: missing views")
    if re.search(r"\t", text):
        problems.append("tasks.base: tab indentation is not valid YAML")
    names = re.findall(r"^  - type: table\n    name: (.+)$", text, re.M)
    for view in VIEWS:
        if names.count(view) != 1:
            problems.append(f"tasks.base: expected exactly one view named {view!r}, found {names.count(view)}")
    unexpected = [name for name in names if name not in VIEWS]
    if unexpected:
        problems.append(f"tasks.base: unexpected views {unexpected}")
    return problems


def check_template(text: str) -> list[str]:
    problems = []
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not match:
        return ["task-template.md: missing front matter"]
    keys = re.findall(r"^([a-z_]+):", match.group(1), re.M)
    for prop in TEMPLATE_PROPERTIES:
        if keys.count(prop) != 1:
            problems.append(f"task-template.md: expected one {prop!r} property, found {keys.count(prop)}")
    if not re.search(r"^# .+$", text[match.end():], re.M):
        problems.append("task-template.md: missing title heading")
    headings = re.findall(r"^## (.+)$", text, re.M)
    if headings != list(TEMPLATE_SECTIONS):
        problems.append(f"task-template.md: sections {headings} do not match {list(TEMPLATE_SECTIONS)}")
    return problems


def check_structure_note(text: str, base_names: list[str]) -> list[str]:
    problems = []
    embeds = re.findall(r"^!\[\[([^\]#]+)#([^\]]+)\]\]$", text, re.M)
    for view in VIEWS:
        if ("Tasks.base", view) not in embeds:
            problems.append(f"tasks-structure-note.md: missing embed of Tasks.base#{view}")
    for target, view in embeds:
        if target != "Tasks.base" or view not in base_names:
            problems.append(f"tasks-structure-note.md: embed {target}#{view} does not match a Base view")
    return problems


def check_assets(assets: Path) -> list[str]:
    texts = {}
    for name in ("tasks.base", "task-template.md", "tasks-structure-note.md"):
        path = assets / name
        if not path.is_file():
            return [f"{name}: missing from {assets}"]
        texts[name] = path.read_text(encoding="utf-8")
    base_names = re.findall(r"^  - type: table\n    name: (.+)$", texts["tasks.base"], re.M)
    return (
        check_base(texts["tasks.base"])
        + check_template(texts["task-template.md"])
        + check_structure_note(texts["tasks-structure-note.md"], base_names)
    )


def main() -> int:
    problems = check_assets(ASSETS)
    if problems:
        for problem in problems:
            print(f"managing-obsidian-tasks assets: {problem}", file=sys.stderr)
        return 1
    print("managing-obsidian-tasks assets: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
