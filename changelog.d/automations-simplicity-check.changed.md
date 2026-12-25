- Weekly codebase design now looks for complexity a repository no longer needs
  and recommends at most three simplifications per run. It leaves stale
  comments, tests, and lifecycle bugs to the audits that own them.
- Agent entropy audit flags comments that wait on a finished or canceled issue.
- Product pulse saves three lines and stops when a day has no activity or errors.
- Analytics gap audit runs every other Monday, recommends a new event only for a
  question someone is asking, and recommends removing events nobody uses. Sync
  live jobs after updating, and change that job's schedule separately.
