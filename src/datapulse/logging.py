"""Centralized logging configuration for DataPulse."""

import logging
import sys

from datapulse.config import Settings

_LOGGER_NAME = "datapulse"
_LOG_FORMAT = "%(asctime)s %(levelname)s [%(name)s] %(message)s"


def configure_logging(settings: Settings | None = None) -> logging.Logger:
    """Configure and return the DataPulse logger without duplicating its handler."""
    app_settings = settings or Settings()
    logger = logging.getLogger(_LOGGER_NAME)
    logger.setLevel(app_settings.log_level)
    logger.propagate = False

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter(_LOG_FORMAT))
        logger.addHandler(handler)

    return logger

