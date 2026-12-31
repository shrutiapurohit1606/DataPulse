"""Structured results and issues returned by transaction ingestion."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pandas as pd

IssueSeverity = Literal["error", "warning"]


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """Describe a validation finding without including source cell values."""

    severity: IssueSeverity
    code: str
    message: str
    column: str | None = None
    row_numbers: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class IngestionResult:
    """Summarize accepted transaction rows and validation findings."""

    source: Path
    data: pd.DataFrame
    rows_read: int
    rows_accepted: int
    rows_rejected: int
    issues: tuple[ValidationIssue, ...]

    @property
    def has_errors(self) -> bool:
        """Return whether validation produced any error-severity issue."""
        return any(issue.severity == "error" for issue in self.issues)

