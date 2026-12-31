"""Module F: Eligibility extraction interface (Stage 5)."""

from abc import ABC, abstractmethod
from typing import Any


class EligibilityExtractor(ABC):
    """Extracts NGO registration and applicant eligibility criteria without fabrication."""

    @abstractmethod
    def extract_eligibility(self, text: str) -> dict[str, Any]:
        raise NotImplementedError
