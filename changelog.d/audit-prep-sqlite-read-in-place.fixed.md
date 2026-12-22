- `scripts/sessions-audit/audit_prep.py` reads Orca session journals and
  Antigravity summaries in place, read-only, instead of copying each database
  into `--out/.sqlite-snap/`. A live multi-gigabyte journal no longer fills the
  disk or yields a torn copy. Locked databases and incomplete WAL files are
  reported as unread. A closed database gains no files; if the last writer of a
  live one closes mid-read, SQLite may leave `-wal` and `-shm` files beside it
  until the next writer closes.
