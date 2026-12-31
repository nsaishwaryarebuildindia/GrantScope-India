"""Module H: Deduplication interface (Stage 5)."""

from abc import ABC, abstractmethod
from uuid import UUID


class DeduplicationService(ABC):
    """Detects duplicate announcements by canonical URL, hash, and title similarity."""

    @abstractmethod
    def find_duplicate_id(
        self,
        *,
        canonical_url: str | None,
        title: str,
        organisation_name: str | None,
    ) -> UUID | None:
        raise NotImplementedError
