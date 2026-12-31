"""Coordinate transaction CSV reading, validation, and result logging."""

import logging
from pathlib import Path

from datapulse.ingestion.readers import CsvReadError, read_transactions_csv
from datapulse.ingestion.schemas import IngestionResult
from datapulse.ingestion.validation import validate_transactions

_LOGGER = logging.getLogger(__name__)


def ingest_transactions_csv(path: str | Path) -> IngestionResult:
    """Read and validate a CSV, returning accepted rows and issue summaries.

    CSV read failures are logged and re-raised as ``CsvReadError``. Data validation
    errors are represented in the result; rows with errors are excluded.
    """
    source = Path(path)

    try:
        frame = read_transactions_csv(source)
    except CsvReadError as exc:
        _LOGGER.error("Unable to read transaction CSV %s: %s", source.name, exc)
        raise

    accepted_data, issues = validate_transactions(frame)
    rows_read = len(frame)
    rows_accepted = len(accepted_data)
    rows_rejected = rows_read - rows_accepted
    error_count = sum(issue.severity == "error" for issue in issues)
    warning_count = sum(issue.severity == "warning" for issue in issues)

    if error_count or warning_count:
        _LOGGER.warning(
            "Transaction CSV %s validation finished: read=%d accepted=%d "
            "rejected=%d errors=%d warnings=%d.",
            source.name,
            rows_read,
            rows_accepted,
            rows_rejected,
            error_count,
            warning_count,
        )
    else:
        _LOGGER.info(
            "Transaction CSV %s validation finished: read=%d accepted=%d rejected=%d.",
            source.name,
            rows_read,
            rows_accepted,
            rows_rejected,
        )

    return IngestionResult(
        source=source,
        data=accepted_data,
        rows_read=rows_read,
        rows_accepted=rows_accepted,
        rows_rejected=rows_rejected,
        issues=issues,
    )

