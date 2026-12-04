- `repo-captain` no longer wakes every 3 minutes while a live Executor works its
  own pull request. At each wake the Captain lists live workers' branches in
  `$state/ignore-branches`, and `scripts/pr-check.py` keeps same-repository
  pull requests on those branches out of the delta while still advancing its
  snapshot, so unlisting a branch after `worker_done` causes no catch-up wake.
  Merges, post-merge CI, fork pull requests, and every other pull request
  still wake the Captain.
