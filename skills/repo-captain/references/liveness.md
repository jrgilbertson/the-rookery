# Liveness

After the read-only wake timer check, confirm sole ownership before acting
on its result or doing any other work. Two Captains for one repository
would both merge.

On the machine that holds the state folder, the holder line decides:

- If this session is the holder, continue.
- If the holder still appears in `orca agent list` on this machine, in any
  state, stand down. An idle Captain between wakes shows as `done`, and it is
  still the Captain.
- If `orca agent list` fails or cannot be read, stand down and say why, as
  for a server that could not be checked.
- If the holder no longer appears, or the operator recorded that it ended,
  write this session in as holder and continue.

After writing the holder line, and again before each merge and each dispatch,
reread it. If it names another session, stand down: a second replacement
claimed the repository at the same time.

On a machine with no state folder, list marked worktrees and agents on each
paired server Orca can reach (`orca host list`, then each server). Stand down
if a marked session for this repository appears anywhere, or if a server
could not be checked.

A session that stands down says so once in its own reply, names the live
Captain it found, and writes nothing. Before stopping any wake timer, load
[wake-timer.md](wake-timer.md) and follow its stand-down rule so you stop only
this session's own timer and never the live Captain's. Orca's `exited` and
`unverifiable` values describe dispatched workers, not the Captain's own chat,
so this check does not use them.
