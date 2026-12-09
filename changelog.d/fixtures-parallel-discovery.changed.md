- `scripts/checks/fixtures.sh` no longer keeps a hand-maintained runner
  roster: every discovered `tests/**/run-*.{sh,py}` and `tests/**/check_*.py`
  runner runs after the existing symlink and path-escape checks. Runners now
  start in parallel and their logs print in sorted path order, so the fixture
  step takes about a quarter of its former wall time (31 s against 132 s on
  one host). A failing runner no longer stops the others; the gate names
  every failed runner and exits 1.
