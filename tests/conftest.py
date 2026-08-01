"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def buggy_sample_path() -> Path:
    return FIXTURES_DIR / "buggy_sample.py"


@pytest.fixture
def buggy_sample_source(buggy_sample_path: Path) -> str:
    return buggy_sample_path.read_text(encoding="utf-8")
