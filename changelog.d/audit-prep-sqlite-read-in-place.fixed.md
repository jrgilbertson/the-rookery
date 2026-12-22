- `scripts/sessions-audit/audit_prep.py` reads Orca session journals and
  Antigravity summaries in place, read-only, instead of copying each database
  into `--out/.sqlite-snap/`. A live multi-gigabyte journal no longer fills the
  disk or yields a torn copy. Locked databases and incomplete WAL files are
  reported as unread, and source directories gain no files.
