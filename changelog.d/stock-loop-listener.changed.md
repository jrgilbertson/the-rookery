- Machine setup now wakes agents on Linux with Impeccable's own `loop listen`,
  run as one user service for Claude Code, Codex, and Antigravity. Loop question
  keys end with the Orca chat ID so each answer reaches the chat that asked. If
  you installed the earlier Antigravity hook, remove the `impeccable-loop` block
  from Antigravity's `hooks.json` and delete the `impeccable-loop-agy-hook`
  script.
