# Wake Timer

## First on every wake

Before other work, resolve the [wake target](#wake-target-and-inputs)
and check `wake.pid` with [wake-status.py](../scripts/wake-status.py).
With `check` pointing to the skill's `scripts/pr-check.py`, run:

```sh
python3 "$(dirname "$check")/wake-status.py" "$state" "$target"
```

This read-only scan also supplies the startup and deduplication checks below.
It lists the current user's `sh -c` wake loops with the wake prompt and exact
trailing `wake "$state" <target>` arguments. `matching` lists PIDs for this
exact target and `other` lists PIDs for other targets in this state folder.
With no target, skip the scan and use the harness rules below.

- Exit 0 (`running`) means the recorded PID matches. Exit 1 means
  `other-target` (the recorded loop belongs to another session), `unarmed`
  (no PID or exit record), or `dead` (the recorded loop is gone).
- A failed check (exit 2 or missing output) proves nothing. Report it and
  retry before stopping or starting any timer.

Next follow [liveness.md](liveness.md). On stand-down use only the stand-down
rule below. Otherwise, for `dead`, tell the operator **in this wake's reply**
that the wake loop died. Give the time, reason and last send error from
`exit` (the contents of `wake-exit`). If null, say it died without a record,
as with SIGKILL or loss of the host. Neither can run a trap. Recover now
using the recovery rule below, retaining a surviving duplicate or
relaunching with the snippet. Step 9 still checks current counts and stops
the timer at zero. A dead timer cannot wake the Captain itself.

## Idle-safe timer rule

The timer belongs to the Captain's own session. A scheduler that starts a new
session would be a second Captain. The wake prompt never names a pull request
number or dispatch ID; each wake rediscovers them.

Between wakes the Captain ends its turn, and Orca must show it `done`. While
a session shows `working`, Orca holds the operator's messages, and the Steer
that forces one through can cancel the timer. Keep exactly one recurring
timer that the harness does not report to Orca as unfinished work, and always
inspect and deduplicate live timers before arming a new one.

Never use Antigravity's `DurationSeconds` or a cron without `IsDaemon`,
Codex's `clock.sleep`, or Claude Code's `CronCreate`, `/loop`, `Monitor`, or
background shells. Each keeps the session `working` while it runs.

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

At step 9, after posts, answers and withdrawals, refresh open and answered
verdict cards from Loop under wake step 3. If the refresh finds new answers,
reconcile them under step 3, act on any unspent verdicts under step 5 and
refresh again before updating the heartbeat.

Count only open verdict cards for live holds. Include any that might still
be open if discovery or readback is incomplete. A dismissal ends that card's
heartbeat but the held pull request still counts toward running the timer.

At this step `touch "$state/wake-heartbeat"` while a worker is active,
the open card count is nonzero or an unadopted pull request awaits
the Captain's review, and `rm -f` it otherwise. An open card keeps the
heartbeat because a Loop answer changes nothing on GitHub for `pr-check.py` to
see. An unadopted pull request keeps it because finished checks change nothing
`pr-check.py` records, and because its review waits for checks that started
before the file's modification time, which marks the previous wake.

Where the harness offers Loop's own wake, a Loop answer starts a wake at
once. Heads-ups never keep the timer running. Without a timer or a native Loop
wake, a revision waits for the next operator message or restart.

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

Each Captain session has one wake target. A chat session (Antigravity, or
Claude Code or Codex chat) uses its Orca session ID; a terminal session
(Claude Code or Codex TUI) uses its terminal handle. Check the session first,
because a structured chat session also exports a `structworker_*` terminal
handle that `orca terminal send` rejects:

```sh
target=
if [ -n "$ORCA_AGENT_SESSION_ID" ]; then
  id=${ORCA_AGENT_SESSION_ID#orca_session_id:}
  kind=$(orca agent show --environment local "orca_session_id:$id" --json |
    python3 -c 'import json, sys; print(json.load(sys.stdin)["result"]["kind"])' 2>/dev/null)
  if [ "$kind" = chat ]; then target="orca_session_id:$id"; fi
fi
if [ -z "$target" ] && [ -n "$ORCA_TERMINAL_HANDLE" ]; then
  target=$ORCA_TERMINAL_HANDLE
fi
```

The loop also needs `check` (the absolute path of this skill's
`scripts/pr-check.py`), `repo` (read with
`gh repo view --json nameWithOwner --jq .nameWithOwner`), and `operator` (the
operator's GitHub login). Before launching, run `python3 "$check" --repo "$repo" --operator "$operator" --state "$state"`
once: exit 0 or 10 confirms the inputs, and on exit 10 claim and read
`pr-delta.json` as Step 2 does before ending the turn. On any other exit,
launch anyway, since the heartbeat and sweep still wake the Captain, and
report the failed check in the catch-up.

## Per-harness scheduling and PID ownership

- **Claude Code, Codex, and Antigravity (terminal or chat):** the detached
  wake loop below. Verify `[ -n "$state" ] && [ -n "$target" ]` and rerun
  the scan above before acting. A race or interrupted restart can leave
  duplicates. For all deliberate stops below use `kill -USR1` on verified
  loops so their shutdown cannot overwrite another loop's exit record.
  - **Recovery in Step 1 or nonzero counts in Step 9 (sole Captain confirmed):**
    Report any death since Step 1 before replacing the PID or clearing the
    record. Stop the loops in `other` left by a replaced Captain. If
    `matching` lists any loops, keep one (preferring the PID in `wake.pid`)
    and stop any extras. When adopting a survivor, clear the previous loop's
    reported `wake-exit` and atomically sync `wake.pid`. Only when `matching`
    is empty, launch the detached loop below, which clears `wake-exit`.
    On Antigravity, once a loop for this target is confirmed running, stop
    every Captain wake cron in `manage_task` list with `manage_task` kill,
    whether the fallback below armed it or an earlier rule kept it beside the
    loop, and clear its timer ID from `state.md` if one is recorded.
  - **Stop at zero (sole Captain confirmed, all counts zero):** Stop every
    loop in `matching` and `other`. Report any death since Step 1 before removing
    the record. Then
    `rm -f "$state/wake.pid" "$state/wake-exit" "$state/wake-heartbeat" "$state/ignore-branches"`.
    On Antigravity, also stop every Captain wake cron in `manage_task` list
    with `manage_task` kill and clear the timer ID from `state.md`.
  - **Stand-down (Step 1 duplicate Captain):** Stop only loops in
    `matching` for this session's own `$target`. Never
    `kill` a loop carrying another target and never modify or delete files in
    `$state`, because they belong to the live Captain. On Antigravity, also
    stop Captain wake crons in this conversation's own `manage_task` list, and
    write nothing to `state.md`.
  - **Never `kill` a PID whose command line is not a wake loop's**, because
    the PID may now belong to another process.
  - Because `setsid -f` returns before the child writes `wake.pid`, verify
    startup through the bounded wait in the launch snippet below. If that
    fails, rerun the scan and confirm no loop survived before using a fallback.
  - **Antigravity fallback (no wake target, or the launch snippet's startup
    check failed):** arm the native daemon cron instead. Always inspect active
    tasks with `manage_task` list before calling `schedule`. Antigravity
    allows only one active `TimerCondition: "any"` timer, so never arm one
    beside the daemon wake cron, and after any user interrupt or session
    restart, re-check `manage_task` list before assuming the wake timer
    survived. If `manage_task` list omits a candidate scheduled task's prompt
    or `IsDaemon` metadata, inspect that candidate with `manage_task` status.
    Filter strictly to tasks carrying the Captain's wake prompt and leave
    unrelated background tasks untouched. Stop any non-daemon or one-shot task
    carrying the wake prompt with `manage_task` kill. If one or more valid
    daemon (`IsDaemon: true`) wake timers are running, keep one (preferring
    the TaskId recorded in `state.md`, and retaining that active recorded
    TaskId rather than killing and re-arming it if list/status does not
    surface `IsDaemon`), kill any duplicate wake timers, and update `state.md`
    only if the retained TaskId changed. Only when zero valid wake timers
    exist, arm one with `schedule` (`CronExpression: "*/30 * * * *"`,
    `IsDaemon: true`) and record its task ID in `state.md`. Each cron wake
    runs `pr-check.py` once in the foreground at Step 2 and reads
    `pr-delta.json` itself, and its normal wake tries the loop again first.
- **Other harnesses (non-Antigravity, non-Claude Code, non-Codex):**
  - First prefer a native recurring daemon timer owned by this session that
    returns the session to idle (`done` in Orca) between wakes without
    spawning a new session. Always inspect and deduplicate live timers before
    arming, record the retained timer ID in `state.md`, and clear it when
    stopped (never editing `state.md` on stand-down).
  - If the harness has no native idle-safe recurring timer and runs in a POSIX
    shell with a wake target, use the detached wake loop and current-user
    `ps` deduplication rules above (`setsid` on Linux, or another new-session
    detacher on systems without `setsid`), enforcing the same non-empty
    variable guards, exact trailing token matching, atomic `wake.pid` write,
    and bounded startup verification.
  - If neither a native idle-safe daemon timer nor a detached external wake
    loop is available, do not fall back to an in-turn sleep or polling loop
    that holds the session `working`. Ask once under Operator attention whether
    the operator will wake the Captain manually or arrange an external trigger
    targeting this session.

## Detached wake loop

The wake loop runs outside the harness and sends the wake prompt into the
Captain's own session: `orca terminal send` for a terminal target, which the
Orca guide allows into your own pane, and `orca agent send` without `--now`
for a chat target, so the wake queues behind a running turn instead of
steering it. Start it in a new session, because Codex ends a plain background
job when the command that started it returns. `setsid` comes with Linux; on a
system without it, start the loop in a new session another way. The loop's
inputs travel in its environment, so its command line still ends with
`wake "$state" "$target"`. With the variables above set and after the live
`ps` scan confirms zero loops are running for `"$state"` and `"$target"`:

```sh
[ -n "$state" ] && [ -n "$target" ] && [ -n "$check" ] && [ -n "$repo" ] && [ -n "$operator" ] &&
rm -f "$state/wake.pid" "$state/wake-exit" &&
setsid -f env PR_CHECK="$check" PR_REPO="$repo" PR_OPERATOR="$operator" python3 -c '
import os, signal, sys
for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT, signal.SIGUSR1):
    signal.signal(sig, signal.SIG_DFL)
os.execvp("sh", sys.argv[1:])
' sh -c 'dir=$1 err= child=
  send="$dir/wake-send.$$"
  quit() {
    trap "" TERM HUP INT USR1
    rec="$dir/wake-exit.$$"
    { printf "at=%s\nreason=%s\nerror:\n" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1"; printf "%s\n" "$err"; } > "$rec" &&
      mv -f "$rec" "$dir/wake-exit" || rm -f "$rec"
    exit "$2"
  }
  stop() {
    trap "" TERM HUP INT USR1
    if [ -n "$child" ]; then kill "$child" 2>/dev/null; fi
    rm -f "$send"
    if [ "$1" = USR1 ]; then exit 0; fi
    quit "signal-$1" 1
  }
  trap "stop TERM" TERM
  trap "stop HUP" HUP
  trap "stop INT" INT
  trap "stop USR1" USR1
  run() {
    "$@" &
    child=$!
    wait "$child"
    rc=$?
    child=
    return "$rc"
  }
  tmp="$1/wake.pid.$$"
  printf "%s\n" "$$" > "$tmp" && mv -f "$tmp" "$1/wake.pid" || { rm -f "$tmp"; quit pid-write-failed 1; }
  msg="Wake: run the repo-captain wake routine."
  last=$(date +%s) pending= sweep=
  last_sweep=$last
  while run sleep 180; do
    now=$(date +%s) due= had= claim=$(ls -i "$1/pr-delta.read.json" 2>/dev/null)
    if [ -e "$1/pr-delta.json" ]; then had=1; fi
    run python3 "$PR_CHECK" --repo "$PR_REPO" --operator "$PR_OPERATOR" --state "$1" >/dev/null 2>&1
    if [ $? -eq 10 ]; then
      if [ -z "$had" ] || [ "$claim" != "$(ls -i "$1/pr-delta.read.json" 2>/dev/null)" ]; then pending=1; fi
    fi
    if [ $((now - last_sweep)) -ge 7200 ]; then sweep=1; fi
    if [ -n "$pending" ] || [ -n "$sweep" ]; then due=1; fi
    if [ -e "$1/wake-heartbeat" ] && [ $((now - last)) -ge 1800 ]; then due=1; fi
    [ -n "$due" ] || continue
    if [ -n "$sweep" ]; then rm -f "$1/pr-delta.json"; fi
    case $2 in
      orca_session_id:*) run orca agent send --environment local "$2" "$msg" --json ;;
      *) run orca terminal send --environment local --terminal "$2" --enter --json --text "$msg" ;;
    esac > "$send" 2>/dev/null && {
      rm -f "$send"
      pending= last=$now
      if [ -n "$sweep" ]; then sweep= last_sweep=$now; fi
      continue
    }
    err=$(cat "$send")
    rm -f "$send"
    case $err in
      *terminal_handle_stale*|*terminal_unsupported_for_agent_session*) quit send-refused 0 ;;
    esac
  done
  quit sleep-failed 1' wake "$state" "$target" </dev/null >/dev/null 2>&1 &&
{
  i=0
  while [ "$i" -lt 20 ]; do
    if [ -s "$state/wake.pid" ] &&
       python3 "$(dirname "$check")/wake-status.py" "$state" "$target" >/dev/null; then break; fi
    i=$((i + 1))
    sleep 0.1
  done
  [ "$i" -lt 20 ]
}
```

Python resets signals the launcher may have ignored, because a non-interactive
shell cannot trap a signal it inherited as ignored. It replaces itself with
`sh`, preserving the detached PID and command-line shape.
The child writes `wake.pid` atomically before entering the loop, and the
bounded wait confirms that the new process is running for this exact state
folder and wake target before returning success.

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
