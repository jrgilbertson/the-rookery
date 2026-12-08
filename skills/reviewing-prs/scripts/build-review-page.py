#!/usr/bin/env python3
"""Deterministically build and verify a reviewing-prs review.html page.

Inputs
    round.json       the round data assemble-round.py wrote. It must pass the
                     round schema in round_schema.py; round data in any other
                     shape is refused with the missing fields named.
    --heads FILE     optional heads.json mapping `<owner>/<repo>#<number>` to
                     the expected 40-character head. Every card's head must
                     match it byte for byte.

Outputs
    review.html      the page template with the escaped round data and a fresh
                     CSP nonce, mode 0600, written only after it verifies
    audit state      after the page is written, the audit state file records
                     the end of each repository's merged-audit window, so the
                     next round's audit starts there. The file is
                     ${XDG_STATE_HOME:-$HOME/.local/state}/reviewing-prs/audit-state.json.
                     A repository's time moves only when its merges were read
                     in full (`complete`), its window was not one the operator
                     named, and the window ends after the recorded time.
                     Every other entry is kept.

States
    Built: the page is written and verified, and the audit state is advanced.
    Refused: the round data, heads, template, built page or audit state file
    fails a check. No page is written and the audit state file is unchanged.
    The one exception is an audit state file that cannot be written after the
    page was built: the message says the page exists and the state did not
    advance, so the next round audits the same window again.

Exit codes
    0   page built and verified
    1   refused; the reason is on stderr
    2   wrong command-line arguments
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import secrets
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True  # keep the installed skill directory free of caches

import round_schema as schema  # noqa: E402

TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "assets" / "review-page.html"
ROUND_DATA_LINE_RE = re.compile(r"(?m)^\{\{ROUND_DATA\}\}$")
DATA_BLOCK_RE = re.compile(
    r'<script type="application/json" id="round-data">\n(.*?)\n</script>',
    re.DOTALL,
)
CSP_META_RE = re.compile(
    r'<meta\s+http-equiv="Content-Security-Policy"\s+content="([^"]*)"'
)
CSP_NONCE_RE = re.compile(r"'nonce-([^']*)'")
SCRIPT_NONCE_RE = re.compile(r'<script\b[^>]*\bnonce="([^"]*)"')
HEX_NONCE_RE = re.compile(r"^[0-9a-f]{32}$")


class BuildError(Exception):
    """Raised when the input, template, or built review page fails validation."""


def reject_non_finite(value: str) -> None:
    raise BuildError(f"non-finite JSON constant is not allowed: {value}")


def parse_round_json(raw_text: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw_text, parse_constant=reject_non_finite)
    except json.JSONDecodeError as error:
        raise BuildError(
            f"invalid JSON at line {error.lineno}, column {error.colno}: {error.msg}"
        ) from error
    if not isinstance(parsed, dict):
        raise BuildError("round.json must contain a top-level JSON object")
    return parsed


def parse_heads_json(heads_path: Path) -> dict[str, str]:
    if not heads_path.is_file():
        raise BuildError(f"heads JSON file not found: {heads_path}")
    try:
        raw_text = heads_path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise BuildError(f"could not read heads JSON as UTF-8: {error}") from error
    try:
        parsed = json.loads(raw_text, parse_constant=reject_non_finite)
    except json.JSONDecodeError as error:
        raise BuildError(
            f"invalid heads JSON at line {error.lineno}, column {error.colno}: {error.msg}"
        ) from error
    if not isinstance(parsed, dict):
        raise BuildError("heads.json must contain a top-level JSON object")
    validated: dict[str, str] = {}
    for key, value in parsed.items():
        if not isinstance(key, str) or not key.strip():
            raise BuildError(f"heads.json key must be a non-empty string, got {key!r}")
        if not isinstance(value, str) or not schema.HEAD_RE.fullmatch(value):
            raise BuildError(
                f"heads.json entry {key!r} must map to a 40-character lowercase hex SHA, "
                f"got {value!r}"
            )
        validated[key] = value
    return validated


def validate_round(round_data: dict[str, Any]) -> None:
    refusals = schema.validate_round(round_data)
    if refusals:
        raise BuildError(
            "round.json is not valid round data; build it with assemble-round.py:\n  "
            + "\n  ".join(refusals)
        )


def validate_pr_heads(round_data: dict[str, Any], expected_heads: dict[str, str]) -> None:
    for entry in round_data["prs"]:
        pr_key = schema.ref_of(entry)
        head = entry["head"]
        if pr_key not in expected_heads:
            raise BuildError(f"{pr_key} (head {head}) is missing from heads.json")
        expected_head = expected_heads[pr_key]
        if head != expected_head:
            raise BuildError(
                f"{pr_key} head mismatch: round.json has {head}, "
                f"expected {expected_head} from heads.json"
            )


def audit_advances(round_data: dict[str, Any], recorded: dict[str, str]) -> dict[str, str]:
    """The repositories whose recorded audit end this round moves forward, with their new times."""
    advances: dict[str, str] = {}
    for audit in round_data["merged"]:
        repo, end = audit["repo"], audit["windowEnd"]
        if (
            audit["complete"]
            and audit["windowSource"] != "operator"
            and end > max(recorded.get(repo, ""), advances.get(repo, ""))
        ):
            advances[repo] = end
    return advances


def advance_audit_state(state_path: Path, round_data: dict[str, Any]) -> None:
    state_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # The directory stays in place when atomic replacement changes the file's inode.
    directory = os.open(state_path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        recorded = schema.read_audit_state(state_path)
        advances = audit_advances(round_data, recorded)
        if advances:
            write_audit_state(state_path, {**recorded, **advances})
    finally:
        os.close(directory)


def write_audit_state(state_path: Path, times: dict[str, str]) -> None:
    tmp_fd, tmp_name = tempfile.mkstemp(prefix=".audit-state-", suffix=".tmp", dir=state_path.parent)
    try:
        with os.fdopen(tmp_fd, "w", encoding="utf-8") as handle:
            json.dump({"auditedThrough": dict(sorted(times.items()))}, handle, indent=2)
            handle.write("\n")
        os.replace(tmp_name, state_path)
    except BaseException:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def escape_json_for_html(raw_text: str) -> str:
    escaped = (
        raw_text.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )
    if escaped.endswith("\r\n"):
        return escaped[:-2]
    if escaped.endswith("\n"):
        return escaped[:-1]
    return escaped


def render_page(template_text: str, escaped_block: str, nonce: str) -> str:
    matches = list(ROUND_DATA_LINE_RE.finditer(template_text))
    if len(matches) != 1:
        raise BuildError(
            f"template must contain exactly one standalone {{{{ROUND_DATA}}}} line "
            f"(found {len(matches)})"
        )
    slot = matches[0]
    before = template_text[: slot.start()].replace("{{NONCE}}", nonce)
    after = template_text[slot.end() :].replace("{{NONCE}}", nonce).replace("{{PAGE_ID}}", secrets.token_hex(16))
    return before + escaped_block + after


def verify_page(
    html_text: str,
    expected_escaped: str,
    expected_nonce: str,
    expected_data: dict[str, Any],
) -> None:
    data_matches = list(DATA_BLOCK_RE.finditer(html_text))
    if len(data_matches) != 1:
        raise BuildError(
            f"built page must contain exactly one round-data script block "
            f"(found {len(data_matches)})"
        )
    match = data_matches[0]
    block = match.group(1)

    # Invariant 4: the embedded data block holds no literal <, >, or &.
    if "<" in block or ">" in block or "&" in block:
        raise BuildError("embedded data block contains a literal <, >, or &")

    # Invariant 3: the embedded data block matches the escaped JSON byte for byte.
    if block != expected_escaped:
        raise BuildError(
            "embedded data block does not match the escaped JSON byte for byte"
        )
    try:
        decoded = json.loads(block, parse_constant=reject_non_finite)
    except json.JSONDecodeError as error:
        raise BuildError(f"embedded data block is not valid JSON: {error}") from error
    if decoded != expected_data:
        raise BuildError("embedded data block does not decode to the input round")

    # Invariant 1: no unreplaced {{ outside the data block (allowed inside it).
    outside = html_text[: match.start(1)] + html_text[match.end(1) :]
    if "{{" in outside:
        raise BuildError("unreplaced '{{' placeholder remains outside the data block")

    # Invariant 2: the CSP header's nonce matches the <script nonce="..."> tag.
    csp_metas = CSP_META_RE.findall(outside)
    if len(csp_metas) != 1:
        raise BuildError(
            f"built page must contain exactly one Content-Security-Policy meta tag "
            f"(found {len(csp_metas)})"
        )
    csp_nonces = CSP_NONCE_RE.findall(csp_metas[0])
    all_policy_nonces = CSP_NONCE_RE.findall(outside)
    script_nonces = SCRIPT_NONCE_RE.findall(outside)
    if (
        len(csp_nonces) != 1
        or all_policy_nonces != csp_nonces
        or not HEX_NONCE_RE.match(csp_nonces[0])
        or csp_nonces[0] != expected_nonce
    ):
        raise BuildError("CSP header nonce is missing, malformed, or unexpected")
    if len(script_nonces) != 1 or script_nonces[0] != csp_nonces[0]:
        raise BuildError("CSP header nonce does not match the <script nonce> tag")


def build_and_verify(
    input_path: Path,
    output_path: Path,
    heads_path: Path | None = None,
) -> None:
    if not TEMPLATE_PATH.is_file():
        raise BuildError(f"review page template not found: {TEMPLATE_PATH}")
    if not input_path.is_file():
        raise BuildError(f"input JSON file not found: {input_path}")
    if output_path.is_symlink():
        raise BuildError(f"refusing to write through symlink output path: {output_path}")
    if output_path.is_dir():
        raise BuildError(f"output path is a directory: {output_path}")
    if not output_path.parent.is_dir():
        raise BuildError(f"output directory does not exist: {output_path.parent}")

    expected_heads = parse_heads_json(heads_path) if heads_path is not None else None

    try:
        raw_text = input_path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise BuildError(f"could not read input JSON as UTF-8: {error}") from error

    try:
        template_text = TEMPLATE_PATH.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise BuildError(f"could not read template as UTF-8: {error}") from error

    expected_data = parse_round_json(raw_text)
    validate_round(expected_data)
    if expected_heads is not None:
        validate_pr_heads(expected_data, expected_heads)
    state_path = schema.audit_state_path()
    try:
        recorded = schema.read_audit_state(state_path)
    except ValueError as error:
        raise BuildError(str(error)) from error
    advances = audit_advances(expected_data, recorded)
    escaped_block = escape_json_for_html(raw_text)
    nonce = secrets.token_hex(16)
    rendered = render_page(template_text, escaped_block, nonce)
    verify_page(rendered, escaped_block, nonce, expected_data)

    rendered_bytes = rendered.encode("utf-8")
    tmp_fd, tmp_name = tempfile.mkstemp(
        prefix=".review-page-",
        suffix=".tmp",
        dir=output_path.parent,
    )
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(tmp_fd, 0o600)
        with os.fdopen(tmp_fd, "wb") as handle:
            handle.write(rendered_bytes)
        written_text = tmp_path.read_bytes().decode("utf-8")
        verify_page(written_text, escaped_block, nonce, expected_data)
        os.replace(tmp_path, output_path)
        os.chmod(output_path, 0o600)
        actual_mode = stat.S_IMODE(output_path.stat().st_mode)
        if actual_mode != 0o600:
            raise BuildError(f"expected output mode 0600, got {oct(actual_mode)}")
    except BaseException:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise

    if advances:
        try:
            advance_audit_state(state_path, expected_data)
        except (ValueError, OSError) as error:
            raise BuildError(
                f"built {output_path}, but could not record the audit state in {state_path}: {error}"
            ) from error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build and verify a reviewing-prs HTML review page from round.json."
    )
    parser.add_argument("round_json", type=Path, help="Path to the input round.json file")
    parser.add_argument("output_html", type=Path, help="Path to write the verified review.html")
    parser.add_argument(
        "--heads",
        type=Path,
        default=None,
        help="Optional JSON object mapping '<owner>/<repo>#<number>' to expected 40-char headRefOid SHAs",
    )
    args = parser.parse_args(argv)
    try:
        build_and_verify(args.round_json, args.output_html, heads_path=args.heads)
    except BuildError as error:
        print(f"build-review-page: {error}", file=sys.stderr)
        return 1
    print(f"Built and verified {args.output_html}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
