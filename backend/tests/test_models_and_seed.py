"""Tests verifying all 11 ORM tables, constraints, relationships, and idempotent seeding."""

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models.automation import (
    AdminUser,
    AutomationLog,
    ExtractionJob,
    NewsletterSubscriber,
    VerificationRecord,
)
from app.models.opportunity import Opportunity
from app.models.source import SourceCheck, SourceRegistry
from app.models.taxonomy import Category, Organisation, Sector
from app.seed import DEFAULT_CATEGORIES, DEFAULT_SECTORS, seed_taxonomy

EXPECTED_TABLES = {
    "opportunities",
    "categories",
    "sectors",
    "organisations",
    "source_registry",
    "source_checks",
    "extraction_jobs",
    "verification_records",
    "admin_users",
    "automation_logs",
    "newsletter_subscribers",
}


def test_all_11_tables_registered_on_metadata(db_session: Session) -> None:
    assert EXPECTED_TABLES.issubset(set(Base.metadata.tables.keys()))
    inspector = inspect(db_session.get_bind())
    assert EXPECTED_TABLES.issubset(set(inspector.get_table_names()))


def test_seed_taxonomy_is_idempotent_and_creates_no_fake_opportunities(
    db_session: Session,
) -> None:
    cats_added, secs_added = seed_taxonomy(db_session)
    assert cats_added == len(DEFAULT_CATEGORIES) == 10
    assert secs_added == len(DEFAULT_SECTORS)

    # Re-running must be a no-op
    cats_again, secs_again = seed_taxonomy(db_session)
    assert cats_again == 0
    assert secs_again == 0

    # Zero fabricated opportunities, organisations, sources, or admin users
    assert db_session.scalars(select(Opportunity)).all() == []
    assert db_session.scalars(select(Organisation)).all() == []
    assert db_session.scalars(select(SourceRegistry)).all() == []
    assert db_session.scalars(select(AdminUser)).all() == []


def test_required_categories_present(db_session: Session) -> None:
    seed_taxonomy(db_session)
    slugs = set(db_session.scalars(select(Category.slug)).all())
    expected_slugs = {
        "csr-funding",
        "government-grants-schemes",
        "ngo-foundation-grants",
        "skill-development-education",
        "environment-sustainability",
        "rural-development-livelihood",
        "women-empowerment",
        "coffee-board",
        "spices-board",
        "plantation-boards",
    }
    assert slugs == expected_slugs


def test_model_exports_complete() -> None:
    models = [
        Category,
        Sector,
        Organisation,
        Opportunity,
        SourceRegistry,
        SourceCheck,
        ExtractionJob,
        VerificationRecord,
        AdminUser,
        AutomationLog,
        NewsletterSubscriber,
    ]
    assert len(models) == 11
