- `repo-captain` makes a leaf wait only on a hard overlap: an API, type,
  schema, or component the other adds, the same database object, or two heavy
  rewrites of one file. Leaves that lightly share a file now start in
  parallel. Before enqueuing a migration that would no longer apply in order,
  the Captain renames it without changing its SQL and keeps the verdict when
  `scripts/migration-rename.py` confirms nothing else changed. A charter can
  pre-authorize a class of tooling change, and set a `Runway:` number of
  approved leaves the Captain keeps waiting by planning related leaves ahead,
  approved in one batch card checked by sha256.
