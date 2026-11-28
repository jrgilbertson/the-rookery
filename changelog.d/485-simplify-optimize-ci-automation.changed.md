- Simplified `automations/optimize-ci.md` so `ce-optimize` drives Phase 0
  (`spec.yaml`, CP-0) and Phase 1 (measured baseline in `experiment-log.yaml`,
  CP-1) directly under a durable per-host state root
  (`$HOME/.local/state/ci-optimize/<repository name>/`), stops at the Phase 1
  approval gate with a resumable `/ce-optimize <state-root>/spec.yaml` command,
  and includes a setup verification checklist that fails report-only runs
  missing verified ledger files.
