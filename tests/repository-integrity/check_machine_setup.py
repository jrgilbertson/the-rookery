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
# Keep the shipped Codex examples intact and omit servers outside this fixture.
CODEX_SECTION = DOCUMENT.split("## Codex MCP servers\n", 1)[1].split("\n## ", 1)[0]
MANIFEST = "\n".join(
    line for line in CODEX_SECTION.splitlines()
    if not line.startswith("codex mcp add ")
    or line.startswith(("codex mcp add playwright ", "codex mcp add posthog "))
)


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

    def stub_cli(self, name, output):
        cli = self.bin / name
        cli.write_text("#!/bin/sh\nprintf '%s\\n' " + shlex.quote(output) + "\n")
        cli.chmod(0o755)

    def check_machine(
        self, args, *, command="npx", headers=None, posthog_enabled=True, expected_error="",
        script=SCRIPT, cwd=None,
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
        self.stub_cli("codex", json.dumps(servers))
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


if __name__ == "__main__":
    unittest.main()
