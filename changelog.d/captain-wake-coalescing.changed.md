- `repo-captain` sends one wake per batch of pull-request changes instead of
  queuing another every 3 minutes behind a long wake. The detached wake loop
  skips a delta wake while an unclaimed `pr-delta.json` already has one queued
  or running, and still sends when the Captain claimed that file during the
  poll or the last send failed. Heartbeat and sweep wakes are unchanged.
