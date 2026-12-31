"""Tests verifying GeminiAIProvider request shape, JSON parsing, and honest unconfigured fallback."""

import json
from unittest.mock import MagicMock, patch

import pytest

from app.automation.gemini_adapter import GeminiAIProvider


def test_gemini_adapter_unconfigured_raises() -> None:
    provider = GeminiAIProvider(api_key="", model="gemini-3.5-flash-lite")
    assert provider.is_configured() is False
    with pytest.raises(RuntimeError, match="not configured"):
        provider.analyze_opportunity("Sample text", "https://example.org/call")


def test_gemini_adapter_parses_structured_json_response() -> None:
    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": json.dumps(
                                {
                                    "is_funding_opportunity": True,
                                    "confidence": 0.91,
                                    "opportunity_type": "csr_funding",
                                    "category_slug": "csr-funding",
                                    "sector_slug": "education-literacy",
                                    "funding_amount_text": "INR 20 Lakhs",
                                    "application_deadline_raw": None,
                                    "registration_requirements": "12A and CSR-1",
                                    "geographic_eligibility": "Pan-India",
                                    "short_description": "CSR grant supporting rural schools.",
                                    "needs_verification_fields": ["application_deadline"],
                                    "verification_flags": [],
                                }
                            )
                        }
                    ]
                }
            }
        ]
    }

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    provider = GeminiAIProvider(api_key="ephemeral-test-key", model="gemini-3.5-flash-lite")
    assert provider.is_configured() is True

    with patch("app.automation.gemini_adapter.httpx.Client", return_value=mock_client):
        result = provider.analyze_opportunity(
            "CSR grant supporting rural schools up to INR 20 Lakhs.",
            "https://example.org/csr",
        )

    assert result["provider"] == "gemini"
    assert result["model"] == "gemini-3.5-flash-lite"
    assert result["is_funding_opportunity"] is True
    assert result["funding_amount_text"] == "INR 20 Lakhs"
    assert result["application_deadline_raw"] is None
    assert "Requires manual admin review before publishing." in result["verification_flags"]

    call_args = mock_client.post.call_args
    assert "generativelanguage.googleapis.com" in call_args.args[0]
    assert call_args.kwargs["params"]["key"] == "ephemeral-test-key"
    assert call_args.kwargs["json"]["generationConfig"]["responseMimeType"] == "application/json"
