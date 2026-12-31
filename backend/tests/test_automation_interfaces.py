"""Tests verifying automation interfaces exist and deadline assessment logic works."""

from datetime import date, timedelta

import pytest

from app.automation.ai_provider import UnconfiguredAIProvider
from app.automation.deadline import assess_deadline
from app.core.security import hash_password, verify_password


def test_unconfigured_ai_provider_is_honest() -> None:
    provider = UnconfiguredAIProvider()
    assert provider.provider_name == "unconfigured"
    assert provider.is_configured() is False
    with pytest.raises(RuntimeError, match="not configured"):
        provider.analyze_opportunity("sample text", "https://example.org/grant")


def test_deadline_assessment_states() -> None:
    today = date(2026, 12, 30)

    none_res = assess_deadline(None, reference_date=today)
    assert none_res.is_expired is False
    assert none_res.is_closing_soon is False
    assert none_res.days_remaining is None

    past_res = assess_deadline(today - timedelta(days=2), reference_date=today)
    assert past_res.is_expired is True
    assert past_res.is_closing_soon is False
    assert past_res.days_remaining == -2

    soon_res = assess_deadline(today + timedelta(days=10), reference_date=today)
    assert soon_res.is_expired is False
    assert soon_res.is_closing_soon is True
    assert soon_res.days_remaining == 10

    later_res = assess_deadline(today + timedelta(days=60), reference_date=today)
    assert later_res.is_expired is False
    assert later_res.is_closing_soon is False
    assert later_res.days_remaining == 60


def test_password_hashing_roundtrip() -> None:
    hashed = hash_password("ExampleStrongPassword!123")
    assert hashed != "ExampleStrongPassword!123"
    assert verify_password("ExampleStrongPassword!123", hashed) is True
    assert verify_password("WrongPassword", hashed) is False
