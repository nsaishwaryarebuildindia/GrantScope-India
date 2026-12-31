"""Provider-agnostic private object storage and document validation service.

Supports:
- `disabled` (default): refuses uploads/downloads honestly (HTTP 503).
- `memory`: thread-safe in-memory storage strictly for isolated automated tests
  (explicitly blocked when ENVIRONMENT=production).
- `s3`: S3-compatible private bucket storage (Cloudflare R2 target) using boto3.

Never writes NGO certificates to the application server's local filesystem.
Never claims file validation is antivirus/malware scanning (`security_scan_status="unscanned"`).
"""

import hashlib
import io
import logging
import re
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import PurePath
from urllib.parse import quote
from uuid import UUID, uuid4

from pypdf import PdfReader

from app.core.config import get_settings

logger = logging.getLogger(__name__)

VALID_DOC_TYPES = ("12a", "80g", "csr1", "fcra")
DOC_TYPE_TO_PROFILE_FLAG = {
    "12a": "has_12a",
    "80g": "has_80g",
    "csr1": "has_csr1",
    "fcra": "has_fcra",
}
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_SUSPICIOUS_PDF_TOKENS = (b"/JavaScript", b"/JS", b"/OpenAction", b"/Launch")

_ALLOWED_BY_EXT: dict[str, tuple[str, ...]] = {
    ".pdf": ("application/pdf",),
    ".jpg": ("image/jpeg", "image/jpg"),
    ".jpeg": ("image/jpeg", "image/jpg"),
    ".png": ("image/png",),
}
_CANONICAL_MIME: dict[str, str] = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}


class StorageNotConfiguredError(RuntimeError):
    """Raised when document storage is disabled or misconfigured."""


class StorageError(RuntimeError):
    """Raised when an object-storage operation fails."""


class DocumentValidationError(ValueError):
    """Raised when an uploaded document fails security or format validation."""


@dataclass(frozen=True, slots=True)
class ValidatedDocument:
    """Verified metadata produced by magic-byte and structural inspection."""

    sanitized_filename: str
    content_type: str
    extension: str
    file_size_bytes: int
    sha256_checksum: str
    security_scan_status: str = "unscanned"


def sanitize_filename(filename: str | None) -> str:
    """Strip directory traversal and unsafe characters; retain a readable display name."""
    raw = PurePath((filename or "document").replace("\\", "/")).name.strip()
    cleaned = _SAFE_FILENAME_RE.sub("_", raw).strip("._")
    if not cleaned:
        cleaned = "document"
    return cleaned[:180]


def build_object_key(ngo_user_id: UUID, doc_type: str, extension: str) -> str:
    """Build an opaque, non-enumerable private object key (never uses user filename)."""
    safe_type = doc_type.strip().lower()
    if safe_type not in VALID_DOC_TYPES:
        raise DocumentValidationError(f"Unsupported document type: {doc_type}")
    return f"ngo-docs/{ngo_user_id}/{safe_type}/{uuid4().hex}{extension}"


def validate_and_inspect_document(
    *,
    filename: str | None,
    declared_mime: str | None,
    content: bytes,
    max_bytes: int,
) -> ValidatedDocument:
    """Strictly validate size, extension, declared MIME, magic bytes, and PDF structure."""
    if not content:
        raise DocumentValidationError("Uploaded file is empty.")
    if len(content) > max_bytes:
        limit_mb = max_bytes / (1024 * 1024)
        raise DocumentValidationError(f"File exceeds the maximum allowed size of {limit_mb:.0f} MB.")

    safe_name = sanitize_filename(filename)
    ext = PurePath(safe_name).suffix.lower()
    if ext not in _ALLOWED_BY_EXT:
        raise DocumentValidationError("Only PDF, JPEG, and PNG files are permitted.")

    mime = (declared_mime or "").split(";", 1)[0].strip().lower()
    if mime and mime not in _ALLOWED_BY_EXT[ext]:
        raise DocumentValidationError("File MIME type does not match its extension.")

    # Magic-byte signature verification
    if ext == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise DocumentValidationError("File content is not a valid PDF document.")
        _inspect_pdf_structure(content)
    elif ext in (".jpg", ".jpeg"):
        if not content.startswith(b"\xff\xd8\xff"):
            raise DocumentValidationError("File content is not a valid JPEG image.")
    elif ext == ".png":
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            raise DocumentValidationError("File content is not a valid PNG image.")

    checksum = hashlib.sha256(content).hexdigest()
    return ValidatedDocument(
        sanitized_filename=safe_name,
        content_type=_CANONICAL_MIME[ext],
        extension=ext,
        file_size_bytes=len(content),
        sha256_checksum=checksum,
        security_scan_status="unscanned",
    )


def _inspect_pdf_structure(content: bytes) -> None:
    """Reject malformed, encrypted, empty, or active-script PDFs using pypdf."""
    for token in _SUSPICIOUS_PDF_TOKENS:
        if token in content:
            raise DocumentValidationError(
                "PDF contains potentially unsafe active content and was rejected."
            )
    try:
        reader = PdfReader(io.BytesIO(content), strict=False)
        if reader.is_encrypted:
            raise DocumentValidationError("Encrypted or password-protected PDFs are not accepted.")
        if len(reader.pages) < 1:
            raise DocumentValidationError("PDF document contains no readable pages.")
    except DocumentValidationError:
        raise
    except Exception as exc:
        raise DocumentValidationError("PDF document is malformed or unreadable.") from exc


class StorageBackend(ABC):
    """Provider-independent interface for private object storage."""

    @abstractmethod
    def put_object(self, key: str, data: bytes, content_type: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def generate_download_url(
        self,
        key: str,
        *,
        filename: str,
        content_type: str,
        expires_in: int = 120,
    ) -> str:
        raise NotImplementedError

    @abstractmethod
    def delete_object(self, key: str) -> None:
        raise NotImplementedError


class MemoryStorageBackend(StorageBackend):
    """Thread-safe in-memory storage strictly for local/pytest automated testing."""

    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._objects: dict[str, tuple[bytes, str]] = {}

    def put_object(self, key: str, data: bytes, content_type: str) -> None:
        with self._guard:
            self._objects[key] = (bytes(data), content_type)

    def generate_download_url(
        self,
        key: str,
        *,
        filename: str,
        content_type: str,
        expires_in: int = 120,
    ) -> str:
        with self._guard:
            if key not in self._objects:
                raise StorageError("Stored object not found.")
        safe = quote(sanitize_filename(filename))
        return f"memory://private-download/{quote(key, safe='/')}?filename={safe}&ttl={int(expires_in)}"

    def delete_object(self, key: str) -> None:
        with self._guard:
            self._objects.pop(key, None)

    def has_object(self, key: str) -> bool:
        with self._guard:
            return key in self._objects

    def clear(self) -> None:
        with self._guard:
            self._objects.clear()


class S3StorageBackend(StorageBackend):
    """S3-compatible private bucket storage (configured for future Cloudflare R2)."""

    def __init__(
        self,
        *,
        endpoint_url: str,
        bucket: str,
        access_key_id: str,
        secret_access_key: str,
        region_name: str = "auto",
    ) -> None:
        if not (endpoint_url and bucket and access_key_id and secret_access_key):
            raise StorageNotConfiguredError(
                "S3/R2 storage requires endpoint URL, bucket, access key ID, and secret access key."
            )
        try:
            import boto3
            from botocore.config import Config
        except ImportError as exc:
            raise StorageNotConfiguredError(
                "boto3 is not installed. Install boto3 before enabling S3/R2 storage."
            ) from exc

        self._bucket = bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            region_name=region_name or "auto",
            config=Config(signature_version="s3v4"),
        )

    def put_object(self, key: str, data: bytes, content_type: str) -> None:
        try:
            self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                ContentDisposition="attachment",
            )
        except Exception as exc:
            logger.error("Object storage upload failed (%s).", type(exc).__name__)
            raise StorageError("Unable to store document securely.") from exc

    def generate_download_url(
        self,
        key: str,
        *,
        filename: str,
        content_type: str,
        expires_in: int = 120,
    ) -> str:
        safe = sanitize_filename(filename)
        try:
            return self._client.generate_presigned_url(
                ClientMethod="get_object",
                Params={
                    "Bucket": self._bucket,
                    "Key": key,
                    "ResponseContentDisposition": f'attachment; filename="{safe}"',
                    "ResponseContentType": content_type,
                },
                ExpiresIn=max(30, min(600, int(expires_in))),
            )
        except Exception as exc:
            logger.error("Object storage presign failed (%s).", type(exc).__name__)
            raise StorageError("Unable to generate download link.") from exc

    def delete_object(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except Exception as exc:
            logger.error("Object storage delete failed (%s).", type(exc).__name__)
            raise StorageError("Unable to remove document from storage.") from exc


_memory_backend = MemoryStorageBackend()


def get_memory_storage_backend() -> MemoryStorageBackend:
    """Expose the singleton memory backend for test assertions and cleanup."""
    return _memory_backend


def get_storage_backend() -> StorageBackend:
    """Resolve the configured private storage backend. Fails closed when disabled or invalid."""
    settings = get_settings()
    backend = settings.storage_backend.strip().lower()

    if backend == "disabled" or not backend:
        raise StorageNotConfiguredError(
            "Private document storage is currently disabled and not yet configured."
        )

    if backend == "memory":
        if settings.environment.strip().lower() == "production":
            raise StorageNotConfiguredError(
                "In-memory document storage is strictly prohibited in production."
            )
        return _memory_backend

    if backend == "s3":
        return S3StorageBackend(
            endpoint_url=settings.storage_endpoint_url.strip(),
            bucket=settings.storage_bucket.strip(),
            access_key_id=settings.storage_access_key_id.strip(),
            secret_access_key=settings.storage_secret_access_key.strip(),
            region_name=settings.storage_region.strip() or "auto",
        )

    raise StorageNotConfiguredError(f"Unsupported STORAGE_BACKEND: '{backend}'.")
