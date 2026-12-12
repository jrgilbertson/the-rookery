- `repo-captain` no longer falls back to an Antigravity cron or another
  harness's own timer when the detached wake loop cannot start. The Captain
  reports the failure in that wake's reply and asks the operator through Loop
  to wake it by hand, and `state.md` no longer records a timer ID.
- The Captain no longer rewrites the ownership line on its own worker's pull
  request. It amends the brief and sends the pull request back to the worker.
- The per-machine routing CSV is gone. Lasting routing words become a
  `Routing override` in `state.md` with no expiry, cleared when the operator
  lifts it.
- A running worker no longer keeps the Captain's 30-minute heartbeat, because
  Orca wakes the Captain on the worker's `worker_done`, questions and stop
  escalations.
- The Captain no longer combines screenshots for a verdict card. The UI
  Executor delivers one side-by-side image within Loop's limits.
- The one-time upgrade steps that moved older Captain state and cards from an
  older Loop sender are gone, now that every live Captain has upgraded. A
  card is the Captain's only when its key has the charter's prefix.
- The two superseded repo-captain eval records from 2026-11-25 are deleted.
  The eval README still links to them at a pinned commit.
