#!/usr/bin/env python3
"""Run scripts/check-machine-setup.py against offline MCP fixtures."""

import json
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[2]
DOCUMENT = (REPOSITORY / "MACHINE-SETUP.md").read_text()
SCRIPT = REPOSITORY / "scripts/check-machine-setup.py"
DIRECTORY = "/tmp/playwright-mcp"
HEADER = "x-posthog-mcp-consumer"
TEXT_TO_CAD_INSTALL = "curl -fsSL https://texttocad.dev/install.sh | sh"
# Keep the shipped Codex examples intact and omit servers outside this fixture.
CODEX_SECTION = DOCUMENT.split("## Codex MCP servers\n", 1)[1].split("\n## ", 1)[0]
MANIFEST = "\n".join(
    line for line in CODEX_SECTION.splitlines()
    if not line.startswith("codex mcp add ")
    or line.startswith(("codex mcp add playwright ", "codex mcp add posthog "))
)
ANTIGRAVITY_SECTION = DOCUMENT.split("## Antigravity MCP servers\n", 1)[1].split("\n## ", 1)[0]


class MachineSetupTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "MACHINE-SETUP.md").write_text(MANIFEST)
        for harness in (".agents", ".claude"):
            skill = self.root / harness / "skills/impeccable/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.touch()
        self.bin = self.root / "bin"
        self.bin.mkdir()
        for cli, output in {
            "claude": "[]",
            "agy": json.dumps([{"name": "compound-engineering", "enabled": True}]),
            "gh": "",
            "typescript-language-server": "",
            "pyright-langserver": "",
        }.items():
            self.stub_cli(cli, output)

    def stub_cli(self, name, output, *, plugins=None):
        """Print ``output``; with ``plugins``, answer ``plugin list`` of each marketplace key."""
        cases = "".join(
            f"  'plugin list --json -m {marketplace}') printf '%s\\n' {shlex.quote(listed)} ;;\n"
            for marketplace, listed in (plugins or {}).items()
        )
        cli = self.bin / name
        cli.write_text(
            f"#!/bin/sh\ncase \"$*\" in\n{cases}"
            f"  *) printf '%s\\n' {shlex.quote(output)} ;;\nesac\n"
        )
        cli.chmod(0o755)

    def write_agy_mcp_config(self, servers):
        config = self.root / ".gemini/config/mcp_config.json"
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(json.dumps({"mcpServers": servers}))

    def check_machine(
        self, args, *, command="npx", headers=None, posthog_enabled=True, expected_error="",
        script=SCRIPT, cwd=None, codex_plugins=None,
    ):
        servers = [
            {
                "name": "playwright",
                "enabled": True,
                "transport": {"type": "stdio", "command": command, "args": args},
            },
            {
                "name": "posthog",
                "enabled": posthog_enabled,
                "transport": {
                    "type": "streamable_http",
                    "url": "https://example.invalid/mcp",
                    "http_headers": headers,
                },
            },
        ]
        self.stub_cli("codex", json.dumps(servers), plugins=codex_plugins)
        result = subprocess.run(
            [sys.executable, str(script)], text=True, capture_output=True,
            cwd=cwd or self.root, env={"HOME": str(self.root), "PATH": str(self.bin)}, timeout=10,
        )
        self.assertEqual(result.returncode, 1 if expected_error else 0)
        # Compare the entire diagnostic without echoing header values on failure.
        expected_stdout = expected_error + "\n" if expected_error else ""
        self.assertTrue(result.stdout == expected_stdout, "unexpected machine check output")
        self.assertTrue(result.stderr == "", "unexpected machine check stderr")

    def test_valid_settings(self):
        for command, args, header in (
            ("npx", ["@playwright/mcp@latest", "--output-dir", DIRECTORY], HEADER),
            ("pnpm", ["--silent", "dlx", "@playwright/mcp", "--output-dir=" + DIRECTORY], HEADER.upper()),
            ("playwright-mcp", ["--output-dir=/elsewhere", "--output-dir", DIRECTORY], HEADER),
        ):
            with self.subTest(command=command):
                self.check_machine(args, command=command, headers={header: "plugin-learn"})

    def test_playwright_drift(self):
        for args in (
            [],
            ["--output-dir", "/elsewhere"],
            ["--output-dir", DIRECTORY, "--output-dir=/elsewhere"],
            ["--output-dir", DIRECTORY, "--output-dir", "/elsewhere"],
            ["--output-dir", DIRECTORY, "--output-dir"],
        ):
            with self.subTest(args=args):
                self.check_machine(
                    ["@playwright/mcp@latest", *args], headers={HEADER: "plugin-learn"},
                    expected_error=f"Codex MCP server playwright: expected --output-dir {DIRECTORY}",
                )

    def test_expected_values_follow_the_manifest(self):
        manifest = MANIFEST.replace(DIRECTORY, "/tmp/custom-output").replace("plugin-learn", "fixture")
        (self.root / "MACHINE-SETUP.md").write_text(manifest)
        self.check_machine(["@playwright/mcp", "--output-dir", "/tmp/custom-output"],
                           headers={HEADER: "fixture"})

    def test_manifest_falls_back_to_repository_root(self):
        # Install the script in the fixture repository and run it from a directory
        # without a manifest, so only the fallback can find the fixture's values.
        script = self.root / "scripts/check-machine-setup.py"
        script.parent.mkdir()
        shutil.copy2(SCRIPT, script)
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        manifest = MANIFEST.replace(DIRECTORY, "/tmp/custom-output")
        (self.root / "MACHINE-SETUP.md").write_text(manifest)
        self.check_machine(["@playwright/mcp", "--output-dir", "/tmp/custom-output"],
                           headers={HEADER: "plugin-learn"}, script=script, cwd=elsewhere)

    def test_disabled_posthog(self):
        self.check_machine(["@playwright/mcp", "--output-dir", DIRECTORY], posthog_enabled=False,
                           expected_error="Missing Codex MCP server: posthog")

    def test_posthog_drift_keeps_header_values_private(self):
        unrelated = {"Authorization": "unrelated-fixture-marker"}
        for headers in (
            None,
            unrelated,
            {**unrelated, HEADER: "unexpected-fixture-marker"},
            {HEADER: "plugin-learn", HEADER.upper(): "unexpected-fixture-marker"},
        ):
            with self.subTest(keys=list(headers or {})):
                self.check_machine(
                    ["@playwright/mcp@latest", "--output-dir", DIRECTORY], headers=headers,
                    expected_error=f"Codex MCP server posthog: missing or incorrect {HEADER} header",
                )

    def antigravity_servers(self, *, posthog_entry=None):
        servers: dict[str, object] = {
            name: {"serverUrl": f"https://{name}.example.invalid/mcp"}
            for name in ("linear", "posthog", "livekit-cloud", "livekit-docs")
        }
        servers["posthog"] = (
            {"serverUrl": "https://posthog.example.invalid/mcp", "headers": {HEADER: "plugin-learn"}}
            if posthog_entry is None
            else posthog_entry
        )
        servers["shadcn"] = {"command": "npx", "args": ["shadcn@latest", "mcp"]}
        servers["local-extra"] = {"command": "local-extra"}
        return servers

    def test_antigravity_mcp_servers_follow_the_manifest(self):
        lines = ANTIGRAVITY_SECTION.splitlines()
        for line in (
            "agy mcp add livekit-cloud https://api.livekit.cloud/mcp",
            "agy mcp add livekit-docs https://docs.livekit.io/mcp",
            "agy mcp add shadcn npx shadcn@latest mcp",
        ):
            self.assertIn(line, lines)
        (self.root / "MACHINE-SETUP.md").write_text(MANIFEST + "\n" + ANTIGRAVITY_SECTION)
        # Antigravity stores HTTP servers under serverUrl and stdio servers under command.
        servers = self.antigravity_servers()
        settings = {"args": ["@playwright/mcp", "--output-dir", DIRECTORY],
                    "headers": {HEADER: "plugin-learn"}}
        with self.subTest(registered="all"):
            self.write_agy_mcp_config(servers)
            self.check_machine(**settings)
        with self.subTest(registered="some"):
            livekit_cloud = servers["livekit-cloud"]
            assert isinstance(livekit_cloud, dict)
            livekit_cloud["disabled"] = True
            del servers["shadcn"]
            self.write_agy_mcp_config(servers)
            self.check_machine(
                **settings, expected_error="\n".join((
                    "Missing Antigravity MCP server: livekit-cloud",
                    "Missing Antigravity MCP server: shadcn",
                )),
            )

    def test_antigravity_posthog_header_accepts_case_insensitive_keys(self):
        (self.root / "MACHINE-SETUP.md").write_text(MANIFEST + "\n" + ANTIGRAVITY_SECTION)
        settings = {"args": ["@playwright/mcp", "--output-dir", DIRECTORY],
                    "headers": {HEADER: "plugin-learn"}}
        for key in (HEADER, HEADER.upper()):
            with self.subTest(key=key):
                servers = self.antigravity_servers(posthog_entry={
                    "serverUrl": "https://posthog.example.invalid/mcp",
                    "headers": {key: "plugin-learn"},
                })
                self.write_agy_mcp_config(servers)
                self.check_machine(**settings)

    def test_antigravity_posthog_drift_keeps_header_values_private(self):
        (self.root / "MACHINE-SETUP.md").write_text(MANIFEST + "\n" + ANTIGRAVITY_SECTION)
        settings = {"args": ["@playwright/mcp", "--output-dir", DIRECTORY],
                    "headers": {HEADER: "plugin-learn"}}
        unrelated = {"Authorization": "unrelated-fixture-marker"}
        cases: list[tuple[str, object]] = [
            ("omitted", {"serverUrl": "https://posthog.example.invalid/mcp"}),
            ("null-headers", {"serverUrl": "https://posthog.example.invalid/mcp", "headers": None}),
            ("list-headers", {"serverUrl": "https://posthog.example.invalid/mcp", "headers": ["bad"]}),
            ("str-headers", {"serverUrl": "https://posthog.example.invalid/mcp", "headers": "bad"}),
            ("unrelated", {"serverUrl": "https://posthog.example.invalid/mcp", "headers": unrelated}),
            ("wrong-value", {
                "serverUrl": "https://posthog.example.invalid/mcp",
                "headers": {**unrelated, HEADER: "unexpected-fixture-marker"},
            }),
            ("unhashable-value", {
                "serverUrl": "https://posthog.example.invalid/mcp",
                "headers": {HEADER: ["unexpected-fixture-marker"]},
            }),
            ("conflicting-case", {
                "serverUrl": "https://posthog.example.invalid/mcp",
                "headers": {HEADER: "plugin-learn", HEADER.upper(): "unexpected-fixture-marker"},
            }),
            ("null-server", None),
        ]
        for label, posthog_entry in cases:
            with self.subTest(case=label):
                servers = self.antigravity_servers()
                servers["posthog"] = posthog_entry
                self.write_agy_mcp_config(servers)
                self.check_machine(
                    **settings,
                    expected_error=f"Antigravity MCP server posthog: missing or incorrect {HEADER} header",
                )

    def test_disabled_antigravity_posthog(self):
        (self.root / "MACHINE-SETUP.md").write_text(MANIFEST + "\n" + ANTIGRAVITY_SECTION)
        servers = self.antigravity_servers(posthog_entry={
            "serverUrl": "https://posthog.example.invalid/mcp",
            "disabled": True,
        })
        self.write_agy_mcp_config(servers)
        self.check_machine(
            ["@playwright/mcp", "--output-dir", DIRECTORY], headers={HEADER: "plugin-learn"},
            expected_error="Missing Antigravity MCP server: posthog",
        )

    def test_antigravity_expected_header_follows_the_manifest(self):
        agy_section = ANTIGRAVITY_SECTION.replace("plugin-learn", "fixture")
        (self.root / "MACHINE-SETUP.md").write_text(MANIFEST + "\n" + agy_section)
        settings = {"args": ["@playwright/mcp", "--output-dir", DIRECTORY],
                    "headers": {HEADER: "plugin-learn"}}
        with self.subTest(value="fixture"):
            self.write_agy_mcp_config(self.antigravity_servers(posthog_entry={
                "serverUrl": "https://posthog.example.invalid/mcp",
                "headers": {HEADER: "fixture"},
            }))
            self.check_machine(**settings)
        with self.subTest(value="plugin-learn"):
            self.write_agy_mcp_config(self.antigravity_servers(posthog_entry={
                "serverUrl": "https://posthog.example.invalid/mcp",
                "headers": {HEADER: "plugin-learn"},
            }))
            self.check_machine(
                **settings,
                expected_error=f"Antigravity MCP server posthog: missing or incorrect {HEADER} header",
            )

    def test_antigravity_header_flag_variants(self):
        settings = {"args": ["@playwright/mcp", "--output-dir", DIRECTORY],
                    "headers": {HEADER: "plugin-learn"}}
        cases = [
            (
                "short-H",
                f'agy mcp add -H "{HEADER}: plugin-learn" posthog https://example.invalid/mcp',
                "posthog",
                HEADER,
                {HEADER: "plugin-learn"},
                {HEADER: "unexpected-fixture-marker"},
            ),
            (
                "long-equals",
                f"agy mcp add --header={HEADER}:plugin-learn posthog https://example.invalid/mcp",
                "posthog",
                HEADER,
                {HEADER: "plugin-learn"},
                {HEADER: "unexpected-fixture-marker"},
            ),
            (
                "short-equals",
                f"agy mcp add -H={HEADER}:plugin-learn posthog https://example.invalid/mcp",
                "posthog",
                HEADER,
                {HEADER: "plugin-learn"},
                {HEADER: "unexpected-fixture-marker"},
            ),
            (
                "colon-in-value",
                'agy mcp add --header "x-custom: a:b" custom https://example.invalid/mcp',
                "custom",
                "x-custom",
                {"x-custom": "a:b"},
                {"x-custom": "a"},
            ),
        ]
        for label, line, server_name, header_name, valid_headers, wrong_headers in cases:
            (self.root / "MACHINE-SETUP.md").write_text(MANIFEST + "\n```bash\n" + line + "\n```\n")
            with self.subTest(case=label, state="valid"):
                self.write_agy_mcp_config({
                    server_name: {"serverUrl": "https://example.invalid/mcp", "headers": valid_headers},
                })
                self.check_machine(**settings)
            with self.subTest(case=label, state="drift"):
                self.write_agy_mcp_config({
                    server_name: {"serverUrl": "https://example.invalid/mcp", "headers": wrong_headers},
                })
                self.check_machine(
                    **settings,
                    expected_error=f"Antigravity MCP server {server_name}: missing or incorrect {header_name} header",
                )

        multi_line = 'agy mcp add --header "x-first: one" -H "x-second: two" multi https://example.invalid/mcp'
        (self.root / "MACHINE-SETUP.md").write_text(MANIFEST + "\n```bash\n" + multi_line + "\n```\n")
        with self.subTest(case="multiple-headers", state="valid"):
            self.write_agy_mcp_config({
                "multi": {"serverUrl": "https://example.invalid/mcp", "headers": {"x-first": "one", "x-second": "two"}},
            })
            self.check_machine(**settings)
        with self.subTest(case="multiple-headers", state="drift"):
            self.write_agy_mcp_config({
                "multi": {"serverUrl": "https://example.invalid/mcp", "headers": {"x-first": "wrong"}},
            })
            self.check_machine(
                **settings,
                expected_error="\n".join((
                    "Antigravity MCP server multi: missing or incorrect x-first header",
                    "Antigravity MCP server multi: missing or incorrect x-second header",
                )),
            )

    def test_antigravity_malformed_header_fails_closed(self):
        self.stub_cli("codex", json.dumps([
            {
                "name": "playwright",
                "enabled": True,
                "transport": {"type": "stdio", "command": "npx", "args": ["@playwright/mcp", "--output-dir", DIRECTORY]},
            },
            {
                "name": "posthog",
                "enabled": True,
                "transport": {
                    "type": "streamable_http",
                    "url": "https://example.invalid/mcp",
                    "http_headers": {HEADER: "plugin-learn"},
                },
            },
        ]))
        self.write_agy_mcp_config(self.antigravity_servers())
        for label, line, secret_marker in (
            ("missing-colon", 'agy mcp add --header "secret-without-colon" posthog https://example.invalid/mcp', "secret-without-colon"),
            ("empty-name", 'agy mcp add --header ":secret-empty-name" posthog https://example.invalid/mcp', "secret-empty-name"),
            ("missing-arg", "agy mcp add --header", None),
            ("missing-server-name", 'agy mcp add --header "x-test: secret-missing-name"', "secret-missing-name"),
            ("missing-type-before-header", 'agy mcp add --type --header "x-secret: secret-after-missing-type" posthog https://example.invalid/mcp', "secret-after-missing-type"),
            ("missing-env-before-header", 'agy mcp add -e -H "x-secret: secret-after-missing-env" posthog https://example.invalid/mcp', "secret-after-missing-env"),
        ):
            with self.subTest(case=label):
                (self.root / "MACHINE-SETUP.md").write_text(MANIFEST + "\n```bash\n" + line + "\n```\n")
                result = subprocess.run(
                    [sys.executable, str(SCRIPT)], text=True, capture_output=True,
                    cwd=self.root, env={"HOME": str(self.root), "PATH": str(self.bin)}, timeout=10,
                )
                self.assertNotEqual(result.returncode, 0)
                if secret_marker:
                    self.assertNotIn(secret_marker, result.stdout)
                    self.assertNotIn(secret_marker, result.stderr)

    def test_repeated_antigravity_server_reports_missing_once(self):
        lines = [
            f'agy mcp add --header "{HEADER}: plugin-learn" posthog https://example.invalid/mcp',
            "agy mcp add posthog https://example.invalid/mcp",
        ]
        (self.root / "MACHINE-SETUP.md").write_text(
            MANIFEST + "\n```bash\n" + "\n".join(lines) + "\n```\n"
        )
        self.write_agy_mcp_config({})
        self.check_machine(
            ["@playwright/mcp", "--output-dir", DIRECTORY], headers={HEADER: "plugin-learn"},
            expected_error="Missing Antigravity MCP server: posthog",
        )

    def test_text_to_cad_installer_expects_its_plugins(self):
        # The installer line, not the script, decides whether text-to-cad's plugins are expected.
        self.assertIn(TEXT_TO_CAD_INSTALL, DOCUMENT.splitlines())
        (self.root / "MACHINE-SETUP.md").write_text(
            MANIFEST + "\n```bash\n" + TEXT_TO_CAD_INSTALL + "\n```\n"
        )
        plugin = "text-to-cad@earthtojake"
        settings = {"args": ["@playwright/mcp", "--output-dir", DIRECTORY],
                    "headers": {HEADER: "plugin-learn"}}
        installed = {"earthtojake": json.dumps({"installed": [{"pluginId": plugin, "enabled": True}]})}
        with self.subTest(installed=True):
            self.stub_cli("claude", json.dumps([{"id": plugin, "scope": "user", "enabled": True}]))
            self.stub_cli("agy", json.dumps([
                {"name": "compound-engineering", "enabled": True},
                {"name": "text-to-cad", "enabled": True},
            ]))
            self.check_machine(**settings, codex_plugins=installed)
        with self.subTest(installed=False):
            self.stub_cli("claude", "[]")
            self.stub_cli("agy", json.dumps([{"name": "compound-engineering", "enabled": True}]))
            self.check_machine(
                **settings, codex_plugins={"earthtojake": json.dumps({"installed": []})},
                expected_error="\n".join((
                    f"Missing Claude Code plugin: {plugin}",
                    f"Missing Codex plugin: {plugin}",
                    "Missing Antigravity plugin: text-to-cad",
                )),
            )

    def test_text_to_cad_plugin_is_unlisted_without_its_installer(self):
        self.stub_cli("claude", json.dumps(
            [{"id": "text-to-cad@earthtojake", "scope": "user", "enabled": True}]
        ))
        self.check_machine(
            ["@playwright/mcp", "--output-dir", DIRECTORY], headers={HEADER: "plugin-learn"},
            expected_error="Unlisted Claude Code plugin: text-to-cad@earthtojake",
        )

    def write_claude_mcp_manifest(self):
        lines = [
            "claude mcp add --scope user --transport http livekit-cloud https://api.livekit.cloud/mcp",
            "claude mcp add --scope user --transport http livekit-docs https://docs.livekit.io/mcp",
        ]
        for line in lines:
            self.assertIn(line, DOCUMENT.splitlines())
        (self.root / "MACHINE-SETUP.md").write_text(
            MANIFEST + "\n```bash\n" + "\n".join(lines) + "\n```\n"
        )

    def write_orca_profile(self, profile_id, servers, *, registered=True):
        """Create an Orca Claude profile; ``servers=None`` leaves out its .claude.json."""
        profile = self.root / ".config/orca/claude-profiles" / profile_id
        (profile / "home").mkdir(parents=True)
        if registered:
            (profile / "profile.json").write_text("{}")
        if servers is not None:
            (profile / "home/.claude.json").write_text(
                json.dumps({"mcpServers": {name: {} for name in servers}})
            )

    def test_claude_mcp_servers_follow_the_manifest(self):
        self.write_claude_mcp_manifest()
        (self.root / ".claude.json").write_text(
            json.dumps({"mcpServers": {"livekit-cloud": {}, "livekit-docs": {}}})
        )
        self.check_machine(["@playwright/mcp", "--output-dir", DIRECTORY],
                           headers={HEADER: "plugin-learn"})

    def test_claude_mcp_servers_in_each_orca_profile(self):
        self.write_claude_mcp_manifest()
        (self.root / ".claude.json").write_text(json.dumps({"mcpServers": {"livekit-docs": {}}}))
        # Created out of sorted order; the output follows the sorted profile paths.
        self.write_orca_profile("cccccccc-0000-0000-0000-000000000003", ["livekit-docs"])
        self.write_orca_profile("bbbbbbbb-0000-0000-0000-000000000002",
                                ["livekit-cloud", "livekit-docs"])
        self.write_orca_profile("aaaaaaaa-0000-0000-0000-000000000001", None)
        # A registered profile Orca has not started yet has no home directory.
        unstarted = self.root / ".config/orca/claude-profiles/dddddddd-0000-0000-0000-000000000004"
        unstarted.mkdir(parents=True)
        (unstarted / "profile.json").write_text("{}")
        # An orphan without profile.json is skipped, even when it shares a registered prefix.
        self.write_orca_profile("aaaaaaaa-ffff-0000-0000-000000000000", [], registered=False)
        (self.root / ".config/orca/claude-profiles/selected-host").write_text("fixture")
        self.check_machine(
            ["@playwright/mcp", "--output-dir", DIRECTORY], headers={HEADER: "plugin-learn"},
            expected_error="\n".join((
                "Missing Claude Code MCP server: livekit-cloud",
                "Missing Claude Code MCP server (Orca profile aaaaaaaa): livekit-cloud",
                "Missing Claude Code MCP server (Orca profile aaaaaaaa): livekit-docs",
                "Missing Claude Code MCP server (Orca profile cccccccc): livekit-cloud",
                "Missing Claude Code MCP server (Orca profile dddddddd): livekit-cloud",
                "Missing Claude Code MCP server (Orca profile dddddddd): livekit-docs",
            )),
        )

    def test_missing_gh_extension(self):
        line = "gh extension install github/gh-stack"
        self.assertIn(line, DOCUMENT.splitlines())
        (self.root / "MACHINE-SETUP.md").write_text(MANIFEST + "\n```bash\n" + line + "\n```\n")
        self.check_machine(
            ["@playwright/mcp", "--output-dir", DIRECTORY], headers={HEADER: "plugin-learn"},
            expected_error="Missing gh extension: github/gh-stack",
        )

    def test_missing_language_server(self):
        (self.bin / "pyright-langserver").unlink()
        self.check_machine(
            ["@playwright/mcp", "--output-dir", DIRECTORY], headers={HEADER: "plugin-learn"},
            expected_error="Missing language server: pyright-langserver",
        )


if __name__ == "__main__":
    unittest.main()
