- `scripts/check-machine-setup.py` now parses documented `--header` and `-H`
  flags from `agy mcp add` commands in `MACHINE-SETUP.md` and validates them
  case-insensitively against Antigravity's `mcp_config.json` (including
  PostHog's `x-posthog-mcp-consumer` header) without printing header values.
