"""Module A: Discovery interface (implementation scheduled for Stage 4)."""

from abc import ABC, abstractmethod

from app.automation.base import DiscoveredItem


class DiscoveryService(ABC):
    """Finds candidate funding announcements from configured sources."""

    @abstractmethod
    def discover(self, source_id: str, source_url: str) -> list[DiscoveredItem]:
        """Return candidate announcements without bypassing access controls."""
        raise NotImplementedError
