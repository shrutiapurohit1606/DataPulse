"""Tests for transaction CSV reading."""

from pathlib import Path

import pandas as pd
import pytest

from datapulse.ingestion.readers import CsvReadError, read_transactions_csv

_CSV_HEADER = (
    "transaction_id,customer_id,product_id,transaction_date,quantity,unit_price,region"
)


def test_read_transactions_csv_preserves_identifier_strings_and_source(
    tmp_path: Path,
) -> None:
    """Identifiers retain leading zeros and the input file remains unchanged."""
    source = tmp_path / "transactions.csv"
    source.write_text(
        f"{_CSV_HEADER}\n00042,00008,00009,2025-01-02,1,2.50,West\n",
        encoding="utf-8",
    )
    original_bytes = source.read_bytes()

    frame = read_transactions_csv(source)

    assert frame.loc[0, "transaction_id"] == "00042"
    assert frame.loc[0, "customer_id"] == "00008"
    assert frame.loc[0, "product_id"] == "00009"
    assert source.read_bytes() == original_bytes


def test_read_transactions_csv_returns_header_only_frame(tmp_path: Path) -> None:
    """A CSV with headers and no records is read as an empty typed frame."""
    source = tmp_path / "header_only.csv"
    source.write_text(_CSV_HEADER + "\n", encoding="utf-8")

    frame = read_transactions_csv(source)

    assert frame.empty
    assert tuple(frame.columns) == tuple(_CSV_HEADER.split(","))


def test_read_transactions_csv_raises_for_empty_file(tmp_path: Path) -> None:
    """A zero-byte file raises a clear CSV read error."""
    source = tmp_path / "empty.csv"
    source.write_bytes(b"")

    with pytest.raises(CsvReadError, match="no header"):
        read_transactions_csv(source)


def test_read_transactions_csv_raises_for_missing_file(tmp_path: Path) -> None:
    """A missing source path is surfaced as CsvReadError."""
    with pytest.raises(CsvReadError, match="Unable to read CSV file"):
        read_transactions_csv(tmp_path / "missing.csv")


def test_read_transactions_csv_wraps_malformed_csv(tmp_path: Path) -> None:
    """Parser failures are wrapped without embedding transaction values."""
    source = tmp_path / "malformed.csv"
    source.write_text(
        f'{_CSV_HEADER}\nprivate-transaction-value,cust-1,p-1,2025-01-01,1,2,"unterminated\n',
        encoding="utf-8",
    )

    with pytest.raises(CsvReadError, match="Unable to read CSV file") as error:
        read_transactions_csv(source)

    assert "private-transaction-value" not in str(error.value)
    assert error.value.__cause__ is not None


def test_read_transactions_csv_rejects_surplus_fields_in_first_record(
    tmp_path: Path,
) -> None:
    """A first data row wider than its header is not silently shifted or truncated."""
    source = tmp_path / "surplus_fields.csv"
    source.write_text(
        f"{_CSV_HEADER}\nprivate-transaction-value,c-1,p-1,2025-01-01,1,2,West,extra\n",
        encoding="utf-8",
    )

    with pytest.raises(CsvReadError, match="Unable to read CSV file") as error:
        read_transactions_csv(source)

    assert "private-transaction-value" not in str(error.value)
    assert isinstance(error.value.__cause__, pd.errors.ParserWarning)

