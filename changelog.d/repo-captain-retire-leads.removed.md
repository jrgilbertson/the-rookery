- `repo-captain` no longer has Domain or Design Leads. The Captain starts
  every Executor directly, so the grouping rule, the `leads/<name>.md` state
  file, Lead retirement, and the Lead teardown tier are gone, and the skill's
  `references/briefs-and-leads.md` is now `references/briefs.md`. New
  Executors start in their own top-level worktree instead of nesting under
  the Captain's, which also removes the cross-host parent fallback. A rare
  large coupled initiative goes through one stacked `ce-plan`/`lfg` run or a
  one-off session that hands its finished pull requests to the Captain.
  After updating, delete any leftover `leads/` file from a Captain's state
  folder and copy the edited Sessions audit prompt into its live Orca job.
