"""Export all SQLAlchemy ORM models so Alembic and metadata discovery see all 11 tables."""

from app.models.automation import (
    AdminUser,
    AutomationLog,
    ExtractionJob,
    NewsletterSubscriber,
    VerificationRecord,
)
from app.models.contact import ContactSubmission
from app.models.linkedin import LinkedInConnection, LinkedInIngestedPost
from app.models.ngo import (
    NGODocument,
    NGOProfile,
    NGOUser,
    Notification,
    OpportunityApplication,
    SavedOpportunity,
)
from app.models.opportunity import Opportunity
from app.models.source import SourceCheck, SourceRegistry
from app.models.taxonomy import Category, Organisation, Sector

__all__ = [
    "Category",
    "Sector",
    "Organisation",
    "Opportunity",
    "SourceRegistry",
    "SourceCheck",
    "ExtractionJob",
    "VerificationRecord",
    "AdminUser",
    "AutomationLog",
    "NewsletterSubscriber",
    "NGOUser",
    "NGOProfile",
    "NGODocument",
    "SavedOpportunity",
    "OpportunityApplication",
    "Notification",
    "ContactSubmission",
    "LinkedInConnection",
    "LinkedInIngestedPost",
]
