"""Staging pilots for synthetic data, with one optional cash tester."""

import os
from uuid import UUID

from app.services.profile_identity import profile_id


def enabled(feature: str, ctx=None) -> bool:
    env = os.getenv("ENVIRONMENT", "development").lower()
    value = (
        os.getenv("MITA_" + feature, "pilot" if env == "staging" else "off")
        .strip()
        .lower()
    )
    if env == "staging":
        if value not in {"pilot", "1", "on", "true"}:
            return False
        email = (getattr(ctx, "email", "") or "").lower()
        if email.endswith("@example.test") and email.startswith("pilot215-"):
            return True
        # Only the server-resolved account can match. A global switch alone
        # never enrolls an existing profile or changes its other features.
        user_id = getattr(ctx, "user_id", None)
        return (
            feature == "MONEY_ON_HAND"
            and isinstance(user_id, UUID)
            and os.getenv("MITA_STAGING_MONEY_PROFILE") == profile_id(user_id)
        )
    return env in {"test", "development", "local"} and value in {"1", "true", "on"}
