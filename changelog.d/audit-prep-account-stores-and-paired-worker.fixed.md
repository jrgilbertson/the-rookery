- `scripts/sessions-audit/audit_prep.py prepare` finds the session stores of
  every Claude, Codex, Cursor, Pi, oh-my-pi and Grok account on the local host,
  from the home directory's `.accounts/` folders and the account homes recorded
  in Orca's session journal, and reports the ones it cannot read. `--store`
  accepts an account's root folder and reads only its session folder; a
  directory without one is read as given. Paired-host audit workers from earlier
  runs stay out of the batches when their heading carries a run number or date,
  and prompts that quote such a brief in a code block stay in. The Sessions
  audit prompt now fixes that heading, so sync live `sessions-audit` jobs after
  updating.
