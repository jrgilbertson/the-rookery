- `repo-captain`'s wake loop no longer stops for good when a send to the
  Captain fails in a way Orca can recover from. Before, a send that failed
  while a Captain chat was signed out and evicted made the loop exit without a
  trace, because the loop treated codes such as `agent_unknown` as permanent,
  so no wake arrived until the operator noticed hours later.
  The loop now retries every failed send at the next poll and exits only when
  Orca reports the target handle stale or a chat session's terminal handle.
  Before any exit of its own it writes `wake-exit` in the state folder with
  the time, the reason, and Orca's last send error, and a Captain reads that
  record before it launches a new loop or clears the state at zero.
