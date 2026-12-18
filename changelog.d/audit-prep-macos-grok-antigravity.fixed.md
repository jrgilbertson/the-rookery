- Fixed `scripts/sessions-audit/audit_prep.py prepare` coverage. It now finds
  macOS Orca stores and their session journal, current Orca Codex and Claude
  profile layouts, desktop Antigravity, and Grok `chat_history.jsonl` sessions.
  It excludes paired-host audit workers behind Orca's long worker preamble, and
  no longer reports an Antigravity conversation as unread when another store
  holds its transcript.
