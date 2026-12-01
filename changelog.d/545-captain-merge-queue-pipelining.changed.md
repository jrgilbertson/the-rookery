- `repo-captain` now pipelines ready pull requests in merge-queue
  repositories, enqueueing them concurrently and serializing one behind a
  queued entry only for a second database migration, a hard dependency, or a
  known textual conflict. Direct-merge repositories still merge one pull
  request at a time. `## Merging` is the single home for this rule, ejection
  handling, receipts, and post-merge labels, and `## Verdicts` now points to it.
