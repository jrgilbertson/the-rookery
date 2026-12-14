- On Linux, `repo-captain` now starts its wake loop in a transient systemd
  user service so it survives Orca chat eviction. The next start migrates
  legacy scope loops when possible and allows up to 10 seconds per launch.
