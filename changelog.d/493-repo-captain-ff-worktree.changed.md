- `repo-captain` now fast-forwards the Captain's own worktree with
  `git fetch origin <default-branch> --quiet && git merge --ff-only origin/<default-branch>`
  whenever `origin/<default-branch>` advances (on wake or after confirming a
  merge), provided `git status --porcelain` is empty and no read-only worker is
  running inside it, and leaves the checkout untouched for catch-up if it is
  dirty or `--ff-only` refuses.
