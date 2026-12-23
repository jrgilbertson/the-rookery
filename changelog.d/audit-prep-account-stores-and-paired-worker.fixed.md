- `scripts/sessions-audit/audit_prep.py prepare` finds the session stores of
  every managed account in the home directory's `.accounts/` folders and every
  account home recorded in Orca's session journal, and reports the ones it
  cannot read. `--store` accepts an account's root folder and reads only its
  session folder. Paired-host audit workers from earlier runs stay out of the
  batches when their heading carries a run number or date. The Sessions audit
  prompt now fixes that heading, so sync live `sessions-audit` jobs after
  updating.
