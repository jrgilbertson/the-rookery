- `repo-captain` is now accountable for every open pull request from a branch
  in its repository that has no trusted `Owner:` line, such as one another
  session opened. Before, the Captain never acted on those pull requests, so
  they could sit open with green checks and nobody's recommendation. Once its
  checks finish and its head has not moved since the previous wake, the
  Captain reviews it, holds it with a verdict card, adopts it by writing its
  `Owner:` line on a `merge` answer, and merges it as usual. On
  `request-changes` it posts its findings for the session that wrote it.
  Forks stay excluded.
- `pr-check.py` lists those pull requests in each delta's `ownerless`, so a
  delta wake reads them even when they did not move. Quiet wakes and the
  catch-up name the ones still waiting.
