- `repo-captain` no longer wakes itself about 3 minutes after posting its own
  `Fleet:` receipts. `scripts/pr-check.py` skips top-level comments that start
  with `Fleet:` when it picks the operator's newest comment, so a `Verdict:`
  or any other operator comment still wakes the Captain. Comment bodies are
  read only for that check and never written to `$state`. The open pull
  request window also grows from 20 to 50, so a repository with up to 50 open
  pull requests keeps per-PR deltas instead of falling back to a truncation
  episode.
