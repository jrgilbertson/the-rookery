- `repo-captain` plans work with the operator over Impeccable Loop instead of
  waiting for the operator to plan by hand. A lone `ready` issue still goes
  straight to `lfg`; every other issue, and each set of `ready` issues that
  share files, an API, or a migration, gets a planning Executor that runs
  `ce-brainstorm` and `ce-plan` with the operator over Loop and gets the plan
  approved on a Loop card, or through the Captain when Loop is unavailable.
  The Captain checks that approval itself, then starts a
  fresh Executor in the planner's kept worktree to build the plan with `lfg`.
  Pull-forward follows the same rule with no routine-score filter, every brief
  says the skills it names may run their own subagents, UI Executors and Leads
  ask the operator for design judgment directly, and the coupled-work Skill
  Eval case now expects one planning Executor instead of a request for a plan.
