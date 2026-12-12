# Wake Timer

## First on every wake

Before other work, find the wake target and check the loop with
[wake-loop.py](../scripts/wake-loop.py), where `check` is the absolute path of
this skill's `scripts/pr-check.py`:

```sh
loop="$(dirname "$check")/wake-loop.py"
target=$(python3 "$loop" target)
python3 "$loop" status "$state" "$target"
```

`target` prints the Orca session ID of a chat session or the terminal handle
of a terminal session. With neither it exits 1: skip the status check, because
the loop cannot start, and follow the [no-loop rule](#timer-ownership-and-recovery).
`status` changes nothing. Its JSON lists in `matching` the wake loops for this
exact target and in `other` those for other targets in this state folder.

- Exit 0 (`running`) means the recorded PID matches. Exit 1 means
  `other-target` (the recorded loop belongs to another session), `unarmed`
  (no PID or exit record), or `dead` (the recorded loop is gone).
- A failed check (exit 2 or missing output) proves nothing. Report it and
  retry before stopping or starting any timer.

Next follow [liveness.md](liveness.md). On stand-down use only the stand-down
rule below. Otherwise, for `dead`, tell the operator **in this wake's reply**
that the wake loop died. Give the time, reason and last send error from
`exit` (the contents of `wake-exit`). If null, say it died without a record,
as with SIGKILL or loss of the host. Neither can run a trap. Recover now with
`start` below. Step 9 still checks current counts and stops the timer at zero.
A dead timer cannot wake the Captain itself.

## Idle-safe timer rule

The timer belongs to the Captain's own session. A scheduler that starts a new
session would be a second Captain. The wake prompt never names a pull request
number or dispatch ID; each wake rediscovers them.

Between wakes the Captain ends its turn, and Orca must show it `done`. While
a session shows `working`, Orca holds the operator's messages, and the Steer
that forces one through can cancel the timer. Keep exactly one recurring
timer that the harness does not report to Orca as unfinished work, and always
inspect and deduplicate live timers before arming a new one.

Never use Antigravity's `DurationSeconds` or any Antigravity cron, Codex's
`clock.sleep`, or Claude Code's `CronCreate`, `/loop`, `Monitor`, or
background shells. The detached wake loop is the only timer, and these keep
the session `working` or run beside it.

## What wakes the Captain

The detached wake loop below runs [`scripts/pr-check.py`](../scripts/pr-check.py)
every 3 minutes. The script makes one read-only GraphQL query and compares a
structural snapshot of open and recently merged pull requests with
`$state/pr-snapshot.json`. It never writes to GitHub and never copies a title,
branch name, or comment body into `$state`. The loop sends the wake line when:

- **PR state moved** (exit 10): a head, mergeability, merge-state or
  merge-queue status, unresolved inline thread, `CHANGES_REQUESTED` review,
  or the operator's own top-level comment changed on an open pull request,
  or the merge-commit CI of a pull request merged in the last 24 hours changed
  or stayed absent 10 minutes after merging. Bot comments, comment-only
  reviews, and the Captain's own `Fleet:` receipts, which it posts under the
  operator's login, do not count; a `Verdict:` comment does.
- **Polling degraded** (exit 10): an authentication error, the third
  consecutive failed poll, or more open pull requests than the query's newest
  50. It wakes once per episode. A clean poll ends an error episode, and a
  poll that sees every open pull request ends a truncation episode; until
  then the heartbeat and sweep drive full rereads.
- **Heartbeat**: 30 minutes since the last wake while `$state/wake-heartbeat`
  exists.
- **Sweep**: 2 hours since the last sweep, on its own clock, so steady delta
  wakes never postpone it. Before a sweep wake the loop deletes any unclaimed
  `pr-delta.json`, even one written on the same tick, so Step 2 rereads
  everything. This catches what the query's windows miss: review threads
  older than a pull request's newest 50, and merges pushed out of the newest
  50 merged pull requests. A failed sweep wake retries as a sweep at the next
  poll.

At step 9, after this wake's posts, reread this Captain's verdict cards as
wake step 3 does. If new answers arrived, handle them under steps 3 and 5 and
reread again. Then `touch "$state/wake-heartbeat"` while a verdict card for a
live hold is open (or might be, when the read was incomplete) or an unadopted
pull request awaits the Captain's review, and `rm -f` it otherwise. A running
worker needs no heartbeat, because Orca wakes the Captain on its
`worker_done`, its questions and its stop escalations. A Loop answer changes
nothing on GitHub for `pr-check.py` to see, so an open card needs the
heartbeat. An unadopted pull request needs it because finished checks change
nothing `pr-check.py` records, and because its review waits for checks that
started before the file's modification time, which marks the previous wake. A
dismissed card stops counting here, though its held pull request still keeps
the timer running. Heads-ups never keep the timer running; where the harness
offers Loop's own wake, an answer starts a wake at once.

At the same step, write the current branch of each live worker (one that has
not sent `worker_done` or exited), read with
`git -C <worktree-path> branch --show-current`, one per line to
`$state/ignore-branches`, writing a temporary file in `$state` and renaming it
over the old one. With no live worker, `rm -f "$state/ignore-branches"`. While
a worker runs `lfg` or babysits its own pull request, it answers that pull
request's movement itself and the Captain waits for its `worker_done`, so
`pr-check.py` drops a same-repository open pull request on a listed branch
from the delta. It still advances `pr-snapshot.json` for that pull request,
without storing the branch name, so removing the branch after `worker_done`
causes no catch-up wake. Everything else still wakes within 3 minutes: other
open pull requests (held, past `worker_done`, or opened by hand), operator
verdicts and merge-queue ejections once the branch is unlisted, any merge or
close of a listed pull request, default-branch CI after a merge, and fork pull
requests (`isCrossRepository`), even on a listed branch name.

`$state/pr-delta.json` tells a woken Captain what moved. `kind` is `delta`
(with `open` and `merged` maps from pull request number to the field names
that moved, `added`, or `removed`, and an `ownerless` list of every open
same-repository pull request, not on a listed branch, whose body has no
column-0 `Owner:` line) or `degraded` (with an `errors` count, or
`reason` `truncated`), and `checkedAt` is its UTC write time. Step 2 of `SKILL.md` claims the file by
renaming it to `pr-delta.read.json`. Until then each new change unions into
the unclaimed file and a `degraded` file stays as written, so no unread change
is lost.

## Wake target and inputs

`start` also needs `repo` (read with
`gh repo view --json nameWithOwner --jq .nameWithOwner`) and `operator` (the
operator's GitHub login). Before starting, run `python3 "$check" --repo "$repo" --operator "$operator" --state "$state"`
once: exit 0 or 10 confirms the inputs, and on exit 10 claim and read
`pr-delta.json` as Step 2 does before ending the turn. On any other exit,
start anyway, since the heartbeat and sweep still wake the Captain, and
report the failed check in the catch-up.

## Timer ownership and recovery

Every Captain, in a terminal or a chat, runs the detached wake loop, and only
these commands start or stop it. Each prints the `status` JSON it acted on,
`exit` included, before it clears any file, so report any death from that
output. Its last line says what it did. Never `kill` a wake loop by hand:
these commands signal only processes whose command line is a wake loop's.

- **Recovery in Step 1 or nonzero counts in Step 9 (sole Captain confirmed):**

  ```sh
  python3 "$loop" start "$state" "$target" --check "$check" --repo "$repo" --operator "$operator"
  ```

  It stops loops a replaced Captain left in `other`. When `matching` lists
  loops it keeps one (preferring the PID in `wake.pid`), stops the extras and
  records the survivor's PID; only when `matching` is empty does it launch a
  loop. Either way it clears `wake-exit`. Its `action` is `kept` or
  `launched` (exit 0), or `failed` (exit 1) when the new loop did not report
  running within 2 seconds.
- **Stop at zero (sole Captain confirmed, all counts zero):**
  `python3 "$loop" stop "$state" "$target"` stops every loop in this state
  folder and removes `wake.pid`, `wake-exit`, `wake-heartbeat` and
  `ignore-branches`.
- **Stand-down (Step 1 duplicate Captain):**
  `python3 "$loop" stop "$state" "$target" --stand-down` stops only this
  session's own loops and writes nothing, because the files in `$state`
  belong to the live Captain.
- **No loop (no wake target, or `start` failed):** report it in this wake's
  reply and ask the operator through Loop to wake the Captain by hand. Never
  fall back to an in-turn sleep or polling loop that holds the session
  `working`.

## Detached wake loop

The wake loop runs outside the harness and sends the wake prompt into the
Captain's own session: `orca terminal send` for a terminal target, and
`orca agent send` without `--now` for a chat target, so the wake queues behind
a running turn instead of steering it.

A failed send is retried at the next poll unless Orca answers with one of the
two errors it documents as permanent for that exact target:

- `terminal_handle_stale`: handles are runtime-scoped, and after an Orca
  restart Orca issues a replacement and never revives the old handle.
- `terminal_unsupported_for_agent_session`: the target is a chat session's
  terminal handle, which terminal commands can never address.

Everything else is retried, including `agent_unknown` and
`terminal_not_writable`. Orca keeps a closed chat's record and can reopen it
under the same session ID, so a Captain chat that was signed out or evicted
can come back after a send failed, and a disconnected terminal can reattach. A loop left running after its Captain
is gone is stopped by the dedup and stop-at-zero rules above.

Before the loop exits on its own or on TERM, HUP or INT, it writes `$state/wake-exit` through a
temporary file and a rename, as it writes `wake.pid`. The file holds
`at=` (UTC time), `reason=`, and `error:` followed by the stdout of the last
failed send, which is Orca's JSON error object, or nothing when no send
failed. The reason is `send-refused` after one of the two errors above,
`sleep-failed` when its timer stops working, or `pid-write-failed` when it
cannot record its PID. A caught signal gives `signal-TERM`, `signal-HUP` or
`signal-INT`. The shell waits for each slow command with interruptible
`wait`, so it can stop the child and record the signal even during a sleep,
poll or send. A deliberate USR1 stop leaves no exit record.

A send queues the wake behind a running turn, so the loop sends a delta wake
only when `pr-delta.json` did not exist before the poll or the Captain claimed
it while the poll ran. An unclaimed file means a wake for it is already queued
or running, and `pr-check.py` has unioned the new change into it, so a second
wake would only reread the same file. Heartbeat and sweep wakes are not
coalesced.
