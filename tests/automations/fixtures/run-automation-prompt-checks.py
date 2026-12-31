#!/usr/bin/env python3
"""Check that every scheduled audit moves its still-open Loop cards to the live chat."""

from __future__ import annotations

import re
from pathlib import Path


AUTOMATIONS = Path(__file__).resolve().parents[3] / "automations"
# The daily review keeps no history and has its own card rules.
NOT_AUDITS = {"README.md", "daily-review.md"}


def flatten(text: str) -> str:
    """Drop code marks and line wrapping, which differ between these files."""
    return " ".join(text.replace("`", "").split())


def section(text: str, start: str, end: str) -> str:
    body = text.partition(start)[2].partition(end)[0]
    assert body, f"could not find the section that starts with {start!r}"
    return flatten(body)


def audit_prompts() -> dict[str, str]:
    return {
        path.name: section(path.read_text(encoding="utf-8"), "```text\n", "\n```")
        for path in sorted(AUTOMATIONS.glob("*.md"))
        if path.name not in NOT_AUDITS
    }


def check_open_cards_move_to_the_live_chat(name: str, text: str) -> None:
    assert not re.search(r"still-open card alone", text, re.I), (
        f"{name}: a card left with an earlier run's closed chat wakes nobody"
    )
    for phrase in (
        "loop.reply",
        "loop.withdraw",
        # Without this, Loop withdraws only cards the current session posted.
        "all_sessions: true",
        # A run that stops between the two steps must not lose every open card.
        "its replacement right away",
        # A finding this run could not check is still the owner's to decide.
        "unless this run's evidence shows",
    ):
        assert phrase in text, f"{name}: missing {phrase!r}"
    assert text.index("loop.reply") < text.index("loop.withdraw"), (
        f"{name}: a waiting reply must be answered before its card is withdrawn"
    )


def main() -> int:
    readme = (AUTOMATIONS / "README.md").read_text(encoding="utf-8")
    prompts = audit_prompts()
    assert prompts, "found no audit prompts"
    texts = {"README.md": section(readme, "\n## Captain handoff\n", "\n## "), **prompts}

    failures: list[str] = []
    for name, text in texts.items():
        try:
            check_open_cards_move_to_the_live_chat(name, text)
        except AssertionError as error:
            failures.append(str(error))

    # These runs stop before the reporting steps where cards normally move.
    pulse = prompts["product-pulse.md"]
    for start, end in (
        ("If none can measure external activity,", "Check the same sources"),
        ("For a quiet window,", "For small samples"),
    ):
        if "move earlier runs' still-open cards" not in pulse.partition(start)[2].partition(end)[0]:
            failures.append(f"product-pulse.md: the early stop after {start!r} strands open cards")

    if failures:
        print("\n".join(f"FAIL: {failure}" for failure in failures))
        return 1
    print(f"PASS: {len(texts)} automation documents move still-open Loop cards to the live chat")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
