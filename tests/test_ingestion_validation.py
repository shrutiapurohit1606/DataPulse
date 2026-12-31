"""Tests for transaction DataFrame validation."""

import pandas as pd
import pytest

from datapulse.ingestion.validation import REQUIRED_COLUMNS, validate_transactions


@pytest.fixture
def valid_transactions() -> pd.DataFrame:
    """Return two valid transaction records with string identifiers."""
    return pd.DataFrame(
        {
            "transaction_id": ["tx-001", "tx-002"],
            "customer_id": ["cust-001", "cust-002"],
            "product_id": ["prod-001", "prod-002"],
            "transaction_date": ["2025-01-02", "2025-01-03"],
            "quantity": [1, 2],
            "unit_price": [10.5, 0],
            "region": ["West", "East"],
        }
    )


def test_validate_transactions_accepts_valid_rows(
    valid_transactions: pd.DataFrame,
) -> None:
    """Valid records are accepted and numeric/date columns are normalized."""
    accepted, issues = validate_transactions(valid_transactions)

    assert len(accepted) == 2
    assert accepted["transaction_date"].dtype.kind == "M"
    assert pd.api.types.is_numeric_dtype(accepted["quantity"])
    assert pd.api.types.is_numeric_dtype(accepted["unit_price"])
    assert issues == ()


def test_validate_transactions_reports_missing_required_columns(
    valid_transactions: pd.DataFrame,
) -> None:
    """A missing required column rejects all records with one dataset-level error."""
    frame = valid_transactions.drop(columns=["region"])

    accepted, issues = validate_transactions(frame)

    assert accepted.empty
    assert len(issues) == 1
    assert issues[0].severity == "error"
    assert issues[0].code == "missing_required_columns"
    assert "region" in issues[0].message
    assert issues[0].row_numbers == ()


def test_validate_transactions_rejects_missing_values_by_data_row(
    valid_transactions: pd.DataFrame,
) -> None:
    """Null and whitespace-only required values are reported with row numbers."""
    frame = valid_transactions.copy()
    frame.loc[0, "customer_id"] = None
    frame.loc[1, "region"] = "   "
    frame.index = [40, 90]

    accepted, issues = validate_transactions(frame)
    issues_by_column = {issue.column: issue for issue in issues if issue.code == "missing_value"}

    assert accepted.empty
    assert issues_by_column["customer_id"].row_numbers == (1,)
    assert issues_by_column["customer_id"].message == "Required value is missing or blank."
    assert issues_by_column["region"].row_numbers == (2,)


def test_validate_transactions_rejects_every_duplicate_identifier(
    valid_transactions: pd.DataFrame,
) -> None:
    """Every row in a duplicate transaction ID group is rejected."""
    frame = valid_transactions.copy()
    frame["transaction_id"] = [" duplicate ", "duplicate"]

    accepted, issues = validate_transactions(frame)

    assert accepted.empty
    duplicate_issue = next(issue for issue in issues if issue.code == "duplicate_transaction_id")
    assert duplicate_issue.row_numbers == (1, 2)


def test_validate_transactions_flags_invalid_dates(
    valid_transactions: pd.DataFrame,
) -> None:
    """Unparseable non-empty dates are rejected and identified by CSV row number."""
    frame = valid_transactions.copy()
    frame.loc[1, "transaction_date"] = "not-a-date"

    accepted, issues = validate_transactions(frame)

    assert len(accepted) == 1
    date_issue = next(issue for issue in issues if issue.code == "invalid_date")
    assert date_issue.column == "transaction_date"
    assert date_issue.row_numbers == (2,)


@pytest.mark.parametrize(
    ("column", "bad_value"),
    [("quantity", "many"), ("unit_price", "unknown")],
)
def test_validate_transactions_flags_malformed_numeric_values(
    valid_transactions: pd.DataFrame,
    column: str,
    bad_value: str,
) -> None:
    """Non-numeric quantity and price values are rejected separately."""
    frame = valid_transactions.copy()
    frame[column] = frame[column].astype("object")
    frame.loc[0, column] = bad_value

    accepted, issues = validate_transactions(frame)

    assert len(accepted) == 1
    numeric_issue = next(
        issue for issue in issues if issue.code == "invalid_numeric" and issue.column == column
    )
    assert numeric_issue.row_numbers == (1,)


def test_validate_transactions_enforces_quantity_and_price_ranges(
    valid_transactions: pd.DataFrame,
) -> None:
    """Fractional quantities and zero prices pass; invalid bounds reject rows."""
    frame = valid_transactions.copy()
    frame["quantity"] = frame["quantity"].astype("object")
    frame["unit_price"] = frame["unit_price"].astype("object")
    frame.loc[0, "quantity"] = 0.5
    frame.loc[0, "unit_price"] = 0
    frame.loc[1, "quantity"] = 0

    accepted, issues = validate_transactions(frame)

    assert len(accepted) == 1
    assert accepted.iloc[0]["quantity"] == 0.5
    assert accepted.iloc[0]["unit_price"] == 0
    quantity_issue = next(issue for issue in issues if issue.code == "non_positive_quantity")
    assert quantity_issue.row_numbers == (2,)

    frame.loc[1, "quantity"] = 1
    frame.loc[1, "unit_price"] = -0.01
    _, price_issues = validate_transactions(frame)
    price_issue = next(issue for issue in price_issues if issue.code == "negative_unit_price")
    assert price_issue.row_numbers == (2,)


def test_validate_transactions_preserves_extra_columns_as_warning(
    valid_transactions: pd.DataFrame,
) -> None:
    """Extra columns remain in accepted data and generate a warning."""
    frame = valid_transactions.assign(source_system=["a", "b"])

    accepted, issues = validate_transactions(frame)

    assert "source_system" in accepted.columns
    warning = next(issue for issue in issues if issue.code == "extra_columns")
    assert warning.severity == "warning"
    assert warning.row_numbers == ()


def test_validate_transactions_retains_valid_rows_and_does_not_mutate_input(
    valid_transactions: pd.DataFrame,
) -> None:
    """Invalid rows are excluded while the input frame remains unchanged."""
    frame = valid_transactions.copy(deep=True)
    frame.loc[1, "quantity"] = -3
    original = frame.copy(deep=True)

    accepted, issues = validate_transactions(frame)

    pd.testing.assert_frame_equal(frame, original)
    assert accepted["transaction_id"].tolist() == ["tx-001"]
    assert len(accepted) + 1 == len(frame)
    assert any(issue.code == "non_positive_quantity" for issue in issues)


def test_validate_transactions_handles_header_only_data() -> None:
    """A header-only DataFrame produces an explicit warning and zero row counts."""
    frame = pd.DataFrame(columns=REQUIRED_COLUMNS)

    accepted, issues = validate_transactions(frame)

    assert accepted.empty
    assert len(issues) == 1
    assert issues[0].severity == "warning"
    assert issues[0].code == "no_data_rows"


def test_validate_transactions_does_not_expose_cell_values(
    valid_transactions: pd.DataFrame,
) -> None:
    """Validation messages describe rules without including identifier values."""
    frame = valid_transactions.copy()
    frame.loc[0, "transaction_id"] = "private-transaction-value"
    frame.loc[1, "transaction_id"] = "private-transaction-value"

    _, issues = validate_transactions(frame)

    assert all("private-transaction-value" not in issue.message for issue in issues)

