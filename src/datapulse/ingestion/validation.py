"""Validate transaction DataFrames and retain rows that pass all checks."""

import numpy as np
import pandas as pd

from datapulse.ingestion.schemas import ValidationIssue

REQUIRED_COLUMNS = (
    "transaction_id",
    "customer_id",
    "product_id",
    "transaction_date",
    "quantity",
    "unit_price",
    "region",
)
_IDENTIFIER_COLUMNS = ("transaction_id", "customer_id", "product_id", "region")


def _row_numbers(mask: np.ndarray) -> tuple[int, ...]:
    """Convert a positional boolean mask to one-based data-row numbers."""
    return tuple(int(position) + 1 for position in np.flatnonzero(mask))


def _missing_values(series: pd.Series) -> pd.Series:
    """Identify null and whitespace-only values in a column."""
    blank_values = series.astype("string").str.strip().eq("").fillna(False)
    return (series.isna() | blank_values).fillna(False)


def _add_row_error(
    issues: list[ValidationIssue],
    rejected_rows: np.ndarray,
    invalid_mask: pd.Series,
    *,
    code: str,
    message: str,
    column: str,
) -> None:
    """Record a row-level error and mark affected positional rows as rejected."""
    mask = invalid_mask.fillna(False).to_numpy(dtype=bool)
    if not mask.any():
        return

    rejected_rows |= mask
    issues.append(
        ValidationIssue(
            severity="error",
            code=code,
            message=message,
            column=column,
            row_numbers=_row_numbers(mask),
        )
    )


def validate_transactions(
    frame: pd.DataFrame,
) -> tuple[pd.DataFrame, tuple[ValidationIssue, ...]]:
    """Return a normalized copy of valid rows and all validation issues.

    Row numbers are one-based data-row positions, independent of the DataFrame index.
    Rows with any error are excluded; warnings do not reject rows.
    """
    result = frame.copy(deep=True)
    issues: list[ValidationIssue] = []
    extra_columns = tuple(column for column in result.columns if column not in REQUIRED_COLUMNS)

    if extra_columns:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="extra_columns",
                message=f"Additional columns are preserved: {', '.join(extra_columns)}.",
            )
        )

    missing_columns = tuple(column for column in REQUIRED_COLUMNS if column not in result.columns)
    if missing_columns:
        issues.append(
            ValidationIssue(
                severity="error",
                code="missing_required_columns",
                message=f"Required columns are missing: {', '.join(missing_columns)}.",
            )
        )
        return result.iloc[0:0].copy(), tuple(issues)

    if result.empty:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="no_data_rows",
                message="CSV contains the required columns but no transaction rows.",
            )
        )
        return result, tuple(issues)

    rejected_rows = np.zeros(len(result), dtype=bool)

    for column in _IDENTIFIER_COLUMNS:
        result[column] = result[column].astype("string").str.strip()

    for column in REQUIRED_COLUMNS:
        _add_row_error(
            issues,
            rejected_rows,
            _missing_values(result[column]),
            code="missing_value",
            message="Required value is missing or blank.",
            column=column,
        )

    transaction_ids = result["transaction_id"]
    duplicate_ids = transaction_ids.duplicated(keep=False) & transaction_ids.notna()
    _add_row_error(
        issues,
        rejected_rows,
        duplicate_ids,
        code="duplicate_transaction_id",
        message="Transaction ID is duplicated.",
        column="transaction_id",
    )

    dates = pd.to_datetime(result["transaction_date"], errors="coerce", format="mixed")
    invalid_dates = ~_missing_values(result["transaction_date"]) & dates.isna()
    _add_row_error(
        issues,
        rejected_rows,
        invalid_dates,
        code="invalid_date",
        message="Transaction date is not a valid datetime.",
        column="transaction_date",
    )
    result["transaction_date"] = dates

    for column in ("quantity", "unit_price"):
        numeric_values = pd.to_numeric(result[column], errors="coerce")
        invalid_numeric = ~_missing_values(result[column]) & numeric_values.isna()
        non_finite = numeric_values.notna() & ~np.isfinite(numeric_values)
        _add_row_error(
            issues,
            rejected_rows,
            invalid_numeric | non_finite,
            code="invalid_numeric",
            message="Value must be a finite number.",
            column=column,
        )
        result[column] = numeric_values

    _add_row_error(
        issues,
        rejected_rows,
        result["quantity"].notna() & (result["quantity"] <= 0),
        code="non_positive_quantity",
        message="Quantity must be greater than zero.",
        column="quantity",
    )
    _add_row_error(
        issues,
        rejected_rows,
        result["unit_price"].notna() & (result["unit_price"] < 0),
        code="negative_unit_price",
        message="Unit price must be zero or greater.",
        column="unit_price",
    )

    return result.iloc[~rejected_rows].copy(), tuple(issues)

