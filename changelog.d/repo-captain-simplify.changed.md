- `repo-captain` runs every build as one plain stock `lfg` run. Parked builds,
  `lfg mode:local-only`, finish briefs, and shared-gate pacing are gone. A
  leaf whose prerequisite only orders merging starts at once, and the Captain
  judges its pull request after the prerequisite merges; if it is no longer
  mergeable or green by then, its Executor rebases it in its kept worktree and
  keeps it green with `ce-babysit-pr` instead of rerunning `lfg`.
- `repo-captain` no longer runs an unattended `impeccable audit` after `lfg`
  or waits for an audit line in a UI pull request's body. UI briefs still name
  `impeccable` as the default UI/UX skill and let UI Executors ask design
  questions over Loop.
- The Captain's one raw-diff read is now a quality bar. A pull request that is
  over-engineered, off-plan, sloppy, or weakly verified against its issue or
  plan goes back to its Executor once to rerun `lfg`; if the new head still
  misses, the Captain holds it with the concern named in its `Fleet: hold`
  receipt. A bounce record in `state.md` keeps a restart from bouncing it
  twice, and a routine merge now requires meeting the bar.
- Decisions, doable-now human actions, alerts, and stall notices all post once
  through Impeccable Loop, with the Captain's chat as fallback. Alerts no
  longer go through a separate host notification.
