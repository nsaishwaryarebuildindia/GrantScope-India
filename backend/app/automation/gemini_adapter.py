"""Phase 2: Google Gemini REST adapter & provider selector.

Stays safely inactive until GEMINI_API_KEY is configured.
Uses httpx directly (no extra SDK dependency) against the Gemini GenerateContent REST API.
Never fabricates missing fields: prompts explicitly instruct Gemini to return null for unknowns.
"""

import json
import re
from typing import Any

import httpx

from app.automation.ai_provider import AIProvider
from app.automation.mock_ai_provider import MockAIProvider
from app.core.config import get_settings

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

EXTRACTION_SYSTEM_PROMPT = """You extract structured funding opportunity data from public Indian CSR, NGO grant, and government scheme announcements.
Return ONLY valid JSON with these keys:
- is_funding_opportunity (boolean)
- confidence (number between 0 and 1)
- opportunity_type ("csr_funding" | "government_grant" | "foundation_grant" | "tender" | "rfp" | "call_for_proposals" | "fellowship" | "subsidy" | "other")
- category_slug (MUST be one of: "csr-funding", "government-grants-schemes", "ngo-foundation-grants", "skill-development-education", "environment-sustainability", "rural-development-livelihood", "women-empowerment", "coffee-board", "spices-board", "plantation-boards", or null)
- sector_slug (MUST be one of: "agriculture-allied", "disaster-relief-resilience", "education-literacy", "environment-climate-action", "gender-women-empowerment", "healthcare-nutrition", "livelihood-skill-development", "rural-development-infrastructure", "technology-social-innovation", "water-sanitation", or null)
- funding_amount_text (string or null)
- announcement_date_raw (string or null)
- opening_date_raw (string or null)
- application_deadline_raw (string or null)
- financial_year (string or null, e.g. "FY 2027-28")
- eligible_applicants (string or null)
- is_ngo_eligible (boolean or null)
- registration_requirements (string or null)
- geographic_eligibility (string or null)
- short_description (string or null)
- needs_verification_fields (array of strings)
- verification_flags (array of strings)

STRICT RULE: Never guess or fabricate funding amounts, deadlines, eligibility, or locations. Return null when not explicitly stated in the text. Use ONLY the allowed category_slug and sector_slug values listed above (otherwise null)."""


def _parse_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("Gemini response JSON must be an object.")
    return data


class GeminiAIProvider(AIProvider):
    """Production adapter calling Google Gemini GenerateContent API over HTTPS."""

    def __init__(self, api_key: str, model: str = "gemini-3.5-flash-lite", timeout: float = 30.0) -> None:
        self._api_key = api_key.strip()
        self._model = model.strip() or "gemini-3.5-flash-lite"
        self._timeout = timeout

    @property
    def provider_name(self) -> str:
        return "gemini"

    def is_configured(self) -> bool:
        return bool(self._api_key)

    def analyze_opportunity(self, text: str, source_url: str) -> dict[str, Any]:
        if not self.is_configured():
            raise RuntimeError(
                "Gemini API key is not configured. Set GEMINI_API_KEY to enable live Gemini extraction."
            )

        endpoint = f"{GEMINI_API_BASE}/{self._model}:generateContent"
        payload: dict[str, Any] = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": (
                                f"{EXTRACTION_SYSTEM_PROMPT}\n\n"
                                f"Source URL: {source_url}\n\n"
                                f"Announcement Text:\n{text[:15000]}"
                            )
                        }
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0.0,
                "responseMimeType": "application/json",
            },
        }

        with httpx.Client(timeout=self._timeout) as client:
            response = client.post(
                endpoint,
                params={"key": self._api_key},
                json=payload,
            )
            response.raise_for_status()
            body = response.json()

        candidates = body.get("candidates") or []
        if not candidates:
            raise RuntimeError("Gemini returned no candidates.")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        raw_output = "".join(str(p.get("text", "")) for p in parts).strip()
        if not raw_output:
            raise RuntimeError("Gemini returned empty text output.")

        parsed = _parse_json_object(raw_output)
        missing = parsed.get("needs_verification_fields")
        if not isinstance(missing, list):
            missing = []
        flags = parsed.get("verification_flags")
        if not isinstance(flags, list):
            flags = []
        if "Requires manual admin review before publishing." not in flags:
            flags.append("Requires manual admin review before publishing.")

        return {
            "is_funding_opportunity": bool(parsed.get("is_funding_opportunity", False)),
            "confidence": float(parsed.get("confidence", 0.5)),
            "provider": self.provider_name,
            "model": self._model,
            "opportunity_type": str(parsed.get("opportunity_type") or "other"),
            "category_slug": parsed.get("category_slug"),
            "sector_slug": parsed.get("sector_slug"),
            "funding_amount_text": parsed.get("funding_amount_text"),
            "announcement_date_raw": parsed.get("announcement_date_raw"),
            "opening_date_raw": parsed.get("opening_date_raw"),
            "application_deadline_raw": parsed.get("application_deadline_raw"),
            "financial_year": parsed.get("financial_year"),
            "eligible_applicants": parsed.get("eligible_applicants"),
            "is_ngo_eligible": parsed.get("is_ngo_eligible"),
            "registration_requirements": parsed.get("registration_requirements"),
            "geographic_eligibility": parsed.get("geographic_eligibility"),
            "short_description": parsed.get("short_description"),
            "needs_verification_fields": missing,
            "verification_flags": flags,
        }


def get_ai_provider() -> AIProvider:
    """Return configured AI provider, falling back cleanly to MockAIProvider locally."""
    settings = get_settings()
    if settings.ai_provider.lower() == "gemini" and settings.gemini_configured:
        return GeminiAIProvider(settings.gemini_api_key, settings.gemini_model)
    return MockAIProvider()
