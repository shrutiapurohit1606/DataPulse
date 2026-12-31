"""Tests for transaction ingestion orchestration."""

import logging
from pathlib import Path

import pytest

from datapulse.ingestion.readers import CsvReadError
from datapulse.ingestion.service import ingest_transactions_csv

_CSV_HEADER = (
    "transaction_id,customer_id,product_id,transaction_date,quantity,unit_price,region"
)


def _write_csv(path: Path, rows: list[str], header: str = _CSV_HEADER) -> Path:
    """Write a test CSV and return its path."""
    path.write_text(f"{header}\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return path


def test_ingest_transactions_csv_returns_success_result(tmp_path: Path) -> None:
    """A valid file returns accepted records and accurate row counts."""
    source = _write_csv(
        tmp_path / "valid.csv",
        ["tx-1,c-1,p-1,2025-02-01,1.5,0,North"],
    )

    result = ingest_transactions_csv(source)

    assert result.source == source
    assert result.rows_read == 1
    assert result.rows_accepted == 1
    assert result.rows_rejected == 0
    assert result.rows_read == result.rows_accepted + result.rows_rejected
    assert not result.has_errors
    assert result.issues == ()


def test_ingest_transactions_csv_reports_partial_acceptance_and_logs(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Invalid rows are rejected, valid rows retained, counts logged accurately."""
    source = _write_csv(
        tmp_path / "partial.csv",
        [
            "tx-1,c-1,p-1,2025-02-01,1,5,North",
            "tx-2,c-2,p-2,2025-02-02,0,8,South",
            "tx-3,c-3,p-3,2025-02-03,2,9,East",
        ],
    )

    with caplog.at_level(logging.WARNING, logger="datapulse.ingestion.service"):
        result = ingest_transactions_csv(source)

    assert result.rows_read == 3
    assert result.rows_accepted == 2
    assert result.rows_rejected == 1
    assert result.rows_read == result.rows_accepted + result.rows_rejected
    assert result.has_errors
    assert result.data["transaction_id"].tolist() == ["tx-1", "tx-3"]
    assert "read=3 accepted=2 rejected=1 errors=1" in caplog.text


def test_ingest_transactions_csv_rejects_all_duplicate_rows(tmp_path: Path) -> None:
    """Duplicate transaction IDs produce no accepted rows for the duplicate group."""
    source = _write_csv(
        tmp_path / "duplicates.csv",
        [
            "same,c-1,p-1,2025-02-01,1,5,North",
            "unique,c-2,p-2,2025-02-02,1,8,South",
            "same,c-3,p-3,2025-02-03,1,9,East",
        ],
    )

    result = ingest_transactions_csv(source)

    assert result.rows_read == 3
    assert result.rows_accepted == 1
    assert result.rows_rejected == 2
    assert result.data["transaction_id"].tolist() == ["unique"]
    duplicate_issue = next(
        issue for issue in result.issues if issue.code == "duplicate_transaction_id"
    )
    assert duplicate_issue.row_numbers == (1, 3)


def test_ingest_transactions_csv_reports_missing_columns(tmp_path: Path) -> None:
    """A file missing a required column produces an error result with no accepted rows."""
    header = _CSV_HEADER.replace(",region", "")
    source = _write_csv(
        tmp_path / "missing_column.csv",
        ["tx-1,c-1,p-1,2025-02-01,1,5"],
        header=header,
    )

    result = ingest_transactions_csv(source)

    assert result.rows_read == 1
    assert result.rows_accepted == 0
    assert result.rows_rejected == 1
    assert result.has_errors
    assert result.issues[0].code == "missing_required_columns"


def test_ingest_transactions_csv_reports_header_only_input(tmp_path: Path) -> None:
    """A header-only file returns an empty result with a no-data warning."""
    source = tmp_path / "header_only.csv"
    source.write_text(_CSV_HEADER + "\n", encoding="utf-8")

    result = ingest_transactions_csv(source)

    assert result.rows_read == 0
    assert result.rows_accepted == 0
    assert result.rows_rejected == 0
    assert not result.has_errors
    assert result.issues[0].code == "no_data_rows"


def test_ingest_transactions_csv_raises_and_logs_for_empty_file(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A zero-byte file is explicitly reported and logged as a read failure."""
    source = tmp_path / "empty.csv"
    source.write_bytes(b"")

    with (
        caplog.at_level(logging.ERROR, logger="datapulse.ingestion.service"),
        pytest.raises(CsvReadError, match="no header"),
    ):
        ingest_transactions_csv(source)

    assert "Unable to read transaction CSV empty.csv:" in caplog.text


def test_ingest_transactions_csv_preserves_source_and_warns_for_extra_columns(
    tmp_path: Path,
) -> None:
    """Ingestion never changes source bytes and preserves extra data columns."""
    header = f"{_CSV_HEADER},source_system"
    source = _write_csv(
        tmp_path / "extra.csv",
        ["tx-1,c-1,p-1,2025-02-01,1,5,North,etl"],
        header=header,
    )
    original_bytes = source.read_bytes()

    result = ingest_transactions_csv(source)

    assert source.read_bytes() == original_bytes
    assert result.data.loc[0, "source_system"] == "etl"
    assert any(issue.code == "extra_columns" for issue in result.issues)


def test_ingest_transactions_csv_does_not_log_transaction_values(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Validation and summary logs do not disclose transaction or customer IDs."""
    private_transaction_id = "private-transaction-123"
    private_customer_id = "private-customer-456"
    source = _write_csv(
        tmp_path / "sensitive.csv",
        [
            f"{private_transaction_id},{private_customer_id},p-1,2025-02-01,0,5,North",
            f"{private_transaction_id},c-2,p-2,2025-02-02,1,5,South",
        ],
    )

    with caplog.at_level(logging.WARNING, logger="datapulse.ingestion.service"):
        result = ingest_transactions_csv(source)

    output = caplog.text + " ".join(issue.message for issue in result.issues)
    assert private_transaction_id not in output
    assert private_customer_id not in output
