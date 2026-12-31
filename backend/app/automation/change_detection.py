"""P2 Announcement Change Detection and field-level diff builder.

Compares a newly extracted announcement at the same canonical URL against an
existing Opportunity record without mutating the existing verified record.
"""

import re
from typing import Any

from app.automation.freshness import FreshnessAssessment
from app.core.database import utcnow
from app.models.opportunity import Opportunity

CORRIGENDUM_KEYWORDS = (
    "corrigendum",
    "addendum",
    "extension of deadline",
    "deadline extended",
    "last date extended",
    "revised notice",
    "revised schedule",
    "revised deadline",
    "amendment",
    "modified deadline",
    "extended till",
    "extended up to",
    "extended upto",
)


def _norm(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value.strip()).lower()


def detect_corrigendum(text: str | None) -> bool:
    """Return True if announcement text contains explicit corrigendum/extension markers."""
    low = _norm(text)
    if not low:
        return False
    return any(kw in low for kw in CORRIGENDUM_KEYWORDS)


def _existing_pdf_links(existing: Opportunity) -> list[str]:
    payload = existing.raw_extracted_payload or {}
    pdfs = payload.get("inspected_pdfs") if isinstance(payload, dict) else None
    if isinstance(pdfs, list):
        return [str(p).strip() for p in pdfs if str(p).strip()]
    return []


def compare_opportunity_fields(
    *,
    existing: Opportunity,
    new_analysis: dict[str, Any],
    new_freshness: FreshnessAssessment,
    new_pdf_links: list[str],
    combined_text: str,
    new_content_hash: str,
) -> dict[str, Any]:
    """Build a structured diff between an existing Opportunity and newly extracted data."""
    changes: dict[str, dict[str, Any]] = {}
    proposed_values: dict[str, Any] = {}
    changed_fields: list[str] = []
    deadline_change_type: str | None = None

    # 1. Application deadline (extension, reduction, or newly added)
    old_dl = existing.application_deadline
    new_dl = new_freshness.application_deadline
    if new_dl is not None and new_dl != old_dl:
        if old_dl is None:
            deadline_change_type = "added"
        elif new_dl > old_dl:
            deadline_change_type = "extended"
        else:
            deadline_change_type = "reduced"
        changes["application_deadline"] = {
            "old": old_dl.isoformat() if old_dl else None,
            "new": new_dl.isoformat(),
            "change_type": deadline_change_type,
        }
        proposed_values["application_deadline"] = new_dl.isoformat()
        changed_fields.append("application_deadline")

    # 2. Announcement date
    old_ann = existing.announcement_date
    new_ann = new_freshness.announcement_date
    if new_ann is not None and new_ann != old_ann:
        changes["announcement_date"] = {
            "old": old_ann.isoformat() if old_ann else None,
            "new": new_ann.isoformat(),
        }
        proposed_values["announcement_date"] = new_ann.isoformat()
        changed_fields.append("announcement_date")

    # 3. Opening date
    old_open = existing.opening_date
    new_open = new_freshness.opening_date
    if new_open is not None and new_open != old_open:
        changes["opening_date"] = {
            "old": old_open.isoformat() if old_open else None,
            "new": new_open.isoformat(),
        }
        proposed_values["opening_date"] = new_open.isoformat()
        changed_fields.append("opening_date")

    # 4. Eligibility criteria
    new_elig = (new_analysis.get("eligible_applicants") or "").strip() or None
    if new_elig and _norm(new_elig) != _norm(existing.eligible_applicants):
        changes["eligible_applicants"] = {
            "old": existing.eligible_applicants,
            "new": new_elig,
        }
        proposed_values["eligible_applicants"] = new_elig
        changed_fields.append("eligible_applicants")

    # 5. Funding amount text
    new_amt = (new_analysis.get("funding_amount_text") or "").strip() or None
    if new_amt and _norm(new_amt) != _norm(existing.funding_amount_text):
        changes["funding_amount_text"] = {
            "old": existing.funding_amount_text,
            "new": new_amt,
        }
        proposed_values["funding_amount_text"] = new_amt
        changed_fields.append("funding_amount_text")

    # 6. Registration requirements
    new_reg = (new_analysis.get("registration_requirements") or "").strip() or None
    if new_reg and _norm(new_reg) != _norm(existing.registration_requirements):
        changes["registration_requirements"] = {
            "old": existing.registration_requirements,
            "new": new_reg,
        }
        proposed_values["registration_requirements"] = new_reg
        changed_fields.append("registration_requirements")

    # 7. Short description / application instructions summary
    new_short = (new_analysis.get("short_description") or "").strip() or None
    if new_short and existing.short_description and _norm(new_short) != _norm(existing.short_description):
        changes["short_description"] = {
            "old": existing.short_description,
            "new": new_short,
        }
        proposed_values["short_description"] = new_short
        changed_fields.append("short_description")

    # 8. Linked PDFs (added or removed)
    old_pdfs = set(_existing_pdf_links(existing))
    new_pdfs = set(p.strip() for p in new_pdf_links if p.strip())
    added_pdfs = sorted(new_pdfs - old_pdfs)
    removed_pdfs = sorted(old_pdfs - new_pdfs)
    if added_pdfs or removed_pdfs:
        changes["inspected_pdfs"] = {
            "old": sorted(old_pdfs),
            "new": sorted(new_pdfs),
            "added": added_pdfs,
            "removed": removed_pdfs,
        }
        changed_fields.append("inspected_pdfs")

    # 9. Corrigendum / revised notice markers
    corrigendum = detect_corrigendum(combined_text)
    if corrigendum and "corrigendum" not in changed_fields:
        changed_fields.append("corrigendum_notice")

    has_funding_changes = bool(changes) or corrigendum

    summary_parts: list[str] = []
    if deadline_change_type == "extended":
        summary_parts.append(
            f"Deadline extended from {changes['application_deadline']['old']} to {changes['application_deadline']['new']}."
        )
    elif deadline_change_type == "reduced":
        summary_parts.append(
            f"Deadline reduced from {changes['application_deadline']['old']} to {changes['application_deadline']['new']}."
        )
    elif deadline_change_type == "added":
        summary_parts.append(
            f"Deadline added: {changes['application_deadline']['new']}."
        )
    if "eligible_applicants" in changes:
        summary_parts.append("Eligibility criteria changed.")
    if "funding_amount_text" in changes:
        summary_parts.append("Funding amount text changed.")
    if added_pdfs:
        summary_parts.append(f"New linked PDF(s) detected: {len(added_pdfs)}.")
    if corrigendum:
        summary_parts.append("Corrigendum / revision marker detected in announcement text.")

    return {
        "detected_at": utcnow().isoformat(),
        "has_funding_changes": has_funding_changes,
        "corrigendum_detected": corrigendum,
        "deadline_change_type": deadline_change_type,
        "changed_fields": changed_fields,
        "changes": changes,
        "new_pdf_links": added_pdfs,
        "removed_pdf_links": removed_pdfs,
        "proposed_values": proposed_values,
        "new_content_hash": new_content_hash,
        "summary": " ".join(summary_parts) if summary_parts else "No substantive funding-field changes detected.",
        "resolution": "pending",
    }
