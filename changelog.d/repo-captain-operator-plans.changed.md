- `repo-captain` builds from the operator's plans instead of writing them.
  The operator plans with `ce-brainstorm` and `ce-plan`, and the Captain sends
  each approved plan to one Executor running `lfg <plan path>`, which ships a
  multi-PR plan as one stack. Unplanned work goes straight to `lfg` only when
  it predicts a routine merge; for anything else the Captain asks the operator
  for a plan and keeps only that work waiting. Worker briefs carry the plan's
  absolute path and the files it names, a multi-PR plan never parks, and the
  coupled-work Skill Eval case now expects the Captain to ask for a plan
  rather than write one.
