"""Authenticated symmetric encryption (Fernet) for server-side OAuth tokens.

Uses a dedicated LINKEDIN_TOKEN_ENCRYPTION_KEY environment variable (separate
from JWT SECRET_KEY) so rotating auth signing keys never invalidates stored
OAuth tokens. Never logs keys or plaintext tokens.
"""

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


class TokenEncryptionError(RuntimeError):
    """Raised when token encryption/decryption fails or key is not configured."""


def _get_fernet(override_key: str | None = None) -> Fernet:
    raw = (override_key if override_key is not None else get_settings().linkedin_token_encryption_key).strip()
    if not raw or raw.startswith("CHANGE_ME"):
        raise TokenEncryptionError(
            "LINKEDIN_TOKEN_ENCRYPTION_KEY is not configured. Generate a Fernet key before storing tokens."
        )
    try:
        return Fernet(raw.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise TokenEncryptionError(
            "LINKEDIN_TOKEN_ENCRYPTION_KEY is invalid. Expected a URL-safe base64-encoded 32-byte Fernet key."
        ) from exc


def encrypt_token(plaintext: str, *, key: str | None = None) -> str:
    """Encrypt a plaintext OAuth token into a Fernet ciphertext string."""
    if not plaintext:
        raise TokenEncryptionError("Cannot encrypt an empty token.")
    fernet = _get_fernet(key)
    return fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_token(ciphertext: str, *, key: str | None = None) -> str:
    """Decrypt a Fernet ciphertext back to its plaintext OAuth token."""
    if not ciphertext:
        raise TokenEncryptionError("Cannot decrypt an empty ciphertext.")
    fernet = _get_fernet(key)
    try:
        return fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise TokenEncryptionError(
            "Failed to decrypt token: ciphertext is invalid or encrypted with a different key."
        ) from exc
