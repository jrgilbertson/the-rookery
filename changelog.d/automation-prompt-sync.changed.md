- The State-machine correctness audit prompt now refreshes a repository-wide
  lifecycle inventory every run, traces the least recently checked
  high-impact lifecycle against a failure checklist, and accounts for every
  high-risk discrepancy before stopping. The Design system audit gives each
  concurrent reviewer its own seeded fictional account. Both changes come
  from the live Orca jobs.
- The automations README now asks that a method change made in an Orca job
  land in its prompt file in the same change.
