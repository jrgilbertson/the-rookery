- `repo-captain` ships `scripts/merge-gate.py`, a read-only gate the Captain
  runs before every merge or enqueue. `check` allows a pull request only at
  its judged head, with a trusted `repo-captain` owner, every check the base
  branch requires passed, no conflict or unresolved review thread, no standing
  `request changes` verdict or newer malformed verdict comment, and the
  red-main lock satisfied, which moved here from `default-branch.py`. It names
  every reason it denies. `authority` answers the review contract's
  merge-authority test for a merged pull request and names the deciding
  comment.
