- The Sessions audit can be started by a launcher and reach its paired host
  through Herdr as well as Orca, and records the launcher's run ID in its full
  report. It now shows how each error-free session ended, names scheduled nights
  with no report, and lists answered Loop cards that no session has read. The
  new `scripts/sessions-audit/audit_prep.py check-card-reads` command checks one
  host for those reads and says when it could not search everything. `prepare`
  also reports Orca account folders it cannot read, and leaves out audit workers
  started through Herdr. The prompt has a new `<Loop workspaces to check>` value
  to fill in when you sync live `sessions-audit` jobs.
