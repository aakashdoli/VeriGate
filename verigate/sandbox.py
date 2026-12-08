"""Run untrusted (AI-generated) Python in a separate, limited process.

Protections (local, best effort):
  1. Separate process  - a crash or hang cannot take VeriGate down.
  2. Time limits       - wall-clock timeout (kills the whole process group) + CPU-time limit.
  3. Resource limits   - memory, file size and core dumps capped with setrlimit.
                         Memory is enforced on Linux; macOS largely ignores it.
  4. No network / no subprocesses - an audit hook, loaded via sitecustomize.py, raises
                         PermissionError on socket connect/bind/DNS and on process spawning.
  5. Clean environment - the child does NOT inherit our env vars, so API keys never leak.
For the real experiment, run inside Docker (--network none --memory ...), where the kernel
enforces 3 and 4 and determined code (e.g. via ctypes) cannot bypass them.
"""

from __future__ import annotations

import os
import resource
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

BLOCK_MARK = "VERIGATE_SANDBOX_BLOCKED"
MAX_OUTPUT = 20_000  # characters of stdout/stderr we keep

# Loaded automatically at interpreter start-up because its folder is first on PYTHONPATH.
# Audit hooks cannot be removed once added (PEP 578).
GUARD = f'''
import sys
_BLOCKED = ("socket.connect", "socket.bind", "socket.getaddrinfo", "socket.gethostbyname",
            "socket.sendto", "socket.sendmsg", "subprocess.Popen", "os.system", "os.exec",
            "os.posix_spawn", "os.spawn", "os.fork")
def _hook(event, args):
    if event.startswith(_BLOCKED):
        raise PermissionError("{BLOCK_MARK}: " + event)
sys.addaudithook(_hook)
'''


@dataclass
class Result:
    status: str  # "ok" | "error" | "timeout" | "memory" | "blocked"
    returncode: int | None
    stdout: str
    stderr: str
    seconds: float


def _limits(memory_mb: int, cpu_seconds: int):  # type: ignore[no-untyped-def]
    """Return a function that the child runs just before starting Python."""

    def apply() -> None:
        mem = memory_mb * 1024 * 1024
        for res in (resource.RLIMIT_AS, resource.RLIMIT_DATA):
            try:
                resource.setrlimit(res, (mem, mem))
            except (ValueError, OSError):
                pass  # not supported on this OS (e.g. RLIMIT_AS on macOS)
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
        resource.setrlimit(resource.RLIMIT_FSIZE, (50 * 1024 * 1024,) * 2)  # no disk filling
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    return apply


def run(
    args: list[str],
    *,
    timeout: float = 10.0,
    memory_mb: int = 512,
    env: dict[str, str] | None = None,
    cwd: str | Path | None = None,
) -> Result:
    """Run `args` (e.g. [sys.executable, "x.py"]) inside the sandbox."""
    with tempfile.TemporaryDirectory() as box:
        Path(box, "sitecustomize.py").write_text(GUARD)
        extra = dict(env or {})
        pythonpath = os.pathsep.join(p for p in (box, extra.pop("PYTHONPATH", "")) if p)
        child_env = {
            "PATH": f"{Path(sys.executable).parent}{os.pathsep}/usr/bin:/bin",
            "HOME": box,
            "PYTHONPATH": pythonpath,
            "PYTHONHASHSEED": "0",  # reproducible hashing / set ordering
            "PYTHONDONTWRITEBYTECODE": "1",
            **extra,
        }
        out_path, err_path = Path(box, "out"), Path(box, "err")
        start = time.monotonic()
        # Output goes to files, not pipes, so a print-bomb cannot fill our memory.
        with out_path.open("wb") as out, err_path.open("wb") as err:
            proc = subprocess.Popen(
                args, stdin=subprocess.DEVNULL, stdout=out, stderr=err, env=child_env,
                cwd=cwd, start_new_session=True,  # own process group, so we can kill all of it
                # preexec_fn is unsafe with threads; VeriGate calls run() from one thread only.
                preexec_fn=_limits(memory_mb, int(timeout) + 1),  # noqa: PLW1509
            )
            timed_out = False
            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        seconds = time.monotonic() - start
        stdout = out_path.read_text(errors="replace")[:MAX_OUTPUT]
        stderr = err_path.read_text(errors="replace")[:MAX_OUTPUT]

    rc = proc.returncode
    if timed_out or rc == -signal.SIGXCPU:
        status = "timeout"
    elif BLOCK_MARK in stderr:
        status = "blocked"
    elif "MemoryError" in stderr or rc == -signal.SIGKILL:
        status = "memory"
    else:
        status = "ok" if rc == 0 else "error"
    return Result(status, None if timed_out else rc, stdout, stderr, seconds)


def run_code(code: str, **kwargs: object) -> Result:
    """Convenience: run a Python source string in the sandbox."""
    with tempfile.TemporaryDirectory() as d:
        script = Path(d, "snippet.py")
        script.write_text(code)
        return run([sys.executable, str(script)], **kwargs)  # type: ignore[arg-type]
