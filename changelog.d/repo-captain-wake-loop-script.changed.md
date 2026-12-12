- `repo-captain` starts, checks and stops its wake loop with one script,
  `scripts/wake-loop.py`, instead of a shell snippet the Captain pasted. The
  script finds the wake target, reports the loop, keeps one loop per Captain,
  and stops only processes that are wake loops. It replaces the old status
  script, and loops started from the old snippet keep running and are adopted.
- On Linux with a working `systemd-run --user`, the wake loop runs in its own
  user scope, so Orca evicting the Captain's chat no longer ends it. Elsewhere
  it starts as before.
