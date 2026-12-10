- `repo-captain` planning briefs now have the planner run `ce-brainstorm`,
  `ce-plan`, and any skill they call along the way, such as `ce-doc-review`,
  and confirm each plan passed `ce-doc-review` before the approval card. The
  briefs spell out that those skills may run their own subagents while the
  planner starts no other workers, and the skill's `compatibility` field now
  lists `ce-doc-review`.
