"""Module B: Source monitoring interface (implementation scheduled for Stage 4)."""

from abc import ABC, abstractmethod
from typing import Any

from app.automation.base import DiscoveredItem


class SourceMonitor(ABC):
    """Periodically checks registered websites and feeds while honoring robots.txt."""

    @abstractmethod
    def check_source(
        self,
        source_id: str,
        source_url: str,
        monitoring_method: str,
        config: dict[str, Any] | None = None,
    ) -> list[DiscoveredItem]:
        raise NotImplementedError
