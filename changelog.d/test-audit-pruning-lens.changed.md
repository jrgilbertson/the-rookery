- The Test audit prompt now starts with a pruning pass. It takes the costliest
  test area, gives each test a verdict (delete, merge, repair, replace, speed
  up, or keep), and proves each deletion by breaking the behavior in a scratch
  copy. It aims for a fifth fewer lines, but never without that proof.
  The gap review follows. Before, it named no scope for `ce-simplify-code`,
  which reviews only a branch's changes by default.
- The Optimize CI prompt now measures how long a run takes to go green,
  includes merge-queue runs, and finds the jobs that set that wait.
- `TESTING.md` says when a new test earns its place and what to mock.
- Sync the live Test audit and Optimize CI jobs after merge, as the automations
  README describes.
