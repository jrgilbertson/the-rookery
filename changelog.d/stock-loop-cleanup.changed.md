- Scheduled prompts in `automations/` now use stock Impeccable Loop behavior:
  every card goes to the owner's personal workspace, `-`, each run reads back
  earlier answers with plain `loop.list` and `loop.answer`, and `decisions.md`
  holds one line per outcome in a fixed format. `repo-captain` reads Loop cards
  without evidence mode, so a handled card no longer wakes it again, names the
  Loop workspace beside every card ID it cites, and tells workers that `lfg` is
  a skill, not a shell command.
