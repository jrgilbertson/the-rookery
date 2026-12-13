- `repo-captain` removes the preemptive per-wake 95% and `fableWeekly` quota
  gate so workers always start on the first installed, non-conserved model in
  their role's row and let Orca account auto-rotation and provider extra-usage
  credits finish before stepping down. Step-downs now happen reactively through
  `--retry-of` on reported usage or rate limits with zero cooldown state in
  `state.md`, whole-row-out holds gate on a single open `Decision` card
  (distinguishing pick-time auto-resume from limit-retry operator-cleared
  resume), and `orca account list --json` runs strictly on demand and
  best-effort to resolve `resetsAt`.
