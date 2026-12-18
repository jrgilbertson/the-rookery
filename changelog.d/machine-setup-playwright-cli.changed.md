- `MACHINE-SETUP.md` now installs Microsoft's Playwright CLI and its skill on
  Linux and macOS instead of the Playwright MCP plugin and server.
  `scripts/check-machine-setup.py` reports a machine that is missing
  `playwright-cli` or its skill or, on Linux, the config file that selects
  Chromium.
- `scripts/check-machine-setup.py` now finds registered Orca Claude profiles in
  their macOS location as well as the Linux one.
- `MACHINE-SETUP.md` now lists the Impeccable MCP server for Claude Code, so the
  check names the default home and each Orca Claude profile that lacks it.
