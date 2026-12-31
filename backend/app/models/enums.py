"""Shared domain enums stored as validated strings for schema portability."""

from enum import StrEnum


class OpportunityType(StrEnum):
    CSR_FUNDING = "csr_funding"
    GOVERNMENT_GRANT = "government_grant"
    FOUNDATION_GRANT = "foundation_grant"
    TENDER = "tender"
    RFP = "rfp"
    CALL_FOR_PROPOSALS = "call_for_proposals"
    FELLOWSHIP = "fellowship"
    SUBSIDY = "subsidy"
    OTHER = "other"


class OpportunityStatus(StrEnum):
    DISCOVERED = "discovered"
    EXTRACTED = "extracted"
    NEEDS_VERIFICATION = "needs_verification"
    APPROVED = "approved"
    PUBLISHED = "published"
    REJECTED = "rejected"
    DUPLICATE = "duplicate"
    EXPIRED = "expired"
    FAILED_EXTRACTION = "failed_extraction"


class AdminApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CHANGES_REQUESTED = "changes_requested"


class OrganisationType(StrEnum):
    CORPORATE = "corporate"
    GOVERNMENT_MINISTRY = "government_ministry"
    STATUTORY_BOARD = "statutory_board"
    FOUNDATION = "foundation"
    MULTILATERAL = "multilateral"
    NGO = "ngo"
    OTHER = "other"


class SourceType(StrEnum):
    GOVT_WEBSITE = "govt_website"
    MINISTRY = "ministry"
    GRANT_PORTAL = "grant_portal"
    CORPORATE_CSR = "corporate_csr"
    FOUNDATION = "foundation"
    NGO_PLATFORM = "ngo_platform"
    RSS_FEED = "rss_feed"
    ATOM_FEED = "atom_feed"
    NEWS = "news"
    NEWSLETTER = "newsletter"
    AUTHORIZED_API = "authorized_api"


class MonitoringMethod(StrEnum):
    RSS = "rss"
    HTTP_HTML = "http_html"
    PLAYWRIGHT = "playwright"
    PDF = "pdf"
    API = "api"


class SourceCheckStatus(StrEnum):
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    BLOCKED_BY_ROBOTS = "blocked_by_robots"


class ExtractionJobType(StrEnum):
    HTML = "html"
    PDF = "pdf"
    PLAYWRIGHT = "playwright"
    RSS_ITEM = "rss_item"
    AI_ANALYSIS = "ai_analysis"


class ExtractionJobStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    DUPLICATE = "duplicate"


class VerifierType(StrEnum):
    AUTOMATED = "automated"
    ADMIN = "admin"


class VerificationDecision(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_CHANGES = "needs_changes"
    FLAGGED_DUPLICATE = "flagged_duplicate"


class AdminRole(StrEnum):
    SUPER_ADMIN = "super_admin"
    EDITOR = "editor"
    REVIEWER = "reviewer"
    VIEWER = "viewer"


class LogLevel(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
