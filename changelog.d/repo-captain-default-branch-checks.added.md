- `repo-captain` ships `scripts/default-branch.py`, read-only checks adapted
  from Compound Engineering's `afg` skill. `tip` tells the Captain each wake
  whether the default branch has a failed check, so it dispatches one repair
  when none is open. `landed` is the closing-evidence check: the Captain closes
  already-done work only once the cited commit is on the default branch or the
  cited pull request merged into it, not into a stack parent.
