"""Secure CLI utility for creating the first (or additional) admin user.

Never hardcodes a password. Prompts securely via getpass().

Usage:
    python -m app.create_admin --email admin@example.org --full-name "Admin Name" --role super_admin
"""

import argparse
import getpass
import sys

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.automation import AdminUser, AutomationLog
from app.models.enums import AdminRole, LogLevel


def create_admin_account(email: str, full_name: str, password: str, role: str) -> None:
    normalized_email = email.strip().lower()
    if "@" not in normalized_email or len(normalized_email) < 5:
        raise ValueError("Please provide a valid email address.")
    if len(password) < 12:
        raise ValueError("Password must be at least 12 characters long.")
    valid_roles = {r.value for r in AdminRole}
    if role not in valid_roles:
        raise ValueError(f"Role must be one of: {', '.join(sorted(valid_roles))}")

    with SessionLocal() as db:
        existing = db.scalar(
            select(AdminUser).where(AdminUser.email == normalized_email)
        )
        if existing is not None:
            raise ValueError(f"Admin user with email '{normalized_email}' already exists.")

        user = AdminUser(
            email=normalized_email,
            full_name=full_name.strip(),
            hashed_password=hash_password(password),
            role=role,
            is_active=True,
        )
        db.add(user)
        db.flush()

        db.add(
            AutomationLog(
                module_name="admin_audit",
                level=LogLevel.INFO.value,
                event_type="admin_user_bootstrap",
                message=f"Admin account created via CLI for {normalized_email} ({role}).",
                details={"admin_id": str(user.id), "role": role},
            )
        )
        db.commit()
        print(f"Created admin user '{normalized_email}' with role '{role}'.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an admin user securely.")
    parser.add_argument("--email", required=True, help="Admin email address")
    parser.add_argument("--full-name", required=True, help="Admin full name")
    parser.add_argument(
        "--role",
        default=AdminRole.SUPER_ADMIN.value,
        choices=[r.value for r in AdminRole],
        help="Admin role",
    )
    args = parser.parse_args()

    password = getpass.getpass("Enter password (min 12 chars): ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        print("Error: passwords do not match.", file=sys.stderr)
        sys.exit(1)

    try:
        create_admin_account(args.email, args.full_name, password, args.role)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
