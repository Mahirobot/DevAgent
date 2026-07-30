"""Pydantic data models for DevAgent's structured report output."""

from enum import Enum

from pydantic import BaseModel, Field


class Severity(str, Enum):
    blocker = "blocker"
    warning = "warning"
    nit = "nit"


class Finding(BaseModel):
    file: str
    line: int | None = None
    severity: Severity
    title: str
    explanation: str
    suggested_fix: str | None = None
    source: str = "agent"  # "agent" | "ruff" | "pylint"


class GeneratedTest(BaseModel):
    target: str  # function/class the test covers
    code: str  # the pytest source


class TestRunResult(BaseModel):
    passed: int
    failed: int
    errors: int
    output: str


class Report(BaseModel):
    summary: str
    findings: list[Finding] = Field(default_factory=list)
    generated_tests: list[GeneratedTest] = Field(default_factory=list)
    test_run: TestRunResult | None = None
