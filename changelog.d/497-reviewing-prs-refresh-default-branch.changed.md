- `reviewing-prs` now refreshes local clones before reading default-branch
  policies, design docs, or codebase patterns in Step 3: it runs
  `git fetch origin "$default_branch" --quiet` first, fast-forwards with
  `git merge --ff-only "origin/$default_branch"` and verifies `HEAD` matches
  `origin/$default_branch` only when the checkout is on the default branch,
  clean, and idle, and otherwise leaves the checkout untouched and falls back
  to `git show "origin/$default_branch:<path>"` or `gh api`.
