- `repo-captain` follows `managing-issues` version 4 statuses. It plans and
  starts only `backlog` or `todo` issues, never ones that are in triage, on
  hold, without a status, or already started. It moves an issue to `todo` when
  its plan is approved, `in-progress` when a build starts, `in-review` when its
  pull request opens, and `done` when the merge proves completion. Holds, and
  issues that are in triage, without a status, or canceled, change only on the
  operator's word. Version 3 readiness labels work as before.
