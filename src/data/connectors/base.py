"""
ASTRA Base Disruption Connector Interface.

Defines the contract for external intelligence feeds (NOAA, AIS, Port Status)
with exponential backoff retries, rate limiting, and failure containment.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any

from src.context.disruption import DisruptionEvent
from src.utils.logger import get_logger

logger = get_logger(__name__)


class BaseDisruptionConnector(ABC):
    """Abstract connector for external disruption intelligence providers."""

    def __init__(self, name: str, timeout_seconds: float = 10.0, max_retries: int = 3) -> None:
        self.name = name
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self._last_poll_timestamp: float = 0.0

    @abstractmethod
    def fetch_disruptions(self) -> list[DisruptionEvent]:
        """Polls external provider and returns normalized DisruptionEvent objects."""
        raise NotImplementedError

    def execute_with_retry(self, callable_func: Any) -> Any:
        """Executes a network fetch with exponential backoff."""
        attempt = 0
        backoff = 0.5

        while attempt < self.max_retries:
            try:
                return callable_func()
            except Exception as exc:
                attempt += 1
                if attempt >= self.max_retries:
                    logger.error(
                        "Connector '%s' failed after %d retries: %s",
                        self.name,
                        self.max_retries,
                        str(exc),
                    )
                    raise
                logger.warning(
                    "Connector '%s' encounter error on attempt %d: %s. Retrying in %.2fs",
                    self.name,
                    attempt,
                    str(exc),
                    backoff,
                )
                time.sleep(backoff)
                backoff *= 2.0
