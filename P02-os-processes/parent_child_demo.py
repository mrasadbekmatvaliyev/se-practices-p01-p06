#!/usr/bin/env python3
"""P02 — Parent/child process lifecycle demonstration.

Parent spawns a child process; the child prints its PID and PPID, waits for
user input (demonstrating the Blocked/Waiting state), writes a small synthetic
file to disk (demonstrating kernel-mediated filesystem persistence), and exits.
The parent waits for the child to finish and prints the child's exit code.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import sys


DEFAULT_OUTPUT = Path(__file__).resolve().parent / "child_output.txt"


def run_child(output_path: Path) -> int:
    """Execute child process behavior: print IDs, wait for input, write file, exit."""
    pid = os.getpid()
    ppid = os.getppid()
    print(f"[child] Started. PID={pid}, PPID={ppid}", flush=True)

    print("[child] Waiting for user input (blocking on stdin read)...", flush=True)
    try:
        user_note = input("[child] Enter a short note (or press Enter): ").strip()
    except EOFError:
        user_note = "(EOF received)"

    if not user_note:
        user_note = "default-synthetic-payload"

    timestamp = datetime.now(timezone.utc).isoformat()
    payload = (
        f"synthetic_record=ok\n"
        f"child_pid={pid}\n"
        f"parent_pid={ppid}\n"
        f"timestamp_utc={timestamp}\n"
        f"user_note={user_note}\n"
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(payload, encoding="utf-8")
    print(f"[child] Saved synthetic file to: {output_path}", flush=True)
    print(f"[child] Exiting with code 0.", flush=True)
    return 0


def run_parent(output_path: Path) -> int:
    """Spawn a child process, wait for completion, and report its exit code."""
    parent_pid = os.getpid()
    print(f"[parent] Running. PID={parent_pid}", flush=True)

    if hasattr(os, "fork"):
        print("[parent] Calling os.fork() to spawn child process...", flush=True)
        child_pid = os.fork()
        if child_pid == 0:
            # Child branch: perform child work and exit without returning to parent code.
            code = run_child(output_path)
            os._exit(code)

        print(f"[parent] Spawned child PID={child_pid}. Waiting via waitpid()...", flush=True)
        _, wait_status = os.waitpid(child_pid, 0)
        exit_code = os.waitstatus_to_exitcode(wait_status)
    else:
        # Cross-platform fallback (e.g., Windows CreateProcess via subprocess)
        print("[parent] os.fork() unavailable; spawning child via subprocess...", flush=True)
        proc = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--child", "--output", str(output_path)],
            check=False,
        )
        child_pid = proc.pid
        exit_code = proc.returncode

    print(f"[parent] Child PID={child_pid} exited with code={exit_code}", flush=True)
    if output_path.exists():
        print(f"[parent] Verified file persists after child exit: {output_path}", flush=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Parent/child process lifecycle demo")
    parser.add_argument("--child", action="store_true", help="Internal flag for non-fork fallback")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Path for child synthetic file")
    args = parser.parse_args()

    if args.child:
        return run_child(args.output)
    return run_parent(args.output)


if __name__ == "__main__":
    raise SystemExit(main())
