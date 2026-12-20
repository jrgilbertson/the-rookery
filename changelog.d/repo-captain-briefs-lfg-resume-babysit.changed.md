- `repo-captain` build briefs now get out of stock `lfg`'s way at both ends.
  A planned leaf's brief now says that `ce-plan` resumes the given plan path
  in place and reports that same path, so no plan copy is written inside the
  repository, and that Captains never hash-lock that working file; the
  Captain's SHA-256 checks still cover the staged `$state/plans/` copy. The
  `lfg` rule now tells Executors to stay through `ce-babysit-pr` until CI and
  initial review settle (and, on an `lfg` run, until `lfg` reaches DONE),
  overriding Orca's startup note to send `worker_done` while CI or a review is
  pending. Before, briefs that
  locked the plan's hash paused builds at `lfg`'s first step, and Executors
  that followed Orca's note exited while a check was still running.
