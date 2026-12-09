- `repo-captain` sends one wake per batch of pull-request changes instead of
  queuing another every 3 minutes behind a long wake. The detached wake loop
  skips a delta wake while an unclaimed `pr-delta.json` already has one queued
  or running, and still sends when the Captain claimed that file during the
  poll or the last send failed. Heartbeat and sweep wakes are unchanged.
- Antigravity Captains now run the same detached wake loop as Claude Code and
  Codex instead of a standing 30-minute daemon cron beside it. The cron is
  armed only when no wake target exists or the loop cannot start, and a wake
  that confirms a running loop stops any leftover Captain cron.
