- `scripts/check-machine-setup.py` now exits with status 1 whenever it prints
  drift. Before, only Codex MCP errors failed the run, so a missing skill,
  plugin, MCP server, language server, or `gh` extension printed a line and
  exited 0. It also checks Claude Code MCP servers in each registered Orca
  Claude profile home, where Orca's Claude Code sessions read them.
