- Scoped the embedded `MACHINE-SETUP.md` verification script's Codex plugin
  query with per-marketplace `-m <marketplace>` flags derived from documented
  `codex plugin add` lines and added a 30-second timeout backstop to CLI
  subprocess checks, preventing 90-second hangs on remote marketplace fetches.
  Removed the stale Antigravity `.gemini/config/skills` check now that both
  Antigravity App and `agy` discover user-global skills natively from
  `.agents/skills`.
