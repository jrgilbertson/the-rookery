- `repo-captain` ships `scripts/default-branch.py`, two read-only checks
  adapted from Compound Engineering's `afg` skill. `gate` is a red-main lock:
  while the default branch has a failed check, the Captain merges or enqueues
  only the repair (a head that contains the red tip and passes every check
  that failed there), whoever broke it, and dispatches one when none is open.
  `landed` is the closing-evidence check: the Captain closes already-done work
  only once the cited commit is on the default branch or the cited pull
  request merged into it, not into a stack parent.
