"""Stable public identifier shared by the profile response and staging controls."""

import hashlib
from uuid import UUID

PROFILE_ID_NAMESPACE = "mita-profile-v1:"


def profile_id(user_id: UUID) -> str:
    """Keep the original opaque identifier across logins and email changes."""
    digest = hashlib.sha256(f"{PROFILE_ID_NAMESPACE}{user_id}".encode()).hexdigest()
    return f"prf_{digest[:16]}"
