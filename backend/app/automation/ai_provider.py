"""Configurable AI provider interface (live Gemini integration in Stage 5)."""

from abc import ABC, abstractmethod
from typing import Any


class AIProvider(ABC):
    """Provider-agnostic interface for structured extraction and classification."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def is_configured(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def analyze_opportunity(self, text: str, source_url: str) -> dict[str, Any]:
        raise NotImplementedError


class UnconfiguredAIProvider(AIProvider):
    """Honest fallback when no AI credentials have been configured or verified."""

    @property
    def provider_name(self) -> str:
        return "unconfigured"

    def is_configured(self) -> bool:
        return False

    def analyze_opportunity(self, text: str, source_url: str) -> dict[str, Any]:
        raise RuntimeError(
            "AI provider is not configured. Set GEMINI_API_KEY and complete Stage 5 setup."
        )
