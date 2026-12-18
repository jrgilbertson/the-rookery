- `repo-captain` now answers each worker's question before it ends its turn or,
  when the operator must decide, holds the worker with Orca's threaded "Asking
  the user" message and passes the operator's answer back as a reply. Before,
  the Captain posted the question to Loop and went idle, so Orca told the
  worker to decide for itself: one worker passed an approval gate 13 seconds
  later, and another had to be restarted. If the hold fails, the Captain stops
  the worker until the operator answers. Worker briefs now say that Orca's
  notice to decide alone is not an answer.
