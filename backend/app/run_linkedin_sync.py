"""Standalone one-shot LinkedIn Company Page sync CLI for cron / GitHub Actions.

Runs safely without relying on an in-process daemon thread on Render Free tier:
- Acquires a distributed lock (`linkedin:sync:{conn.id}`) to prevent concurrent syncs.
- Skips cleanly if no active Company Page connection exists or the token is expired.
- Uses ONLY the official LinkedIn Posts API client and existing `ingest_linkedin_posts()`.
- Never auto-publishes opportunities.

Usage:
    python -m app.run_linkedin_sync
"""

import json
import logging
import sys
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.linkedin_client import LinkedInAPIError, LinkedInPostsClient
from app.automation.linkedin_sync import ingest_linkedin_posts
from app.automation.locks import acquire_distributed_lock, release_distributed_lock
from app.core.database import SessionLocal, utcnow
from app.models.linkedin import LinkedInConnection
from app.services.token_encryption import TokenEncryptionError, decrypt_token

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def run_linkedin_sync_once(
    db: Session,
    *,
    count: int = 20,
    posts_client: LinkedInPostsClient | None = None,
) -> dict[str, object]:
    """Execute one distributed-locked LinkedIn sync cycle."""
    conn = db.scalar(select(LinkedInConnection).order_by(LinkedInConnection.created_at.desc()))
    if conn is None or conn.status != "connected" or not conn.access_token_encrypted:
        return {"skipped": True, "reason": "not_connected"}

    if conn.token_expires_at is not None:
        exp = conn.token_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp <= datetime.now(timezone.utc):
            conn.status = "token_expired"
            conn.last_error = "LinkedIn access token has expired. Please reconnect."
            db.commit()
            return {"skipped": True, "reason": "token_expired"}

    lock_handle = acquire_distributed_lock(f"linkedin:sync:{conn.id}", ttl_seconds=300)
    if lock_handle is None:
        return {"skipped": True, "reason": "lock_busy"}

    try:
        try:
            access_token = decrypt_token(conn.access_token_encrypted)
        except TokenEncryptionError as exc:
            conn.last_error = str(exc)
            db.commit()
            return {"skipped": True, "reason": "decryption_failed"}

        client = posts_client or LinkedInPostsClient()
        try:
            posts = client.list_organization_posts(
                organization_urn=conn.organization_urn,
                access_token=access_token,
                count=count,
            )
        except LinkedInAPIError as exc:
            conn.last_sync_at = utcnow()
            conn.last_error = str(exc)
            if exc.status_code == 401:
                conn.status = "token_expired"
            elif exc.status_code == 403:
                conn.status = "error"
            db.commit()
            return {"skipped": False, "error": str(exc), "error_category": exc.error_category}

        summary = ingest_linkedin_posts(db, connection=conn, posts=posts)
        return {"skipped": False, **summary}
    finally:
        release_distributed_lock(lock_handle)


def main() -> int:
    try:
        with SessionLocal() as db:
            summary = run_linkedin_sync_once(db)
        print(json.dumps(summary, default=str))
        return 0
    except Exception as exc:
        logger.error("LinkedIn sync CLI failed: %s", type(exc).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
