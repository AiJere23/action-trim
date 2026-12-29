"""Core data models for action-trim."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional


class Severity(str, Enum):
    """Severity level of a finding."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"

    @property
    def rank(self) -> int:
        return {Severity.INFO: 1, Severity.WARNING: 2, Severity.ERROR: 3}[self]


class Category(str, Enum):
    """Optimization category for grouping and reporting."""

    COST = "cost"
    SPEED = "speed"
    RELIABILITY = "reliability"
    SECURITY = "security"


@dataclass(frozen=True)
class RuleMeta:
    """Static metadata describing a lint rule."""

    rule_id: str
    slug: str
    title: str
    description: str
    category: Category
    default_severity: Severity
    fixable: bool = False
    estimated_minutes_saved: int = 0
    docs_url: str = ""


@dataclass(frozen=True)
class FixPatch:
    """A surgical, comment-preserving line insertion, replacement, or deletion patch.

    Line numbers are 1-based inclusive indices into the original file lines.
    - Insertion before line N: `start_line=N, end_line=N-1, new_lines=[...]`
    - Insertion after line N: `start_line=N+1, end_line=N, new_lines=[...]`
    - Replacement of lines [start..end]: `start_line=start, end_line=end, new_lines=[...]`
    - Deletion of lines [start..end]: `start_line=start, end_line=end, new_lines=[]`
    """

    file_path: Path
    start_line: int
    end_line: int
    new_lines: List[str]
    description: str


@dataclass
class Finding:
    """A single diagnostic emitted by a rule."""

    rule_id: str
    slug: str
    severity: Severity
    category: Category
    file_path: Path
    line: int
    message: str
    suggestion: str
    estimated_minutes_saved: int = 0
    fix: Optional[FixPatch] = None


@dataclass
class StepNode:
    """Parsed step inside a GitHub Actions job."""

    index: int
    line: int
    end_line: int
    indent: int
    name: Optional[str] = None
    uses: Optional[str] = None
    uses_line: Optional[int] = None
    run: Optional[str] = None
    run_line: Optional[int] = None
    run_end_line: Optional[int] = None
    with_params: Dict[str, str] = field(default_factory=dict)
    with_param_lines: Dict[str, int] = field(default_factory=dict)
    with_line: Optional[int] = None
    with_end_line: Optional[int] = None


@dataclass
class JobNode:
    """Parsed job under top-level `jobs:`."""

    job_id: str
    line: int
    end_line: int
    indent: int
    runs_on: Optional[str] = None
    runs_on_line: Optional[int] = None
    timeout_minutes: Optional[str] = None
    permissions_line: Optional[int] = None
    concurrency_line: Optional[int] = None
    uses: Optional[str] = None  # reusable workflow call
    has_matrix: bool = False
    matrix_line: Optional[int] = None
    fail_fast: Optional[str] = None
    fail_fast_line: Optional[int] = None
    steps: List[StepNode] = field(default_factory=list)
    first_property_line: Optional[int] = None
    property_indent: int = 4


@dataclass
class TriggerInfo:
    """Parsed top-level `on:` trigger block."""

    line: int
    end_line: int
    events: Dict[str, int] = field(default_factory=dict)  # event_name -> 1-based line
    event_has_branches: Dict[str, bool] = field(default_factory=dict)
    event_has_paths: Dict[str, bool] = field(default_factory=dict)
    event_has_paths_ignore: Dict[str, bool] = field(default_factory=dict)
    event_has_tags: Dict[str, bool] = field(default_factory=dict)


@dataclass
class WorkflowDoc:
    """Structured representation of a GitHub Actions workflow YAML file."""

    file_path: Path
    raw_text: str
    lines: List[str]
    name: Optional[str] = None
    name_line: Optional[int] = None
    trigger: Optional[TriggerInfo] = None
    permissions_line: Optional[int] = None
    concurrency_line: Optional[int] = None
    concurrency_cancel_in_progress: Optional[bool] = None
    jobs_line: Optional[int] = None
    jobs: List[JobNode] = field(default_factory=list)
    repo_root: Optional[Path] = None


@dataclass
class AuditReport:
    """Aggregated audit output across one or more workflow files."""

    root_path: Path
    workflows: List[WorkflowDoc]
    findings: List[Finding]
    score: int
    grade: str
    fixes_applied: int = 0
    estimated_monthly_minutes_at_risk: int = 0

    @property
    def error_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.WARNING)

    @property
    def info_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.INFO)

    @property
    def fixable_count(self) -> int:
        return sum(1 for f in self.findings if f.fix is not None)
