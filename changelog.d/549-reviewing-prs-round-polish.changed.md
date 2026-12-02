- `reviewing-prs` ends a round with a short text summary, building no page,
  when no open pull request is held or unclassified and no recent merge went
  through without the operator or changed after the verdict, as long as no
  in-flight or dependency-bot diff meets a hold test, unless the operator
  asks for a full page or audit. Its unsandboxed parent now
  pre-fetches a compact excerpt of each failing GitHub Actions log
  (`gh run view --log-failed`) for the read-only diff readers. Untouched
  dependency-bot and in-flight blocks no longer keep a round open or trigger a
  request to reload the page, and Step 4 opens the page in the workspace's
  browser tool or the platform's opener.
