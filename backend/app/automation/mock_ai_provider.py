"""Phase 2: Provider-independent Mock AI Intelligence Engine.

Uses deterministic rule-based extraction on real document text.
NEVER fabricates funding amounts, deadlines, or eligibility criteria:
unknown values remain None and are flagged in `needs_verification_fields`.
"""

import re
from typing import Any

from app.automation.ai_provider import AIProvider

AMOUNT_PATTERN = re.compile(
    r"(?:INR|Rs\.?|₹)\s*[\d,]+(?:\.\d+)?\s*(?:lakh|lakhs|crore|crores|cr|million|thousand)?",
    re.IGNORECASE,
)
DEADLINE_PATTERN = re.compile(
    r"(?:deadline|last date|closing date|apply by|submit by)[:\s-]*"
    r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}|\d{4}-\d{2}-\d{2})",
    re.IGNORECASE,
)
FUNDING_KEYWORDS = (
    "grant",
    "csr",
    "funding",
    "call for proposal",
    "rfp",
    "request for proposal",
    "tender",
    "scheme",
    "subsidy",
    "fellowship",
    "financial assistance",
)
CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("coffee-board", ("coffee board", "coffee grower", "arabica", "robusta")),
    ("spices-board", ("spices board", "cardamom", "pepper", "spice export")),
    ("plantation-boards", ("tea board", "rubber board", "plantation board")),
    ("csr-funding", ("csr", "corporate social responsibility", "csr-1")),
    ("government-grants-schemes", ("ministry of", "government of india", ".gov.in", "central scheme", "state scheme")),
    ("women-empowerment", ("women empowerment", "self help group", "shg", "gender equality", "maternal")),
    ("environment-sustainability", ("climate", "biodiversity", "renewable energy", "conservation", "sustainability", "watershed")),
    ("skill-development-education", ("skill development", "vocational", "education", "literacy", "employability")),
    ("rural-development-livelihood", ("rural development", "livelihood", "fpo", "smallholder", "farmer")),
    ("ngo-foundation-grants", ("foundation", "philanthrop", "nonprofit", "ngo grant")),
]
SECTOR_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("education-literacy", ("education", "literacy", "school", "stem", "learning")),
    ("healthcare-nutrition", ("health", "nutrition", "maternal", "hospital", "medical")),
    ("agriculture-allied", ("agriculture", "farmer", "fpo", "coffee", "spice", "plantation", "crop")),
    ("livelihood-skill-development", ("livelihood", "skill", "vocational", "training", "employment")),
    ("environment-climate-action", ("environment", "climate", "forest", "solar", "biodiversity", "waste")),
    ("water-sanitation", ("water", "sanitation", "wash", "hygiene", "drinking water")),
    ("gender-women-empowerment", ("women", "gender", "girl", "shg")),
    ("rural-development-infrastructure", ("rural", "village", "panchayat", "infrastructure")),
    ("disaster-relief-resilience", ("disaster", "relief", "resilience", "flood", "earthquake")),
    ("technology-social-innovation", ("technology", "digital", "innovation", "civic tech")),
]
REGISTRATION_HINTS = ("12a", "80g", "csr-1", "fcra", "niti aayog", "darpan", "society", "trust", "section 8")


class MockAIProvider(AIProvider):
    """Deterministic local AI provider requiring zero API credentials."""

    @property
    def provider_name(self) -> str:
        return "mock_rule_based"

    def is_configured(self) -> bool:
        return True

    def analyze_opportunity(self, text: str, source_url: str) -> dict[str, Any]:
        lower = text.lower()
        url_lower = source_url.lower()
        combined = f"{lower} {url_lower}"

        keyword_hits = sum(1 for kw in FUNDING_KEYWORDS if kw in combined)
        is_opportunity = keyword_hits >= 1

        # Classify opportunity type honestly.
        if "csr" in combined:
            opp_type = "csr_funding"
        elif "rfp" in combined or "request for proposal" in combined:
            opp_type = "rfp"
        elif "tender" in combined:
            opp_type = "tender"
        elif "call for proposal" in combined:
            opp_type = "call_for_proposals"
        elif "fellowship" in combined:
            opp_type = "fellowship"
        elif "subsidy" in combined:
            opp_type = "subsidy"
        elif ".gov.in" in url_lower or "ministry" in combined or "scheme" in combined:
            opp_type = "government_grant"
        elif "foundation" in combined or "grant" in combined:
            opp_type = "foundation_grant"
        else:
            opp_type = "other"

        # Category & sector classification.
        category_slug = next(
            (slug for slug, words in CATEGORY_RULES if any(w in combined for w in words)),
            None,
        )
        sector_slug = next(
            (slug for slug, words in SECTOR_RULES if any(w in combined for w in words)),
            None,
        )

        # Extract funding amount ONLY if explicitly stated in document text.
        amount_match = AMOUNT_PATTERN.search(text)
        funding_amount_text = amount_match.group(0).strip() if amount_match else None

        # Extract deadline text ONLY if explicitly stated in document text.
        deadline_match = DEADLINE_PATTERN.search(text)
        deadline_raw = deadline_match.group(1).strip() if deadline_match else None

        # Extract registration hints found verbatim.
        found_regs = [hint.upper() for hint in REGISTRATION_HINTS if hint in lower]
        registration_requirements = (
            f"Mentions: {', '.join(found_regs)}" if found_regs else None
        )

        # Geographic hint.
        geographic_eligibility: str | None = None
        if "pan-india" in lower or "across india" in lower or "all india" in lower:
            geographic_eligibility = "Pan-India"

        # Build concise summary from real extracted text (no invented facts).
        clean_summary = re.sub(r"\s+", " ", text).strip()[:280] if text.strip() else None

        # Track missing fields that require human verification.
        needs_verification_fields: list[str] = []
        if not funding_amount_text:
            needs_verification_fields.append("funding_amount")
        if not deadline_raw:
            needs_verification_fields.append("application_deadline")
        if not registration_requirements:
            needs_verification_fields.append("registration_requirements")
        if not geographic_eligibility:
            needs_verification_fields.append("geographic_eligibility")

        # Conservative confidence score based strictly on signal density.
        confidence = min(0.85, round(0.25 + (0.12 * min(keyword_hits, 4)) + (0.06 if amount_match else 0) + (0.06 if deadline_match else 0), 3))

        return {
            "is_funding_opportunity": is_opportunity,
            "confidence": confidence,
            "provider": self.provider_name,
            "model": "deterministic-v1",
            "opportunity_type": opp_type,
            "category_slug": category_slug,
            "sector_slug": sector_slug,
            "funding_amount_text": funding_amount_text,
            "application_deadline_raw": deadline_raw,
            "registration_requirements": registration_requirements,
            "geographic_eligibility": geographic_eligibility,
            "short_description": clean_summary,
            "needs_verification_fields": needs_verification_fields,
            "verification_flags": (
                ["Requires manual admin review before publishing."]
                + (
                    [f"Missing fields: {', '.join(needs_verification_fields)}"]
                    if needs_verification_fields
                    else []
                )
            ),
        }
