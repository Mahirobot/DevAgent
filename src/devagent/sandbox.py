"""Sandboxed subprocess execution.

Every tool that executes code (``ruff``, ``pylint``, generated ``pytest`` runs) goes
through :func:`run_in_sandbox`. Callers pass a fixed argv template for one of those
three executables -- the LLM never chooses or supplies the command to run, and input
is never passed through a shell.

Network isolation: this module does not open sockets itself, but it also cannot
revoke network access from a subprocess on its own. The sandbox assumes the host
(container image / CI runner) already restricts egress for the process tree; see
the Dockerfile and CI workflow for where that's enforced.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

DEFAULT_TIMEOUT_SECONDS = 30
DEFAULT_CPU_SECONDS = 20
DEFAULT_ADDRESS_SPACE_BYTES = 1024 * 1024 * 1024  # 1 GiB


class SandboxResult(NamedTuple):
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool


def _make_preexec_fn(cpu_seconds: int, address_space_bytes: int):
    """Build a preexec_fn that applies POSIX resource caps in the child process.

    Only ever called on POSIX platforms (guarded in run_in_sandbox); the internal
    try/except additionally handles containers/kernels that reject a given limit.
    """

    def _apply_limits() -> None:
        try:
            import resource

            resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
            resource.setrlimit(
                resource.RLIMIT_AS, (address_space_bytes, address_space_bytes)
            )
        except Exception:
            pass

    return _apply_limits


def run_in_sandbox(
    argv: list[str],
    files: dict[str, str],
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    cpu_seconds: int = DEFAULT_CPU_SECONDS,
    address_space_bytes: int = DEFAULT_ADDRESS_SPACE_BYTES,
) -> SandboxResult:
    """Run ``argv`` in a fresh temp directory that contains only ``files``.

    Args:
        argv: The full argument list to execute (e.g. ``["ruff", "check", "f.py"]``).
            Always run with ``shell=False``; never build this from a raw string.
        files: Mapping of relative filename -> text content. These are the only
            files visible to the subprocess; the directory is deleted afterward.
        timeout: Wall-clock seconds before the process is killed.
        cpu_seconds: POSIX-only CPU-time rlimit (no-op on Windows).
        address_space_bytes: POSIX-only address-space rlimit (no-op on Windows).

    Returns:
        A SandboxResult. Subprocess failures (non-zero exit) and timeouts are both
        reported through the result rather than raised.
    """
    if not argv:
        raise ValueError("argv must be a non-empty list of strings")

    with tempfile.TemporaryDirectory(prefix="devagent-sandbox-") as tmpdir:
        tmp_path = Path(tmpdir).resolve()
        for name, content in files.items():
            dest = (tmp_path / name).resolve()
            if dest != tmp_path and tmp_path not in dest.parents:
                raise ValueError(f"file path escapes sandbox directory: {name!r}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")

        preexec_fn = None
        if sys.platform != "win32":
            preexec_fn = _make_preexec_fn(cpu_seconds, address_space_bytes)

        try:
            proc = subprocess.run(
                argv,
                cwd=tmp_path,
                capture_output=True,
                text=True,
                timeout=timeout,
                shell=False,
                preexec_fn=preexec_fn,
            )
            return SandboxResult(
                exit_code=proc.returncode,
                stdout=proc.stdout,
                stderr=proc.stderr,
                timed_out=False,
            )
        except subprocess.TimeoutExpired as exc:
            stdout = exc.stdout if isinstance(exc.stdout, str) else ""
            stderr = exc.stderr if isinstance(exc.stderr, str) else ""
            return SandboxResult(exit_code=-1, stdout=stdout, stderr=stderr, timed_out=True)
        except FileNotFoundError as exc:
            return SandboxResult(
                exit_code=-1, stdout="", stderr=f"executable not found: {exc}", timed_out=False
            )
