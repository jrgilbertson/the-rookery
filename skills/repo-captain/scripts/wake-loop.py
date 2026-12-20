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

On Linux, start asks systemd --user to spawn a transient service. A separate
session and even a separate systemd scope still let Orca adopt the orphaned
loop and kill it on chat eviction. A service puts both the loop's cgroup and
its parent outside the chat. start replaces exposed loops only once the new
loop is running. If the service cannot start and there is no loop to keep,
start falls back to a new session in the caller's cgroup, as on macOS.

target checks the Orca session first, because a structured chat session also
exports a structworker_* terminal handle that `orca terminal send` rejects.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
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
STARTUP_SECONDS = 10
UNIT_PREFIX = "repo-captain-wake-"
USER_SERVICE = [
    "systemd-run", "--user", "--collect", "--quiet", "--service-type=exec",
    "--property=OOMScoreAdjust=0", "--property=StandardInput=null",
    "--property=StandardOutput=null", "--property=StandardError=null",
]
SYSTEMD_ENV = {
    "INVOCATION_ID", "JOURNAL_STREAM", "NOTIFY_SOCKET", "SYSTEMD_EXEC_PID", "MANAGERPID",
    "MAINPID", "WATCHDOG_PID", "WATCHDOG_USEC", "MEMORY_PRESSURE_WATCH", "MEMORY_PRESSURE_WRITE",
}

LOOP = r'''dir=$1 err='' child=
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
  last=$(date +%s) pending='' sweep=
  last_sweep=$last
  while run sleep 180; do
    now=$(date +%s) due='' had='' claim=$(ls -i "$1/pr-delta.read.json" 2>/dev/null)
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
      pending='' last=$now
      if [ -n "$sweep" ]; then sweep='' last_sweep=$now; fi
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
    # Services use absolute paths. Legacy loops may still have the caller's
    # relative path in argv, even when wake.pid is missing or stale.
    relative = sys.platform.startswith("linux") and not directory.is_absolute()
    delimiter = f" wake {absolute_path(state) if relative else state} "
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
        args = args.rstrip()
        command, sep, destination = args.rpartition(delimiter)
        legacy_relative = relative and not sep
        if legacy_relative:
            command, sep, destination = args.rpartition(f" wake {state} ")
        if not sep or len(destination.split()) != 1 or WAKE_LINE not in command:
            continue
        if legacy_relative:
            # The same relative argument can name another Captain's state.
            try:
                if not (Path(f"/proc/{candidate}/cwd") / directory).samefile(directory):
                    continue
            except FileNotFoundError:
                continue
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


def cgroup(pid):
    lines = Path(f"/proc/{pid}/cgroup").read_text(encoding="utf-8").splitlines()
    return next((line[3:] for line in lines if line.startswith("0::")), None)


def loop_scope(pid):
    try:
        caller, group = cgroup("self"), cgroup(pid)
        if not caller or not group:
            return None
        unit = Path(group).name
        if group == caller or not unit.startswith(UNIT_PREFIX) or not unit.endswith(".service"):
            return "inherited"
        status = Path(f"/proc/{pid}/status").read_text(encoding="utf-8")
        parent = re.search(r"^PPid:\s*(\d+)", status, re.MULTILINE)
        if not parent:
            return None
        ppid = int(parent[1])
        if ppid == 1:
            return "user"
        if Path(f"/proc/{ppid}/comm").read_text(encoding="utf-8").strip() == "systemd":
            manager = cgroup(ppid)
            if manager and Path(manager).name in ("init.scope", f"user@{os.getuid()}.service"):
                return "user"
    except OSError:
        return None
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


def user_service_works():
    try:
        probe = subprocess.run([*USER_SERVICE, "--wait", "true"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return probe.returncode == 0


def forwarded_env_names(env):
    """D-Bus requires UTF-8 and systemd rejects control characters other than tab."""
    names = []
    for name, value in env.items():
        if name in SYSTEMD_ENV or name.startswith(("LISTEN_", "MONITOR_")):
            continue
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) or re.search(r"[\x00-\x08\x0a-\x1f\x7f]", value):
            continue
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            continue
        names.append(name)
    return names


def reset_signals():
    # A shell cannot trap signals it inherited as ignored. Python also ignores PIPE.
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT, signal.SIGUSR1, signal.SIGPIPE):
        signal.signal(sig, signal.SIG_DFL)


def loop_argv(state, target):
    return ["sh", "-c", LOOP, "wake", state, target]


def exec_loop():
    # Keep shell text (especially $$) and arguments out of systemd's ExecStart expansion.
    state = os.environ.pop("WAKE_STATE", "")
    target = os.environ.pop("WAKE_TARGET", "")
    require(state=state, target=target)
    reset_signals()
    os.execvp("sh", loop_argv(state, target))


def launch(state, target, check, repo, operator, scope):
    env = dict(os.environ, PR_CHECK=check, PR_REPO=repo, PR_OPERATOR=operator)
    unit = None
    if scope == "user":
        env.update(WAKE_STATE=state, WAKE_TARGET=target)
        names = forwarded_env_names(env)
        if not {"PR_CHECK", "PR_REPO", "PR_OPERATOR", "WAKE_STATE", "WAKE_TARGET"}.issubset(names):
            return None, None
        unit = f"{UNIT_PREFIX}{secrets.token_hex(6)}.service"
        argv = [*USER_SERVICE, f"--unit={unit}"]
        for name in names:
            argv.extend(["-E", name])  # systemd-run reads the value from env, never argv
        argv.extend(["--", sys.executable, str(Path(__file__).resolve()), "_exec"])
    else:
        reset_signals()
        argv = loop_argv(state, target)
    try:
        child = subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        if unit:
            return None, None
        raise
    return child, unit


def systemctl(*args, timeout):
    try:
        result = subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def absolute_path(path):
    return path if os.path.isabs(path) else str(Path(path).absolute())


def run_loop(state, target, check, repo, operator, scope, existing: set[int] | None = None):
    """Wait for a newly recorded loop. A successful service submission precedes the PID write."""
    if sys.platform.startswith("linux") or scope == "user":
        state = absolute_path(state)
    if scope == "user":
        # The service starts outside the caller's working directory.
        check = absolute_path(check)
    existing = existing or set()
    remove(state, "wake.pid", "wake-exit")
    child, unit = launch(state, target, check, repo, operator, scope)
    if child is None:
        return None
    deadline = time.monotonic() + STARTUP_SECONDS
    next_check = 0
    while time.monotonic() < deadline:
        code = child.poll()
        if code is not None and (code != 0 or not unit):
            return None
        if unit and code == 0 and time.monotonic() >= next_check:
            active = systemctl("show", "--property=ActiveState", "--value", unit, timeout=1)
            if active in ("inactive", "failed"):
                break
            next_check = time.monotonic() + 0.25
        found = scan(state, target)
        if found["status"] == "running" and found["pid"] not in existing:
            if existing and found["exit"] is not None:
                # The old loop exited during launch. Verify the new loop again after cleanup.
                remove(state, "wake-exit")
                continue
            return found["pid"]
        time.sleep(0.05)
    else:
        if child.poll() is None:
            child.send_signal(signal.SIGUSR1)
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        if unit:
            systemctl("stop", unit, timeout=5)
    retire([pid for pid in scan(state, target)["matching"] if pid not in existing])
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
        if scope == "inherited" and user_service_works():
            pid = run_loop(state, target, check, repo, operator, "user", {keep})
            if pid is not None:
                stopped += retire([keep])
                report(action="replaced", pid=pid, scope="user", stopped=stopped)
                return 0
        # The exposed loop can exit during either the probe or the replacement.
        if scope != "inherited" or keep in scan(state, target)["matching"]:
            write_pid(state, keep)
            remove(state, "wake-exit")
            report(action="kept", pid=keep, scope=scope, stopped=stopped)
            return 0
    else:
        scope = "user" if user_service_works() else "inherited"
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
    commands = parser.add_subparsers(dest="command", required=True, metavar="{target,status,start,stop}")
    commands.add_parser("_exec")
    commands.add_parser("target")
    status, starting, stopping = (commands.add_parser(name) for name in ("status", "start", "stop"))
    for command in (status, starting, stopping):
        command.add_argument("state")
        command.add_argument("target")
    for flag in ("--check", "--repo", "--operator"):
        starting.add_argument(flag, required=True)
    stopping.add_argument("--stand-down", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "_exec":
        return exec_loop()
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
