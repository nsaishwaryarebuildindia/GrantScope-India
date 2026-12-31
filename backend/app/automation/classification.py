"""Module E: Classification interface (Stage 5)."""

from abc import ABC, abstractmethod
from typing import Any


class OpportunityClassifier(ABC):
    """Assigns category slug, sector slug, and opportunity type."""

    @abstractmethod
    def classify(self, extracted_fields: dict[str, Any]) -> dict[str, str | None]:
        raise NotImplementedError
