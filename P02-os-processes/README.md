# P02 — OS Introduction, Kernels & Process Lifecycle

This directory demonstrates how an operating system manages processes, transitions them between execution states, mediates hardware/filesystem access across the user/kernel boundary, and persists files beyond a process's lifetime.

## Files

- [`parent_child_demo.py`](./parent_child_demo.py): Parent process spawns a child process (`os.fork()` on POSIX, `subprocess` fallback on Windows). The child prints its `PID` and `PPID`, blocks waiting for user input on `stdin`, writes a small synthetic file (`child_output.txt`), and exits. The parent blocks in `waitpid()` and prints the child's exit code.

### Running the Demo

```bash
python3 P02-os-processes/parent_child_demo.py
```

---

## 1. Execution Path (User Mode vs. Kernel Mode)

When the child process reads user input or writes `child_output.txt`, the call travels through the following layers:

```
[App Code]  -->  [Runtime / Stdlib]  -->  [OS Interface (Syscall)]  -->  [Kernel]  -->  [Device / Filesystem]  -->  [Result]
(User Mode)         (User Mode)           (User -> Kernel Trap)        (Kernel Mode)      (Kernel / Hardware)      (Kernel -> User)
```

1. **App (User Mode):** `parent_child_demo.py` calls `input(...)` or `output_path.write_text(...)`.
2. **Runtime / Library (User Mode):** Python's I/O stack invokes C standard library wrappers (`libc` `read()`, `openat()`, `write()`, `close()`). User-mode buffers and Python objects live entirely in the process's unprivileged virtual address space.
3. **OS Interface / System Call Boundary (Transition):** `libc` executes a CPU trap/syscall instruction (`syscall` on x86-64 Linux), switching CPU privilege from **User Mode (Ring 3)** to **Kernel Mode (Ring 0)**.
4. **Kernel (Kernel Mode):** The OS kernel validates file descriptors, permissions, and memory pointers, then routes the request to the Virtual File System (VFS) and page cache/scheduler.
5. **Device / Filesystem (Kernel Mode + Hardware):** The filesystem driver (e.g., ext4/btrfs) and block/TTY driver interact with storage controllers or terminal buffers.
6. **Result (Return to User Mode):** The kernel writes the return value (bytes read/written or error `errno`) into CPU registers and restores User Mode execution in the application.

---

## 2. Windows vs. POSIX Process Creation (`fork`, `exec`, `wait`)

| Concept | POSIX (Linux / macOS) | Windows |
| --- | --- | --- |
| **Create process** | `fork()` clones the calling process (copy-on-write address space, inherited open file descriptors). | `CreateProcess()` creates a brand-new process and loads the target executable in a single step—there is no `fork()`. |
| **Replace program image** | `execve()` (and wrappers like `execvp()`) replaces the child's memory image with a new executable while keeping the same PID. | Already handled as part of `CreateProcess()`, which takes the executable path and command line directly. |
| **Wait for termination** | `wait()` / `waitpid()` suspends the parent until the child exits and collects its exit status (reaping the zombie entry). | `WaitForSingleObject()` on the process handle waits for termination, followed by `GetExitCodeProcess()` and `CloseHandle()`. |

In `parent_child_demo.py`, on Linux/POSIX the parent uses `os.fork()` and `os.waitpid()`, so both parent and child run in the same Python program image without calling `exec()`.

---

## 3. Process States: Ready vs. Blocked

- **Ready (Runnable):** The process has everything it needs to execute (instructions, memory, no pending I/O dependency) and is sitting in the OS scheduler's run queue waiting for a CPU core timeslice.
- **Blocked (Waiting / Sleeping):** The process cannot make progress until an external event occurs—for example:
  - The **child** calling `input()` is placed in a **Blocked** state by the kernel while waiting for bytes from `stdin` (keyboard/pipe). It consumes 0 CPU while waiting.
  - The **parent** calling `os.waitpid()` is **Blocked** until the kernel delivers the child's termination event (`SIGCHLD`).
- Once input arrives (or the child exits), the kernel moves the waiting process from **Blocked** back to **Ready**, and the scheduler later dispatches it to **Running**.

---

## 4. Role of the Kernel

The OS kernel acts as the privileged resource manager and isolation boundary:
- **Process & CPU scheduling:** Creates process control blocks (PCBs), assigns PIDs/PPIDs, context-switches CPU cores among runnable processes, and reclaims resources on exit.
- **Memory isolation:** Enforces per-process virtual address spaces so one process cannot corrupt another process's or the kernel's memory.
- **Controlled I/O & Filesystems:** Serializes concurrent hardware access, enforces file permissions, and translates logical file writes into filesystem blocks.

---

## 5. Why Saved Files Persist After Process Exit

A process's **volatile state** (virtual memory, stack, heap, open file descriptor table, CPU registers) belongs only to that process instance and is reclaimed by the kernel as soon as the process terminates and is reaped.

By contrast, when the child opens and writes `child_output.txt` via kernel syscalls (`openat` -> `write` -> `close`), the kernel transfers those bytes into the **filesystem** (kernel page cache flushed to non-volatile storage). The file's metadata (inode, directory entry, permissions) and data blocks are owned by the filesystem—not by the child process's address space—so the file continues to exist on disk long after both child and parent processes have exited.
