"""Tests for DataPulse logging configuration."""

import logging
from collections.abc import Generator

import pytest

from datapulse.config import Settings
from datapulse.logging import configure_logging


@pytest.fixture
def clean_datapulse_logger() -> Generator[logging.Logger, None, None]:
    """Restore the shared DataPulse logger after each test."""
    logger = logging.getLogger("datapulse")
    original_handlers = logger.handlers[:]
    original_level = logger.level
    original_propagate = logger.propagate
    logger.handlers.clear()

    yield logger

    logger.handlers.clear()
    logger.handlers.extend(original_handlers)
    logger.setLevel(original_level)
    logger.propagate = original_propagate


def test_configure_logging_sets_level_and_format(
    clean_datapulse_logger: logging.Logger,
) -> None:
    """Logging configuration sets the requested level and consistent format."""
    settings = Settings(_env_file=None, log_level="DEBUG")

    logger = configure_logging(settings)

    assert logger is clean_datapulse_logger
    assert logger.level == logging.DEBUG
    assert logger.propagate is False
    assert len(logger.handlers) == 1
    assert isinstance(logger.handlers[0], logging.StreamHandler)
    assert logger.handlers[0].formatter is not None
    assert logger.handlers[0].formatter._fmt == (
        "%(asctime)s %(levelname)s [%(name)s] %(message)s"
    )


def test_configure_logging_does_not_add_duplicate_handlers(
    clean_datapulse_logger: logging.Logger,
) -> None:
    """Repeated configuration updates the level without duplicating handlers."""
    configure_logging(Settings(_env_file=None, log_level="INFO"))
    configure_logging(Settings(_env_file=None, log_level="WARNING"))

    assert len(clean_datapulse_logger.handlers) == 1
    assert clean_datapulse_logger.level == logging.WARNING

