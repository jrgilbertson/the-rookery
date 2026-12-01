- `repo-captain` now separates start-order blockers (shared files or
  migrations, or a missing API, type, schema, or component) from merge-order
  prerequisites. A leaf that waits only on merge order starts at once as a
  parked build: it implements, tests, reviews, and commits locally, then
  rebases, recounts, runs the full verify and browser gates, and opens its
  pull request after the prerequisite merges, with finishes paced through
  shared gates. Captains and Domain or Design Leads now ask, on every wake and
  wave start, which disjoint approved work can start now.
