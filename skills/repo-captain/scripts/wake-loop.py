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
"""

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

WAKE_LINE = "Wake: run the repo-captain wake routine."
TIMER_FILES = ("wake.pid", "wake-exit", "wake-heartbeat", "ignore-branches")
STARTUP_SECONDS = 2
USER_SCOPE = ["systemd-run", "--user", "--scope", "--collect", "--quiet"]

# The loop body, kept as shell so loops started by earlier skill versions
# match the same command line. Its inputs arrive as PR_CHECK, PR_REPO and
# PR_OPERATOR in the environment and as `wake STATE TARGET` arguments.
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


def scan(state, target):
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
    if pid in matching:
        status = "running"
    elif pid in other:
        status = "other-target"
    elif recorded is not None or record is not None:
        status = "dead"
    else:
        status = "unarmed"
    return dict(status=status, pid=pid, matching=matching, other=other, exit=record)


def report(**fields):
    print(json.dumps(fields), flush=True)


def retire(pids):
    """Send USR1 to verified loops: a deliberate stop leaves no exit record."""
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
        try:
            (Path(state) / name).unlink()
        except FileNotFoundError:
            pass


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


def launch(state, target, check, repo, operator):
    argv = ["sh", "-c", LOOP, "wake", state, target]
    scope = "user" if user_scope_works() else "inherited"
    if scope == "user":
        # systemd-run would run sh by its full path; env keeps argv[0] `sh`.
        argv = [*USER_SCOPE, "env", *argv]
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT, signal.SIGUSR1):
        signal.signal(sig, signal.SIG_DFL)
    env = dict(os.environ, PR_CHECK=check, PR_REPO=repo, PR_OPERATOR=operator)
    child = subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
    return child, scope


def start(state, target, check, repo, operator):
    require(check=check, repo=repo, operator=operator)
    found = scan(state, target)
    report(**found)
    stopped = retire(found["other"])
    if found["matching"]:
        keep = found["pid"] if found["pid"] in found["matching"] else found["matching"][0]
        stopped += retire([pid for pid in found["matching"] if pid != keep])
        if keep != found["pid"]:
            write_pid(state, keep)
        remove(state, "wake-exit")
        report(action="kept", pid=keep, stopped=stopped)
        return 0
    remove(state, "wake.pid", "wake-exit")
    child, scope = launch(state, target, check, repo, operator)
    deadline = time.monotonic() + STARTUP_SECONDS
    while time.monotonic() < deadline:
        if scan(state, target)["status"] == "running":
            report(action="launched", pid=child.pid, scope=scope, stopped=stopped)
            return 0
        if child.poll() is not None:
            break
        time.sleep(0.05)
    report(action="failed", pid=None, scope=scope, stopped=stopped)
    return 1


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
    for name in ("status", "start", "stop"):
        command = commands.add_parser(name)
        command.add_argument("state")
        command.add_argument("target")
    starting = commands.choices["start"]
    for flag in ("--check", "--repo", "--operator"):
        starting.add_argument(flag, required=True)
    commands.choices["stop"].add_argument("--stand-down", action="store_true")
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
