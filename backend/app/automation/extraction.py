"""Module C: Content extraction interface (HTML/PDF/RSS/Playwright in Stage 4)."""

from abc import ABC, abstractmethod

from app.automation.base import ExtractedDocument


class ContentExtractor(ABC):
    """Extracts clean text and metadata from permitted public pages or PDFs."""

    @abstractmethod
    def extract(self, url: str) -> ExtractedDocument:
        raise NotImplementedError
