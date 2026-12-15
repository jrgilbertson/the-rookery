- `repo-captain` again says in its always-read instructions to end each wake
  with every command finished, and why: while a turn stays open, Orca holds
  the operator's messages and Loop answers. It names `gh run watch`,
  `gh pr checks --watch` and `gh event listen` as waits to leave to a later
  wake. A workflow run the Captain started, such as a release, now keeps the
  wake timer and its 30-minute heartbeat running until it finishes. A Captain
  that ran these watches in Antigravity kept its turn open for hours.
