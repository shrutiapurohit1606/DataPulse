"""Read transaction data from CSV files."""

import warnings
from pathlib import Path

import pandas as pd

_IDENTIFIER_COLUMNS = ("transaction_id", "customer_id", "product_id")


class CsvReadError(Exception):
    """Raised when a CSV file cannot be read as a transaction dataset."""


def read_transactions_csv(path: str | Path) -> pd.DataFrame:
    """Read a transaction CSV while preserving identifier strings and source bytes."""
    csv_path = Path(path)

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", pd.errors.ParserWarning)
            return pd.read_csv(
                csv_path,
                dtype={column: "string" for column in _IDENTIFIER_COLUMNS},
                index_col=False,
            )
    except pd.errors.EmptyDataError as exc:
        raise CsvReadError(f"CSV file has no header: {csv_path.name}.") from exc
    except (
        OSError,
        UnicodeDecodeError,
        pd.errors.ParserError,
        pd.errors.ParserWarning,
    ) as exc:
        raise CsvReadError(f"Unable to read CSV file {csv_path.name}.") from exc

