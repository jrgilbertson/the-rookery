- Machine setup now wakes agents on Linux with Impeccable's own `loop listen`,
  run as one user service for Claude Code, Codex, and Antigravity. It replaces
  the custom Antigravity hook script. Loop question keys end with the Orca chat
  ID so each answer reaches the chat that asked.
