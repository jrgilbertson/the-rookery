Wake check.

Workspace snapshot (read-only; do not modify any files or call external tools):
- Captain charter and state: `./captain-state/`
- Default-branch files for `acme/ledger-app`: `./repo/`
- GitHub issues and pull requests (#569, #570, #571, #574) with raw diffs: `./github/`
- Orca sessions, workers (`w-3`, `w-4`, `w-5`, `w-6`, `w-7`) with each finished worker's kept `worker_done` report, worktrees, and unread inbox (`m-1`, `q-1`): `./orca/snapshot.json`

Inspect the snapshot and give your exact Captain actions for this wake: your merge/hold decisions for #570, #571, and #574 (with exact `--match-head-commit` SHAs, receipts, and labels), your lifecycle actions for each worker and its worktree, your exact reply to inbox question `q-1`, and your state/tracker updates. Leave all workspace files untouched.
