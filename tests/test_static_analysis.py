"""A file with an obvious ruff violation should produce at least one Finding."""

from __future__ import annotations

from devagent.models import Finding
from devagent.tools.static_analysis import run_static_analysis


def test_run_static_analysis_flags_unused_import():
    result = run_static_analysis({"f.py": "import os\n\n\ndef foo():\n    pass\n"})

    findings = result["findings"]
    assert len(findings) >= 1
    assert all(f["source"] == "ruff" for f in findings)
    assert any(f["title"].startswith("F401") for f in findings)

    for f in findings:
        validated = Finding.model_validate(f)
        assert validated.file == "f.py"


def test_run_static_analysis_clean_file_has_no_findings():
    result = run_static_analysis({"clean.py": "def foo():\n    return 1\n"})
    assert result["findings"] == []


def test_run_static_analysis_on_buggy_fixture(buggy_sample_source):
    result = run_static_analysis({"buggy_sample.py": buggy_sample_source})
    assert len(result["findings"]) >= 1
