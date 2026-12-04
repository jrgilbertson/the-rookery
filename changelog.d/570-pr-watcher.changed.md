- `repo-captain` now polls GitHub every 3 minutes with a read-only
  `scripts/pr-check.py` snapshot differ and wakes the Captain only when pull
  request state moves (heads, merge state, merge queue, unresolved inline
  threads, changes requested, operator comments, post-merge CI), with a
  30-minute heartbeat while workers are active and a 2-hour sweep. The wake
  loop now serves chat Captains through `orca agent send`, the timer stays
  alive for open pull requests after `worker_done`, and a delta wake rereads
  only the pull requests that moved. Requires python3 3.9+.
