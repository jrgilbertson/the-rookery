- `repo-captain` now wakes the Captain only when pull request state moves. A
  read-only `scripts/pr-check.py` snapshot differ polls GitHub every 3 minutes
  and reports changed heads, merge state, merge queue entries, unresolved inline
  threads, requested changes, operator comments, and post-merge CI. A 30-minute
  heartbeat runs while a verdict card is open or an unadopted pull request
  awaits review, and a 2-hour sweep on its own clock always rereads everything,
  even when a delta arrives on the same poll. The wake loop now serves chat
  Captains through `orca agent send`, the timer stays alive for open pull
  requests after `worker_done`, and a delta wake rereads only the pull requests
  that moved. Requires python3 3.9+.
