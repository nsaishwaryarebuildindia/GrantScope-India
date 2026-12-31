"""Idempotent seed script for primary categories and core development sectors.

IMPORTANT: Never seeds fabricated opportunities, organisations, sources, or admin credentials.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.taxonomy import Category, Sector

DEFAULT_CATEGORIES: list[dict[str, object]] = [
    {
        "name": "CSR Funding",
        "slug": "csr-funding",
        "description": "Corporate Social Responsibility grants, RFPs, and partnership calls from Indian companies and corporate foundations.",
        "icon": "building-2",
        "display_order": 1,
    },
    {
        "name": "Government Grants & Schemes",
        "slug": "government-grants-schemes",
        "description": "Central and state government funding schemes, ministry grants, tenders, and public-sector calls for proposals.",
        "icon": "landmark",
        "display_order": 2,
    },
    {
        "name": "NGO & Foundation Grants",
        "slug": "ngo-foundation-grants",
        "description": "Grants and fellowships from philanthropic foundations, multilateral agencies, and nonprofit funding networks.",
        "icon": "heart-handshake",
        "display_order": 3,
    },
    {
        "name": "Skill Development & Education",
        "slug": "skill-development-education",
        "description": "Funding for vocational training, foundational literacy, STEM, higher education, and employability initiatives.",
        "icon": "graduation-cap",
        "display_order": 4,
    },
    {
        "name": "Environment & Sustainability",
        "slug": "environment-sustainability",
        "description": "Climate action, conservation, clean energy, water stewardship, waste management, and biodiversity grants.",
        "icon": "leaf",
        "display_order": 5,
    },
    {
        "name": "Rural Development & Livelihood",
        "slug": "rural-development-livelihood",
        "description": "Programs supporting smallholder farmers, FPOs, micro-enterprises, rural infrastructure, and income generation.",
        "icon": "sprout",
        "display_order": 6,
    },
    {
        "name": "Women Empowerment",
        "slug": "women-empowerment",
        "description": "Funding focused on women-led enterprises, self-help groups, gender equality, safety, and maternal health.",
        "icon": "users",
        "display_order": 7,
    },
    {
        "name": "Coffee Board",
        "slug": "coffee-board",
        "description": "Subsidies, research grants, extension schemes, and development announcements from the Coffee Board of India.",
        "icon": "coffee",
        "display_order": 8,
    },
    {
        "name": "Spices Board",
        "slug": "spices-board",
        "description": "Schemes, export promotion programs, quality improvement grants, and calls from the Spices Board of India.",
        "icon": "sparkles",
        "display_order": 9,
    },
    {
        "name": "Plantation Boards",
        "slug": "plantation-boards",
        "description": "Funding schemes and notices from India's statutory plantation boards (including Tea, Rubber, and allied boards).",
        "icon": "trees",
        "display_order": 10,
    },
]

DEFAULT_SECTORS: list[dict[str, str]] = [
    {
        "name": "Education & Literacy",
        "slug": "education-literacy",
        "description": "School education, digital learning, scholarships, and foundational literacy.",
    },
    {
        "name": "Healthcare & Nutrition",
        "slug": "healthcare-nutrition",
        "description": "Primary healthcare, maternal and child nutrition, preventive health, and sanitation.",
    },
    {
        "name": "Agriculture & Allied Activities",
        "slug": "agriculture-allied",
        "description": "Sustainable farming, plantation crops, value chains, and farmer producer organisations.",
    },
    {
        "name": "Livelihood & Skill Development",
        "slug": "livelihood-skill-development",
        "description": "Vocational training, youth employment, micro-enterprise, and financial inclusion.",
    },
    {
        "name": "Environment & Climate Action",
        "slug": "environment-climate-action",
        "description": "Afforestation, renewable energy, biodiversity conservation, and waste management.",
    },
    {
        "name": "Water & Sanitation (WASH)",
        "slug": "water-sanitation",
        "description": "Clean drinking water, watershed management, hygiene, and rural sanitation.",
    },
    {
        "name": "Gender Equality & Women Empowerment",
        "slug": "gender-women-empowerment",
        "description": "Women's leadership, SHGs, economic independence, and safety initiatives.",
    },
    {
        "name": "Rural Development & Infrastructure",
        "slug": "rural-development-infrastructure",
        "description": "Community infrastructure, village ecosystems, and local governance capacity building.",
    },
    {
        "name": "Disaster Relief & Resilience",
        "slug": "disaster-relief-resilience",
        "description": "Emergency response, rehabilitation, and community disaster preparedness.",
    },
    {
        "name": "Technology & Social Innovation",
        "slug": "technology-social-innovation",
        "description": "Civic tech, digital public goods, assistive technology, and social enterprise scaling.",
    },
]


def seed_taxonomy(db: Session) -> tuple[int, int]:
    """Insert missing categories and sectors idempotently. Returns (categories_added, sectors_added)."""
    categories_added = 0
    sectors_added = 0

    for item in DEFAULT_CATEGORIES:
        existing = db.scalar(select(Category).where(Category.slug == item["slug"]))
        if existing is None:
            db.add(Category(**item))
            categories_added += 1

    for item in DEFAULT_SECTORS:
        existing = db.scalar(select(Sector).where(Sector.slug == item["slug"]))
        if existing is None:
            db.add(Sector(**item))
            sectors_added += 1

    db.commit()
    return categories_added, sectors_added


def main() -> None:
    with SessionLocal() as db:
        cats, secs = seed_taxonomy(db)
        print(f"Seed complete: {cats} categories added, {secs} sectors added.")


if __name__ == "__main__":
    main()
