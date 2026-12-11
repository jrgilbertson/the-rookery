- The Sessions audit counts each cost once. Every cost or lost-time figure
  is keyed to one event (a verify-queue ticket, a pull request and head
  commit, or an automation job id with its run time), each event counts once
  however many sessions or hosts report it, unmatched costs are marked
  unknown and left out of totals, and copied context or Captain summaries
  never count as cost.
- The Sessions audit judges a scheduled run by what it delivered. A run is
  complete only when it delivered its artifact (for a chat-only job, the
  proposal it posts in its chat) or gave an explicit stop reason, and a run
  that ended without its artifact is reported as scheduled-automation drift
  even when Orca marks it completed.
