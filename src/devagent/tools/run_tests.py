"""Run generated pytest tests against the file under test, inside the sandbox."""

from __future__ import annotations

import re

from devagent.models import TestRunResult
from devagent.sandbox import SandboxResult, run_in_sandbox

_COUNT_PATTERN = re.compile(r"(\d+) (passed|failed|error)")


def run_generated_tests(
    test_code: str,
    target_filename: str,
    target_source: str,
    test_filename: str = "test_generated.py",
) -> dict:
    """Write `target_source` and `test_code` into a sandbox temp dir and run pytest.

    Never runs against anything outside that temp dir -- the file under test only
    exists as a copy inside the sandbox for the duration of this call.
    """
    files = {target_filename: target_source, test_filename: test_code}
    result = run_in_sandbox(["python", "-m", "pytest", "-q", test_filename], files)
    return _parse_pytest_result(result).model_dump()


def _parse_pytest_result(result: SandboxResult) -> TestRunResult:
    output = result.stdout + result.stderr

    if result.timed_out:
        return TestRunResult(passed=0, failed=0, errors=1, output=output or "pytest timed out")

    counts = {"passed": 0, "failed": 0, "error": 0}
    for match in _COUNT_PATTERN.finditer(output):
        count, label = match.groups()
        counts[label] = int(count)

    errors = counts["error"]
    if not any(counts.values()) and result.exit_code != 0:
        # No parsable summary line at all -- e.g. a collection error or crash.
        errors = 1

    return TestRunResult(
        passed=counts["passed"], failed=counts["failed"], errors=errors, output=output
    )
