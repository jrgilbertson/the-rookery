- `scripts/sync-global-agents.sh` leaves Impeccable's machine-local instruction
  block out of the published `GLOBAL-AGENTS.md`, which now carries a one-line
  pointer in its place, so Impeccable updates no longer change the copy or fail
  the pre-push freshness check. A new `--install` mode, run by a lefthook
  `post-merge` command on clones that set `rookery.globalAgentsSource`, pulls
  the published copy into a machine's own guidance file, keeps its Impeccable
  block, and refuses to overwrite local text that was never published. The
  configured file must now resolve to a file outside the checkout; a symlink
  into any worktree of this repository is refused.
