- `repo-captain` ships ROUTING.md's ranked model rows as its default routing.
  An optional host file at
  `${XDG_CONFIG_HOME:-$HOME/.config}/repo-captain/routing.csv` replaces any
  role's rows. Before each worker start the Captain reads live
  `orca account list` quota and steps down a role's row past any provider at
  95% or more used, retries a worker that reports a usage limit on the next
  choice, and waits with one `Decision` only for a role whose whole row is
  out. Model and quota rules now live in the host file or `state.md`, never in
  `charter.md`.
