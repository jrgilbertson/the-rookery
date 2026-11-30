- Narrowed the `CI, hooks, and tooling` sensitive-kind hold test in the shared
  `references/review-contract.md` (shipped in `repo-captain` and
  `reviewing-prs`) so local dev, worktree, verification, test-selection,
  test-harness, and non-auth lint or tooling scripts and configs are not
  sensitive by themselves when they do not weaken checks, touch
  release/deploy/security guards, or affect production runtime or data. Kept
  workflows, release/deploy scripts, safety guards, hook/secret-scanner and
  harness configs, new blocking CI gates or loosened rules, and default
  dependency lockfiles (noting default-branch policy/charter pre-authorization
  for routine patch/minor bot bumps) held, and clarified that purely additive
  test files are routine (`V <= 2, U = 1`) even in sensitive domains.
