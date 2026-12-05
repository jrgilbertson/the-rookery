#!/usr/bin/env python3
"""Check the structure of the shipped managing-obsidian-tasks assets.

Python has no YAML parser here, so these are text checks on the shipped files.
Set TASKS_ASSETS_DIR to check a different copy of the assets directory.
The runner also proves each check rejects a broken temporary copy of the
assets; it never writes to the assets it reads.
"""

from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path

DEFAULT_ASSETS = Path(__file__).resolve().parents[3] / "skills" / "managing-obsidian-tasks" / "assets"
ASSETS = Path(os.environ.get("TASKS_ASSETS_DIR", DEFAULT_ASSETS))
ASSET_NAMES = ("tasks.base", "task-template.md", "tasks-structure-note.md")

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
OPTIONAL_SECTIONS = {"Context", "Inputs", "Constraints", "Deliverables", "Result", "Work log"}
STATUSES = {"triage", "todo", "in-progress", "waiting-for", "blocked", "done", "cancelled"}
OLD_FILLER = (
    "No additional context.",
    "- None required.",
    "vault-wide agent instructions",
    "Source provenance is unresolved.",
)
# Each mutation replaces the first occurrence of a snippet in one asset and
# names a diagnostic the checks must report for the broken copy.
MUTATIONS = (
    ("tasks.base", "filters:\n", "where:\n", "tasks.base: missing top-level filters"),
    ("tasks.base", "views:\n", "tables:\n", "tasks.base: missing views"),
    ("tasks.base", "    name: Todo\n", "\tname: Todo\n", "tasks.base: tab indentation is not valid YAML"),
    ("tasks.base", "    name: Blocked\n", "    name: Stuck\n",
     "tasks.base: expected exactly one view named 'Blocked', found 0"),
    ("tasks.base", "    name: Triage\n", "    name: Todo\n",
     "tasks.base: expected exactly one view named 'Todo', found 2"),
    ("tasks.base", "    name: History\n", "    name: Archive\n", "tasks.base: unexpected views ['Archive']"),
    ("task-template.md", "---\nexecution_shape", "execution_shape", "task-template.md: missing front matter"),
    ("task-template.md", "priority: P2\n", "", "task-template.md: expected one 'priority' property, found 0"),
    ("task-template.md", "status: triage\n", "status: triage\nowner: unknown\n",
     "task-template.md: unexpected front matter properties"),
    ("task-template.md", "# {{Title}}", "# Title", "task-template.md: expected # {{Title}}"),
    ("task-template.md", "- [ ] {{Observable criterion that proves the task is complete.}}",
     "- [ ] Observable criterion that proves the task is complete.",
     "task-template.md: Definition of done needs one placeholder instruction"),
    ("task-template.md", "{{Link the outputs. Leave blank if none exist yet.}}", "{{Link the outputs.}}",
     "task-template.md: Deliverables must say when to leave it blank"),
    ("task-template.md", "## Result\n", "## Outcome\n", "task-template.md: sections"),
    ("tasks-structure-note.md", "![[Tasks.base#Blocked]]\n", "",
     "tasks-structure-note.md: missing embed of Tasks.base#Blocked"),
    ("tasks-structure-note.md", "![[Tasks.base#History]]", "![[Tasks.base#Archive]]",
     "tasks-structure-note.md: embed Tasks.base#Archive does not match a Base view"),
    ("tasks-structure-note.md", "![[Tasks.base#Todo]]", "![[Task.base#Todo]]",
     "tasks-structure-note.md: embed Task.base#Todo does not match a Base view"),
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
    keys = re.findall(r"^([^\s#:][^:\n]*):", match.group(1), re.M)
    for prop in TEMPLATE_PROPERTIES:
        if keys.count(prop) != 1:
            problems.append(f"task-template.md: expected one {prop!r} property, found {keys.count(prop)}")
    if set(keys) - set(TEMPLATE_PROPERTIES):
        problems.append("task-template.md: unexpected front matter properties")

    preamble, *sections = re.split(r"^## (.+)$", text[match.end():], flags=re.M)
    title, _, instruction = preamble.strip().partition("\n")
    if title != "# {{Title}}":
        problems.append("task-template.md: expected # {{Title}}")
    if not re.fullmatch(r"\{\{[^{}]+\}\}", instruction.strip()):
        problems.append("task-template.md: expected a {{...}} instruction block below the title")
    for required in ("[[Tasks]]", "YYYYMMDDHHmm Descriptive task title.md"):
        if required not in instruction:
            problems.append(f"task-template.md: missing {required!r} in the title instruction")
    missing = STATUSES.difference(re.findall(r"[\w-]+", instruction))
    if missing:
        problems.append(f"task-template.md: title instruction is missing statuses {sorted(missing)}")

    headings = sections[::2]
    if headings != list(TEMPLATE_SECTIONS):
        problems.append(f"task-template.md: sections {headings} do not match {list(TEMPLATE_SECTIONS)}")
    for heading, content in zip(headings, sections[1::2]):
        prefix = r"- \[ \] " if heading == "Definition of done" else ""
        if not re.fullmatch(prefix + r"\{\{[^{}\n]+\}\}", content.strip()):
            problems.append(f"task-template.md: {heading} needs one placeholder instruction")
        if heading in OPTIONAL_SECTIONS and "Leave blank if " not in content:
            problems.append(f"task-template.md: {heading} must say when to leave it blank")

    for filler in OLD_FILLER:
        if filler in text:
            problems.append(f"task-template.md: old filler {filler!r}")
    if re.search(r"\b(?:agents?|assistants?)\b", text, re.I):
        problems.append("task-template.md: use instructions addressed to any reader")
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
    for name in ASSET_NAMES:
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


def check_mutations(assets: Path) -> list[str]:
    texts = {name: (assets / name).read_text(encoding="utf-8") for name in ASSET_NAMES}
    failures = []
    with tempfile.TemporaryDirectory(prefix="obsidian-tasks-assets-") as temporary:
        copy = Path(temporary)
        for name, original, replacement, expected in MUTATIONS:
            if original not in texts[name]:
                failures.append(f"mutation target {original!r} is missing from {name}")
                continue
            for asset, text in texts.items():
                if asset == name:
                    text = text.replace(original, replacement, 1)
                (copy / asset).write_text(text, encoding="utf-8")
            problems = check_assets(copy)
            if not any(problem.startswith(expected) for problem in problems):
                failures.append(
                    f"{name}: replacing {original!r} with {replacement!r} did not report {expected!r}; got {problems}"
                )
    return failures


def main() -> int:
    problems = check_assets(ASSETS) or check_mutations(ASSETS)
    if problems:
        for problem in problems:
            print(f"managing-obsidian-tasks assets: {problem}", file=sys.stderr)
        return 1
    print("managing-obsidian-tasks assets: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
