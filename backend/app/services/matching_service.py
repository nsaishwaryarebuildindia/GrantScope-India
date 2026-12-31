"""Phase 5: Transparent, deterministic NGO-to-Opportunity matching engine.

Never claims eligibility when required information is missing or unspecified.
"""

import re
from datetime import datetime, timezone
from typing import Any

from app.models.ngo import NGOProfile
from app.models.opportunity import Opportunity


_YEARS_EXP_RE = re.compile(r"(?:minimum|at least|min\.?)\s+(\d{1,2})\s+years?", re.IGNORECASE)


def evaluate_match(profile: NGOProfile, opp: Opportunity) -> dict[str, Any]:
    """Compare an NGO profile against a published opportunity and explain every factor."""
    score = 0
    max_score = 0
    reasons: list[str] = []
    insufficient_info: list[str] = []

    # 1. Sector alignment (30 pts)
    max_score += 30
    ngo_sectors = {s.strip().lower() for s in (profile.focus_sectors or []) if s.strip()}
    opp_sector_slug = opp.sector.slug.lower() if opp.sector else None
    opp_sector_name = opp.sector.name.lower() if opp.sector else None
    if not ngo_sectors or not opp_sector_slug:
        insufficient_info.append("Sector alignment cannot be confirmed (missing NGO or opportunity sector).")
    elif opp_sector_slug in ngo_sectors or (opp_sector_name and opp_sector_name in ngo_sectors):
        score += 30
        reasons.append(f"Strong sector match: {opp.sector.name}.")
    else:
        reasons.append("Different primary focus sector.")

    # 2. Geographic eligibility (25 pts)
    max_score += 25
    geo_text = (opp.geographic_eligibility or "").lower()
    opp_states = {s.strip().lower() for s in (opp.state_eligibility or []) if s.strip()}
    ngo_state = (profile.state or "").strip().lower()
    if not geo_text and not opp_states:
        insufficient_info.append("Geographic eligibility is not specified on the opportunity.")
    elif "pan-india" in geo_text or "all india" in geo_text or "across india" in geo_text:
        score += 25
        reasons.append("Opportunity covers Pan-India.")
    elif not ngo_state:
        insufficient_info.append("Add your NGO's state to evaluate geographic eligibility.")
    elif ngo_state in opp_states or ngo_state in geo_text:
        score += 25
        reasons.append(f"Matches operating state: {profile.state}.")
    else:
        reasons.append(f"Opportunity targets a different geography than {profile.state}.")

    # 3. Registration requirements (25 pts)
    max_score += 25
    reg_text = (opp.registration_requirements or "").lower()
    if not reg_text:
        insufficient_info.append("Registration requirements (12A/80G/CSR-1/FCRA) are not specified.")
    else:
        checked = 0
        matched = 0
        for code, has_it in (
            ("12a", profile.has_12a),
            ("80g", profile.has_80g),
            ("csr-1", profile.has_csr1),
            ("fcra", profile.has_fcra),
        ):
            if code in reg_text:
                checked += 1
                if has_it:
                    matched += 1
        if checked == 0:
            insufficient_info.append("Registration requirements mention criteria needing manual check.")
        elif matched == checked:
            score += 25
            reasons.append("Profile holds all mentioned registration certificates.")
        else:
            partial = int(25 * (matched / checked))
            score += partial
            reasons.append(f"Meets {matched} of {checked} mentioned registration requirements.")

    # 4. Organisation type / eligibility text (20 pts)
    max_score += 20
    elig_text = (opp.eligible_applicants or "").lower()
    if not elig_text:
        insufficient_info.append("Eligible applicant criteria are not specified.")
    elif any(k in elig_text for k in ("ngo", "nonprofit", "non-profit", "society", "trust", "section 8")):
        score += 20
        reasons.append("Opportunity accepts NGO / nonprofit organisations.")
    else:
        reasons.append("Review eligible applicant details manually.")

    # 5. Experience requirement (advisory / +10 bonus when explicitly stated)
    exp_match = _YEARS_EXP_RE.search(f"{elig_text} {reg_text}")
    if exp_match:
        max_score += 10
        req_years = int(exp_match.group(1))
        if profile.year_established is None:
            insufficient_info.append(
                f"Add year established to verify the {req_years}-year experience requirement."
            )
        else:
            years_active = max(0, datetime.now(timezone.utc).year - profile.year_established)
            if years_active >= req_years:
                score += 10
                reasons.append(f"Meets {req_years}+ year experience requirement ({years_active} years).")
            else:
                reasons.append(
                    f"Requires {req_years}+ years of experience; profile shows {years_active} year(s)."
                )

    normalized_score = round((score / max_score) * 100) if max_score > 0 else 0
    if insufficient_info and score == 0:
        eligibility_status = "insufficient_information"
    elif normalized_score >= 70 and not insufficient_info:
        eligibility_status = "strong_match"
    elif normalized_score >= 40:
        eligibility_status = "partial_match"
    else:
        eligibility_status = "needs_manual_review"

    return {
        "match_score": normalized_score,
        "eligibility_status": eligibility_status,
        "reasons": reasons,
        "insufficient_info": insufficient_info,
    }
