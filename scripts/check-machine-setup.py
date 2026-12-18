#!/usr/bin/env python3
"""Check this machine against MACHINE-SETUP.md; print nothing when it matches."""

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

home = Path.home()
# Prefer the working directory's manifest so fixtures can supply their own.
manifest = Path("MACHINE-SETUP.md")
if not manifest.is_file():
    manifest = Path(__file__).resolve().parents[1] / "MACHINE-SETUP.md"
lines = manifest.read_text().splitlines()

def documented(prefix):
    return [shlex.split(line.removeprefix(prefix)) for line in lines if line.startswith(prefix)]

# The text-to-cad installer runs `cad plugin install`, which adds its plugin to each harness:
# text-to-cad@earthtojake in Claude Code and Codex, text-to-cad in Antigravity.
text_to_cad = any(line.startswith("curl -fsSL https://texttocad.dev/install.sh |") for line in lines)
text_to_cad_plugins = {"text-to-cad@earthtojake"} if text_to_cad else set()

def codex_mcp_errors(servers):
    enabled = {s["name"]: s["transport"] for s in servers if s["enabled"]}
    for name, *_ in sorted(documented("codex mcp add ")):
        if name not in enabled:
            yield f"Missing Codex MCP server: {name}"
        elif name == "posthog":
            header = "x-posthog-mcp-consumer"
            [[expected]] = documented(f"http_headers.{header} = ")
            headers = enabled[name].get("http_headers") or {}
            values = {value for key, value in headers.items() if key.lower() == header}
            if values != {expected}:
                yield f"Codex MCP server {name}: missing or incorrect {header} header"

def parse_http_header(raw):
    name, sep, value = raw.partition(":")
    name = name.strip()
    if not sep or not name:
        raise ValueError("Malformed agy mcp add --header value; expected 'Name: Value'")
    return name, value.strip()

def agy_mcp_spec(args):
    headers = []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            return (args[i + 1] if i + 1 < len(args) else None), headers
        if arg in {"-H", "--header"}:
            if i + 1 >= len(args):
                raise ValueError("Missing argument for agy mcp add --header flag")
            headers.append(parse_http_header(args[i + 1]))
            i += 2
            continue
        if arg.startswith(("--header=", "-H=")):
            headers.append(parse_http_header(arg.partition("=")[2]))
            i += 1
            continue
        if arg in {"-e", "--env", "-t", "--type"}:
            if i + 1 >= len(args) or args[i + 1].startswith("-"):
                raise ValueError("Missing argument for agy mcp add flag")
            i += 2
            continue
        if arg.startswith("-"):
            i += 1
            continue
        return arg, headers
    return None, headers

def agy_mcp_errors(config):
    servers = config.get("mcpServers") if isinstance(config, dict) else None
    enabled = (
        {
            name: server
            for name, server in servers.items()
            if not (isinstance(server, dict) and server.get("disabled"))
        }
        if isinstance(servers, dict)
        else {}
    )
    specs = {}
    for args in documented("agy mcp add "):
        name, expected_headers = agy_mcp_spec(args)
        if name is None:
            if expected_headers:
                raise ValueError("Missing server name for agy mcp add command")
            continue
        specs.setdefault(name, []).extend(expected_headers)
    for name, expected_headers in sorted(specs.items()):
        if name not in enabled:
            yield f"Missing Antigravity MCP server: {name}"
            continue
        server = enabled[name]
        raw_headers = server.get("headers") if isinstance(server, dict) else None
        headers = raw_headers if isinstance(raw_headers, dict) else {}
        for header_name, expected_value in expected_headers:
            values = [
                value
                for key, value in headers.items()
                if isinstance(key, str) and key.lower() == header_name.lower()
            ]
            if not values or any(value != expected_value for value in values):
                yield f"Antigravity MCP server {name}: missing or incorrect {header_name} header"

def config_json(path):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return {}

def cli_output(*command, timeout=30):
    try:
        return subprocess.check_output(command, encoding="utf-8", timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise SystemExit(
            f"Timed out after {timeout}s running: {shlex.join(command)}"
        ) from exc

def cli_json(*command, timeout=30):
    return json.loads(cli_output(*command, timeout=timeout))

drifted = False

def drift(line):
    """Print one finding; any finding makes the check exit 1."""
    global drifted
    drifted = True
    print(line)

def report(label, expected, installed, *, show_extra=False):
    for name in sorted(expected - installed):
        drift(f"Missing {label}: {name}")
    if show_extra:
        for name in sorted(installed - expected):
            drift(f"Unlisted {label}: {name}")

xdg_state_home = os.environ.get("XDG_STATE_HOME")
skill_lock_dir = Path(xdg_state_home) / "skills" if xdg_state_home else home / ".agents"
skill_lock = config_json(skill_lock_dir / ".skill-lock.json")
agy_mcp_config = config_json(home / ".gemini/config/mcp_config.json")
claude_plugins = cli_json("claude", "plugin", "list", "--json")
expected_codex_plugins = {args[0] for args in documented("codex plugin add ")} | text_to_cad_plugins
codex_marketplaces = sorted(
    {
        plugin.rsplit("@", 1)[1]
        for plugin in expected_codex_plugins
        if "@" in plugin and plugin.rsplit("@", 1)[1]
    }
)
codex_plugins = [
    plugin
    for marketplace in codex_marketplaces
    for plugin in cli_json(
        "codex", "plugin", "list", "--json", "-m", marketplace
    ).get("installed", [])
]
agy_plugins = cli_json("agy", "plugin", "list", "--json")
codex_servers = cli_json("codex", "mcp", "list", "--json")
gh_extensions = {
    parts[1]
    for line in cli_output("gh", "extension", "list").splitlines()
    if len(parts := line.split("\t")) >= 2 and parts[1]
}

expected_skills = {name for args in documented("npx skills add ")
                   for name in args[args.index("--skill") + 1:]}
locked_skills = set(skill_lock.get("skills", {}))
report("skill", expected_skills, locked_skills, show_extra=True)

skills_to_check = (expected_skills & locked_skills) | {"impeccable", "playwright-cli"}
for harness, skill_dir in (("Codex/Antigravity", ".agents/skills"), ("Claude Code", ".claude/skills")):
    present = {name for name in skills_to_check
               if (home / skill_dir / name / "SKILL.md").is_file()}
    report(f"{harness} skill", skills_to_check, present)

claude_user_plugins = {
    p["id"]: p
    for p in claude_plugins
    if p["scope"] == "user"
    and p["enabled"]
    and not p["id"].endswith("@builtin")
}
agy_enabled_plugins = {
    p["name"]: p for p in agy_plugins if p.get("enabled")
}

report("Claude Code plugin",
       {args[0] for args in documented("claude plugin install ")} | text_to_cad_plugins,
       set(claude_user_plugins), show_extra=True)
report("Codex plugin", expected_codex_plugins,
       {p["pluginId"] for p in codex_plugins if p.get("enabled")})
report("Antigravity plugin",
       {"compound-engineering"} | ({"text-to-cad"} if text_to_cad else set()),
       set(agy_enabled_plugins))

for server in ("typescript-language-server", "pyright-langserver"):
    if not shutil.which(server):
        drift(f"Missing language server: {server}")

if not shutil.which("playwright-cli"):
    drift("Missing Playwright CLI: playwright-cli")
# On macOS the CLI uses the installed Google Chrome, so only Linux needs the config file.
if sys.platform == "linux":
    playwright_config = config_json(home / ".playwright/cli.config.json")
    if (playwright_config.get("browser") or {}).get("browserName") != "chromium":
        drift("Playwright CLI: expected browserName chromium in .playwright/cli.config.json")

claude_ce = claude_user_plugins.get("compound-engineering@compound-engineering-plugin")
agy_ce = agy_enabled_plugins.get("compound-engineering")
if claude_ce and agy_ce:
    agy_version = agy_ce.get("version")
    claude_version = claude_ce.get("version")
    if not agy_version or not claude_version or agy_version != claude_version:
        drift(
            f"Antigravity plugin version mismatch: compound-engineering "
            f"({agy_version or 'unknown'}) != Claude Code ({claude_version or 'unknown'})"
        )

expected_claude_mcp = {args[1] for args in documented("claude mcp add --scope user --transport ")}
# Orca runs Claude Code with each registered account's profile home (its directory
# holds profile.json) as CLAUDE_CONFIG_DIR, so each home has its own user MCP servers.
claude_homes = [(home, "Claude Code MCP server")] + [
    (profile.parent / "home", f"Claude Code MCP server (Orca profile {profile.parent.name[:8]})")
    for orca in (".config/orca", "Library/Application Support/orca")  # Linux, macOS
    for profile in sorted(home.glob(f"{orca}/claude-profiles/*/profile.json"))
    if profile.is_file()
]
for claude_home, label in claude_homes:
    claude_config = config_json(claude_home / ".claude.json")
    report(label, expected_claude_mcp, set(claude_config.get("mcpServers", {})))
for error in codex_mcp_errors(codex_servers):
    drift(error)
for error in agy_mcp_errors(agy_mcp_config):
    drift(error)
report("gh extension",
       {args[0] for args in documented("gh extension install ")},
       gh_extensions)
raise SystemExit(1 if drifted else 0)
