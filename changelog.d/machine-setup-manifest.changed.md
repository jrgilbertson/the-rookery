- `MACHINE-SETUP.md` is now a single-source new-machine manifest: one skills
  list, one cross-harness plugins table, and one cross-harness MCP servers
  table replace the separate per-harness sections. It drops the one-off
  migration and repair recipes, and agents read it directly to set up or audit
  a machine.
- Retired `scripts/check-machine-setup.py` and its offline fixture suite,
  `tests/repository-integrity/check_machine_setup.py`.
