"""Runs one untrusted Python program with resource limits. Standard library only.

Layers of defence (none of them is a perfect boundary on its own):
  1. the container: non-root user, read-only root fs, all capabilities dropped, no-new-privileges, memory and pids
     limits, and an INTERNAL docker network with no route to the internet (see docker-compose.yml);
  2. per-run rlimits: CPU seconds, address space, file size, open files, no core dumps;
  3. wall-clock timeout with the whole process group killed;
  4. an audit hook inside the child that blocks sockets, process creation, ctypes and writes outside the run
     directory. Audit hooks are a speed bump for a determined attacker, not a sandbox.
The child gets an empty environment, so it cannot read the sandbox token.
For a public, hostile-user deployment use gVisor/Firecracker or a hosted judge (Judge0) instead."""
import os
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time

MAX_OUTPUT = 64 * 1024
MEMORY_BYTES = 256 * 1024 * 1024

WRAPPER = r'''
import os, sys
_RUN_DIR = os.path.realpath(os.getcwd())
_BLOCKED = ("socket.", "subprocess.", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.fork", "os.forkpty",
            "ctypes.", "os.kill", "os.killpg", "shutil.", "os.chmod", "os.chown", "os.symlink", "os.link",
            "os.rename", "os.remove", "os.rmdir", "os.mkdir", "os.truncate", "os.putenv", "os.unsetenv",
            "multiprocessing.", "pty.", "webbrowser.", "mmap.", "resource.setrlimit", "signal.")
def _hook(event, args):
    if event.startswith(_BLOCKED) or event in _BLOCKED:
        raise RuntimeError("blocked by sandbox: " + event)
    if event == "open":
        path, mode, flags = args
        writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or \
                  (isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC))
        if writing and isinstance(path, (str, bytes, os.PathLike)):
            real = os.path.realpath(os.fsdecode(path))
            if not (real == _RUN_DIR or real.startswith(_RUN_DIR + os.sep)) and real not in ("/dev/null",):
                raise RuntimeError("blocked by sandbox: write outside the run directory")
with open(sys.argv[1], "r", encoding="utf-8") as _f:
    _src = _f.read()
sys.addaudithook(_hook)
_globals = {"__name__": "__main__", "__file__": "main.py", "__builtins__": __builtins__}
exec(compile(_src, "main.py", "exec"), _globals)
'''


def _limits(cpu_seconds):
    def apply():
        os.setsid()
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 1))
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_OUTPUT * 2, MAX_OUTPUT * 2))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    return apply


def run_python(code: str, stdin: str = "", time_limit: int = 5) -> dict:
    time_limit = max(1, min(int(time_limit), 10))
    workdir = tempfile.mkdtemp(prefix="run-")
    try:
        with open(os.path.join(workdir, "main.py"), "w", encoding="utf-8") as f:
            f.write(code)
        with open(os.path.join(workdir, "wrapper.py"), "w", encoding="utf-8") as f:
            f.write(WRAPPER)
        out_path, err_path = os.path.join(workdir, ".out"), os.path.join(workdir, ".err")
        started = time.monotonic()
        timed_out = False
        with open(out_path, "wb") as out, open(err_path, "wb") as err:
            proc = subprocess.Popen(
                [sys.executable, "-I", "-B", "wrapper.py", "main.py"], cwd=workdir, stdin=subprocess.PIPE,
                stdout=out, stderr=err, env={"PATH": "/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"},
                preexec_fn=_limits(time_limit), close_fds=True)
            try:
                proc.communicate(stdin.encode("utf-8")[:64 * 1024], timeout=time_limit + 1)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
        elapsed = int((time.monotonic() - started) * 1000)
        with open(out_path, "rb") as f:
            stdout = f.read(MAX_OUTPUT).decode("utf-8", "replace")
        with open(err_path, "rb") as f:
            stderr = f.read(4000).decode("utf-8", "replace")
        cpu_kill = proc.returncode in (-signal.SIGXCPU, -signal.SIGKILL) and not timed_out
        if timed_out or cpu_kill:
            status = "timeout"
        elif proc.returncode == 0:
            status = "ok"
        else:
            status = "runtime_error"
        return {"status": status, "stdout": stdout, "stderr": stderr, "time_ms": elapsed}
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
