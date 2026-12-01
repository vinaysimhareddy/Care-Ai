"""Secure development-only provisioning for predefined Laboratory and Pharmacy accounts."""
import os
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_password_hash
from app.models.user import User, UserRole


def _is_placeholder(value: Optional[str]) -> bool:
    if not value:
        return True
    lowered = value.strip().lower()
    return (
        not lowered
        or lowered.startswith("replace_with_")
        or lowered.startswith("your-")
        or "placeholder" in lowered
        or lowered.endswith("@example.com")
    )


def _provision_single_staff_account(
    db: Session,
    *,
    email: str,
    password: str,
    full_name: str,
    expected_role: UserRole,
) -> Dict[str, str]:
    normalized_email = email.strip().lower()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        # Never overwrite or reset existing accounts
        status = (
            "preserved"
            if existing.role == expected_role
            else "preserved_role_mismatch"
        )
        return {
            "email": normalized_email,
            "role": existing.role.value,
            "status": status,
        }

    user = User(
        email=normalized_email,
        hashed_password=get_password_hash(password),
        full_name=full_name.strip() or expected_role.value,
        role=expected_role,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return {
        "email": normalized_email,
        "role": expected_role.value,
        "status": "created",
    }


def provision_dev_staff_accounts(db: Session) -> List[Dict[str, str]]:
    """
    Provision predefined Lab Technician and Pharmacy Staff accounts from environment variables.
    - Runs only in development mode.
    - Stores passwords only as bcrypt hashes.
    - Never resets or overwrites existing accounts.
    - Never returns or logs plaintext passwords.
    """
    env_mode = (os.getenv("ENVIRONMENT") or settings.ENVIRONMENT or "").strip().lower()
    if env_mode != "development":
        return []

    specs = [
        (
            os.getenv("DEV_LAB_TECH_EMAIL") or settings.DEV_LAB_TECH_EMAIL,
            os.getenv("DEV_LAB_TECH_PASSWORD") or settings.DEV_LAB_TECH_PASSWORD,
            os.getenv("DEV_LAB_TECH_NAME") or settings.DEV_LAB_TECH_NAME,
            UserRole.LAB_TECHNICIAN,
        ),
        (
            os.getenv("DEV_PHARMACY_EMAIL") or settings.DEV_PHARMACY_EMAIL,
            os.getenv("DEV_PHARMACY_PASSWORD") or settings.DEV_PHARMACY_PASSWORD,
            os.getenv("DEV_PHARMACY_NAME") or settings.DEV_PHARMACY_NAME,
            UserRole.PHARMACY_STAFF,
        ),
    ]

    results: List[Dict[str, str]] = []
    for email, password, full_name, role in specs:
        if _is_placeholder(email) or _is_placeholder(password):
            continue
        results.append(
            _provision_single_staff_account(
                db,
                email=email,
                password=password,
                full_name=full_name,
                expected_role=role,
            )
        )
    db.commit()
    return results
