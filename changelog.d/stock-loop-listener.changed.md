- Machine setup now wakes agents on Linux with Impeccable's own `loop listen`,
  run as one user service for Claude Code, Codex, and Antigravity. Loop question
  keys end with the Orca chat ID so each answer reaches the chat that asked. If
  you installed the earlier Antigravity hook, first answer any open cards, or
  withdraw and repost them with the new key ending, because the listener cannot
  wake a chat for an old key. Then remove the `impeccable-loop` block from
  Antigravity's `hooks.json` and delete the `impeccable-loop-agy-hook` script.
