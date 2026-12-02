- `reviewing-prs` ends a round with a short text summary, building no page,
  and deletes the round's temporary directory, when no open pull request is
  held, unclassified, or requesting the operator's review, no recent merge
  went through without the operator or changed after the verdict, and no
  in-flight or dependency-bot diff meets a hold test, unless the operator asks
  for a full page or audit. Its unsandboxed parent now pre-fetches a compact
  excerpt of each failing GitHub Actions log (`gh run view --log-failed`) for
  the read-only diff readers. Untouched dependency-bot and in-flight pull
  requests that do not request the operator's review no longer keep a round
  open or trigger a request to reload the page, while a confirmed verdict that
  fails to post keeps the round's files for a retry. Step 4 opens the page in
  the workspace's browser tool or the platform's opener.
