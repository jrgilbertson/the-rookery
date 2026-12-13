#!/usr/bin/env python3
"""Find, start, check and stop the repo-captain's detached wake loop.

  target                                  print this session's wake target
  status STATE TARGET                     report the recorded loop
  start STATE TARGET --check PATH --repo OWNER/NAME --operator LOGIN
  stop STATE TARGET [--stand-down]

status prints one JSON object and exits 0 for `running`, 1 for
`other-target`, `unarmed` or `dead`, and 2 when the check itself failed.
start and stop print that object first, before they clear any file, then one
JSON object saying what they did. Any failed check exits 2.

The loop runs pr-check.py every 180 seconds and sends the wake line when it
exits 10, after 30 minutes since the last wake while $state/wake-heartbeat
exists, and every 2 hours as a sweep on its own clock, so steady delta wakes
never postpone it. Before a sweep wake it deletes any unclaimed
pr-delta.json, even one written on the same tick, so the Captain rereads
everything. The sweep catches what pr-check.py's query windows miss: review
threads older than a pull request's newest 50, and merges pushed out of the
newest 50 merged pull requests. A failed sweep wake retries as a sweep at the
next poll.

A send queues the wake behind a running turn, so the loop sends a delta wake
only when pr-delta.json did not exist before the poll or the Captain claimed
it while the poll ran. An unclaimed file means a wake for it is already
queued or running, and pr-check.py has unioned the new change into it, so a
second wake would only reread the same file. Heartbeat and sweep wakes are
not coalesced.

A failed send is retried at the next poll unless Orca answers with one of
the two errors it documents as permanent for that exact target:
terminal_handle_stale (handles are runtime-scoped, and after an Orca restart
Orca issues a replacement and never revives the old handle) and
terminal_unsupported_for_agent_session (the target is a chat session's
terminal handle, which terminal commands can never address). Everything else
is retried, including agent_unknown and terminal_not_writable: Orca keeps a
closed chat's record and can reopen it under the same session ID, and a
disconnected terminal can reattach. A loop left running after its Captain is
gone is stopped by the next start's deduplication or by stop.

Before the loop exits on its own or on TERM, HUP or INT, it writes
$state/wake-exit through a temporary file and a rename, as it writes
wake.pid. Its reason is send-refused after one of the two permanent errors,
sleep-failed when its timer stops working, pid-write-failed when it cannot
record its PID, or signal-TERM, signal-HUP or signal-INT. The shell waits for
each slow command with an interruptible `wait`, so it can stop the child and
record the signal even during a sleep, poll or send. USR1 is the deliberate
stop and leaves no record, so retiring a duplicate cannot overwrite the
record of the loop that stays.

start launches the loop in a new session, because Codex ends a plain
background job when the command that started it returns, and first resets
TERM, HUP, INT and USR1 to their defaults, because a non-interactive shell
cannot trap a signal it inherited as ignored. Where `systemd-run --user`
works, the loop also gets its own transient user scope. When Orca evicts a
chat session, the systemd scope its processes run in stops and takes every
process in it, and a new session does not leave that scope. For the same
reason start replaces a kept loop that shares another scope, launching the new
loop before it stops the old one, so a failed launch leaves the old loop
running. A user-scope launch that fails or hangs falls back to the caller's
scope, which is also where the loop starts elsewhere, as on macOS.

target checks the Orca session first, because a structured chat session also
exports a structworker_* terminal handle that `orca terminal send` rejects.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import TypedDict


class ScanResult(TypedDict):
    status: str
    pid: int | None
    matching: list[int]
    other: list[int]
    exit: str | None
    scope: str | None

WAKE_LINE = "Wake: run the repo-captain wake routine."
TIMER_FILES = ("wake.pid", "wake-exit", "wake-heartbeat", "ignore-branches")
STARTUP_SECONDS = 2
USER_SCOPE = ["systemd-run", "--user", "--scope", "--collect", "--quiet"]

LOOP = r'''dir=$1 err= child=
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
  quit sleep-failed 1'''


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None


def require(**values):
    for name, value in values.items():
        if not value:
            raise ValueError(f"{name} must be set")


def scan(state, target) -> ScanResult:
    require(state=state, target=target)
    directory = Path(state)
    recorded = read(directory / "wake.pid")
    pid = int(recorded) if recorded and recorded.strip().isdecimal() else None
    # BSD ps uses -U to select a user.
    selector = "-u" if sys.platform.startswith("linux") else "-U"
    table = subprocess.check_output(
        ["ps", "-ww", selector, str(os.getuid()), "-o", "pid=,ppid=,args="],
        text=True, errors="replace", timeout=5,
    )
    caller_pid = os.getppid()
    launcher_pids = {os.getpid(), caller_pid}
    delimiter = f" wake {state} "
    matching, other = [], []
    for line in table.splitlines():
        fields = line.split(None, 2)
        if len(fields) != 3:
            continue
        candidate, ppid, args = fields
        if int(candidate) == caller_pid:
            launcher_pids.add(int(ppid))
        if not args.startswith("sh -c "):
            continue
        command, sep, destination = args.rstrip().rpartition(delimiter)
        if not sep or len(destination.split()) != 1:
            continue
        if WAKE_LINE in command:
            (matching if destination == target else other).append(int(candidate))
    matching = [p for p in matching if p not in launcher_pids]
    other = [p for p in other if p not in launcher_pids]
    record = read(directory / "wake-exit")
    scope = None
    if pid in matching:
        status = "running"
        scope = loop_scope(pid)
    elif pid in other:
        status = "other-target"
    elif recorded is not None or record is not None:
        status = "dead"
    else:
        status = "unarmed"
    return {
        "status": status,
        "pid": pid,
        "matching": matching,
        "other": other,
        "exit": record,
        "scope": scope,
    }


def loop_scope(pid):
    """`user` for a loop in its own systemd-run scope, `inherited` for one in any other, None without cgroups."""
    try:
        caller = Path("/proc/self/cgroup").read_text(encoding="utf-8")
        groups = Path(f"/proc/{pid}/cgroup").read_text(encoding="utf-8")
    except OSError:
        return None
    unified = [line[3:] for line in groups.splitlines() if line.startswith("0::")]
    if not unified:
        return None
    unit = unified[0].rsplit("/", 1)[-1]
    if groups != caller and unit.startswith("run-") and unit.endswith(".scope"):
        return "user"
    return "inherited"


def report(**fields):
    print(json.dumps(fields), flush=True)


def retire(pids):
    stopped = []
    for pid in pids:
        try:
            os.kill(pid, signal.SIGUSR1)
        except ProcessLookupError:
            continue
        stopped.append(pid)
    return stopped


def remove(state, *names):
    for name in names:
        (Path(state) / name).unlink(missing_ok=True)


def write_pid(state, pid):
    tmp = Path(state) / f"wake.pid.{os.getpid()}"
    tmp.write_text(f"{pid}\n", encoding="utf-8")
    os.replace(tmp, Path(state) / "wake.pid")


def user_scope_works():
    if shutil.which("systemd-run") is None:
        return False
    try:
        probe = subprocess.run([*USER_SCOPE, "true"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return probe.returncode == 0


def launch(state, target, check, repo, operator, scope):
    argv = ["sh", "-c", LOOP, "wake", state, target]
    if scope == "user":
        # systemd-run would run sh by its full path; env keeps argv[0] `sh`.
        argv = [*USER_SCOPE, "env", *argv]
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT, signal.SIGUSR1):
        signal.signal(sig, signal.SIG_DFL)
    env = dict(os.environ, PR_CHECK=check, PR_REPO=repo, PR_OPERATOR=operator)
    return subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True)


def run_loop(state, target, check, repo, operator, scope):
    """Launch the loop and return its PID once status reports it running, or None with no launch left."""
    remove(state, "wake.pid", "wake-exit")
    child = launch(state, target, check, repo, operator, scope)
    deadline = time.monotonic() + STARTUP_SECONDS
    while time.monotonic() < deadline:
        found = scan(state, target)
        if found["status"] == "running":
            return found["pid"]
        if child.poll() is not None:
            return None
        time.sleep(0.05)
    # A launch still pending must not start a loop after this reports failure.
    child.send_signal(signal.SIGUSR1)
    try:
        child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()
    return None


def start(state, target, check, repo, operator):
    require(check=check, repo=repo, operator=operator)
    found = scan(state, target)
    report(**found)
    stopped = retire(found["other"])
    if found["matching"]:
        keep = found["pid"] if found["pid"] in found["matching"] else found["matching"][0]
        stopped += retire([pid for pid in found["matching"] if pid != keep])
        scope = loop_scope(keep)
        if scope == "inherited" and user_scope_works():
            # The kept loop would die with the scope it shares; stop it once a loop runs in its own.
            pid = run_loop(state, target, check, repo, operator, "user")
            if pid is not None:
                stopped += retire([keep])
                report(action="replaced", pid=pid, scope="user", stopped=stopped)
                return 0
        write_pid(state, keep)
        remove(state, "wake-exit")
        report(action="kept", pid=keep, scope=scope, stopped=stopped)
        return 0
    scope = "user" if user_scope_works() else "inherited"
    pid = run_loop(state, target, check, repo, operator, scope)
    if pid is None and scope == "user":
        scope = "inherited"
        pid = run_loop(state, target, check, repo, operator, scope)
    if pid is None:
        report(action="failed", pid=None, scope=scope, stopped=stopped)
        return 1
    report(action="launched", pid=pid, scope=scope, stopped=stopped)
    return 0


def stop(state, target, stand_down):
    found = scan(state, target)
    report(**found)
    stopped = retire(found["matching"] if stand_down else found["matching"] + found["other"])
    if not stand_down:
        remove(state, *TIMER_FILES)
    report(stopped=stopped)
    return 0


def wake_target():
    session = os.environ.get("ORCA_AGENT_SESSION_ID", "")
    if session:
        session = "orca_session_id:" + session.removeprefix("orca_session_id:")
        try:
            shown = subprocess.run(["orca", "agent", "show", "--environment", "local", session, "--json"],
                                   capture_output=True, text=True, timeout=30)
            kind = json.loads(shown.stdout)["result"]["kind"]
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
            kind = None
        if kind == "chat":
            print(session)
            return 0
    handle = os.environ.get("ORCA_TERMINAL_HANDLE", "")
    if handle:
        print(handle)
        return 0
    print("wake-loop: no wake target: neither a chat session nor a terminal handle", file=sys.stderr)
    return 1


def main(argv):
    parser = argparse.ArgumentParser(prog="wake-loop.py")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("target")
    status, starting, stopping = (commands.add_parser(name) for name in ("status", "start", "stop"))
    for command in (status, starting, stopping):
        command.add_argument("state")
        command.add_argument("target")
    for flag in ("--check", "--repo", "--operator"):
        starting.add_argument(flag, required=True)
    stopping.add_argument("--stand-down", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "target":
        return wake_target()
    if args.command == "status":
        found = scan(args.state, args.target)
        report(**found)
        return 0 if found["status"] == "running" else 1
    if args.command == "start":
        return start(args.state, args.target, args.check, args.repo, args.operator)
    return stop(args.state, args.target, args.stand_down)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"wake-loop: {error}", file=sys.stderr)
        sys.exit(2)
