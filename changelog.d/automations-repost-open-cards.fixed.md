- Scheduled audits no longer leave a still-open Loop card with an earlier run's
  closed chat, where a follow-up reply woke nobody. Each run answers waiting
  replies, withdraws the job's still-open cards from earlier runs, and reposts
  the ones that still apply under its own chat. The sessions audit's launcher
  now starts the next run first, and closes the previous session only once the
  new report is published. Live Orca jobs hold pasted copies of these prompts,
  so sync them after merge as `automations/README.md` describes.
