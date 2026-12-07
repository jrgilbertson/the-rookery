- `repo-captain` ships `scripts/default-branch.py`, read-only checks adapted
  from Compound Engineering's `afg` skill. `tip` and `gate` form a red-main
  lock: each wake, while the default branch has a failed check, the Captain
  merges or enqueues only the repair (the judged head, containing the red tip
  and passing every check that failed there), whoever broke it, dispatches one
  when none is open, and dequeues every other entry.
  `landed` is the closing-evidence check: the Captain closes already-done work
  only once the cited commit is on the default branch or the cited pull
  request merged into it, not into a stack parent.
