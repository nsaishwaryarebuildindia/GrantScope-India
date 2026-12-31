"""Module G: Verification interface (Stage 5)."""

from abc import ABC, abstractmethod
from typing import Any

from app.automation.base import VerificationResult


class OpportunityVerifier(ABC):
    """Checks source authenticity and confirms extracted fields against source content."""

    @abstractmethod
    def verify(self, opportunity_data: dict[str, Any], source_url: str) -> VerificationResult:
        raise NotImplementedError
