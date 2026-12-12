- `repo-captain` holds worker starts and retries on its own host, other than
  planning, while that host's 1-minute load is at or above its CPU count, read
  fresh by the new `scripts/host-load.py`, so a resized or shared host needs
  no edit. It asks on Loop about each charter rule that changes a skill
  default, reposting a card only when the rule changed since its last answer,
  and it reconciles every stopped worker, retrying or reporting it. Because
  the operator or Orca can restart a worker elsewhere, it rereads the original
  before a retry and keeps only one publisher per brief. It releases workers
  that would only wait instead of parking them, gives a heads-up when it holds
  a step on a condition it chose, keeps host numbers out of briefs, asks for a
  default-branch merge in a rework brief only for a conflict or a fix found
  only there, recaps idle sessions on one card that it reposts only when the
  list changes, and treats a worker's message as a wake.
