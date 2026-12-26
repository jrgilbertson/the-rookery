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
- `scope` is `user` when the loop runs in its own transient systemd user
  service and its parent is systemd. An `inherited` loop can still die when
  Orca evicts the chat, even in a separate legacy `.scope`. The next `start`
  tries to replace it. Without Linux cgroup v2 data, as on a Mac, `status`
  reports null.
- A failed check (exit 2 or missing output) proves nothing. Report it and
  retry before stopping or starting any timer.

Next follow [liveness.md](liveness.md). On stand-down use only the stand-down
rule below. Otherwise, for `dead`, tell the operator **in this wake's reply**
that the wake loop died. Give the time, reason and last send error from
`exit` (the contents of `wake-exit`). If null, say it died without a record,
as with SIGKILL or loss of the host. Neither can run a trap. Recover now with
`start` below. Step 9 still checks
[current counts](#what-keeps-the-timer-running) and stops the timer at zero. A
dead timer cannot wake the Captain itself.

## Idle-safe timer rule

The timer belongs to the Captain's own session. A scheduler that starts a new
session would be a second Captain. The wake prompt never names a pull request
number or dispatch ID; each wake rediscovers them.

The Captain ends its turn after every wake, as
[Every wake](../SKILL.md#every-wake) says. While a turn stays open, the Steer
that forces an operator message through can cancel the timer. Keep exactly one
recurring timer that the harness does not report to Orca as unfinished work,
and always inspect and deduplicate live timers before arming a new one.

Never use Antigravity's `DurationSeconds` or any Antigravity cron, Codex's
`clock.sleep`, or Claude Code's `CronCreate`, `/loop`, `Monitor`, or
background shells. The detached wake loop is the only timer, and these keep
the session `working` or run beside it.

## What keeps the timer running

Keep the wake timer running while any of these counts is nonzero:

- active workers, apart from kept-open planners awaiting merge teardown
- open, unheld pull requests the Captain owns after their `worker_done`
- pull requests queued to merge, or merged awaiting default-branch CI
- held pull requests the Captain owns
- unadopted pull requests awaiting the Captain's review or the operator's verdict
- unfinished workflow runs the Captain started, such as a release
- starts (or released workers) held by host load or an open pull request

Stop it at zero.

## What wakes the Captain

Every 3 minutes the wake loop runs [`scripts/pr-check.py`](../scripts/pr-check.py),
one read-only query of the repository's pull requests, and sends the wake line on:

- **PR state moved** (exit 10): an open pull request's head, mergeability,
  merge queue, threads, reviews or operator comments moved, or a recent
  merge's CI changed or never appeared.
- **Polling degraded** (exit 10): GitHub could not be read, or more pull
  requests are open than the query sees. It wakes once per episode.
- **Heartbeat**: 30 minutes since the last wake while `$state/wake-heartbeat`
  exists.
- **Sweep**: every 2 hours on its own clock. It deletes any unclaimed
  `pr-delta.json` first, so Step 2 rereads everything.

At step 9, after this wake's posts, reread this Captain's verdict cards as
wake step 3 does. If new answers arrived, handle them under steps 3 and 5 and
reread again. Then `touch "$state/wake-heartbeat"` while a verdict card for a
live hold is open (or might be, when the read was incomplete), an unadopted
pull request awaits the Captain's review, or a workflow run the Captain started
(such as a release) has not finished, and `rm -f` it otherwise. `pr-check.py`
reads only pull requests, so a finished release run wakes nothing on its own.
A running worker needs no heartbeat, because Orca wakes the Captain on its
`worker_done`, its questions and its stop escalations. A Loop answer changes
nothing on GitHub for `pr-check.py` to see, so an open card needs the
heartbeat. An unadopted pull request needs it because finished checks change
nothing `pr-check.py` records, and because its review waits for checks that
started before the file's modification time, which marks the previous wake. A
dismissed card stops counting here, though its held pull request still keeps
the timer running. Heads-ups and waits on the operator, a whole-row-out routing wait
included, never keep the timer running; where the harness offers Loop's own
wake, an answer starts a wake at once. Starts (including approved staged plans
and released workers) held by the host-load gate or hard overlap with an open
same-repository pull request do keep it running, because nothing else wakes the
Captain when host load falls and `pr-check.py` wakes it when that pull request
closes or merges.

At the same step, write the current branch of each live worker (one that has
not sent `worker_done` or exited), read with
`git -C <worktree-path> branch --show-current`, one per line to
`$state/ignore-branches`, writing a temporary file in `$state` and renaming it
over the old one. With no live worker, `rm -f "$state/ignore-branches"`.

`$state/pr-delta.json` tells a woken Captain what moved. `kind` is `delta`
(with `open` and `merged` maps from pull request number to the field names
that moved, `added`, or `removed`, and an `ownerless` list of every open
same-repository pull request, not on a listed branch, whose body has no
column-0 `Owner:` line) or `degraded` (with an `errors` count, or
`reason` `truncated`), and `checkedAt` is its UTC write time. Step 2 of `SKILL.md` claims the file by
renaming it to `pr-delta.read.json`.

## Inputs for start

`start` resolves relative state and check script paths from the caller's
directory before launching a user service. It also needs `repo` (read with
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

  It stops loops a replaced Captain left in `other`. Of the `matching` loops,
  it keeps one (preferring the PID in `wake.pid`) and stops the extras.
  A successful start leaves the running PID in `wake.pid` and clears `wake-exit`.
  The last line gives `action`, `pid` and `scope`.

  - `kept` (exit 0) means the original loop stays, including when its
    replacement failed to start.
  - `replaced` (exit 0) means a new transient user service started before
    `start` stopped the exposed loop.
  - `launched` (exit 0) means a new loop runs. On Linux, `start` tries a
    transient service with `systemd-run --user`. If that fails, it starts
    the loop directly with `scope` set to `inherited`, as on a Mac.
  - `failed` (exit 1) means no loop started. Each launch gets up to 10 seconds
    to report a running loop. On timeout, `start` stops the pending launch
    before trying a fallback.

  On Linux, if `start` reports `inherited`, mention in this wake's reply that
  chat eviction can still stop the loop.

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

When the loop exits on its own or on TERM, HUP or INT, it leaves
`$state/wake-exit`, which holds `at=` (UTC time), `reason=`, and `error:`
followed by Orca's JSON error from the last failed send, or nothing when no
send failed. A deliberate stop leaves no record.
