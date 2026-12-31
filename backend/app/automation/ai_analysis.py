"""Module D: AI analysis interface (Stage 5)."""

from abc import ABC, abstractmethod

from app.automation.base import AIAnalysisResult, ExtractedDocument


class OpportunityAnalyzer(ABC):
    """Determines whether extracted content represents a genuine funding opportunity."""

    @abstractmethod
    def analyze(self, document: ExtractedDocument) -> AIAnalysisResult:
        raise NotImplementedError
