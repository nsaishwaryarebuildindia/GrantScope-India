"""Module J: Publishing workflow interface (full admin API wiring in Stage 3 & 6)."""

from abc import ABC, abstractmethod
from uuid import UUID


class PublishingService(ABC):
    """Transitions approved opportunities to published status."""

    @abstractmethod
    def publish(self, opportunity_id: UUID, *, actor_admin_id: UUID | None = None) -> bool:
        raise NotImplementedError
