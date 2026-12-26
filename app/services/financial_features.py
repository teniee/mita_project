"""Staging pilots are confined to reserved synthetic identities."""

import os


def enabled(feature: str, ctx=None) -> bool:
    env = os.getenv("ENVIRONMENT", "development").lower()
    value = (
        os.getenv("MITA_" + feature, "pilot" if env == "staging" else "off")
        .strip()
        .lower()
    )
    if env == "staging":
        # Never opt a real account into the pilot, even with a global switch.
        email = (getattr(ctx, "email", "") or "").lower()
        return (
            value in {"pilot", "1", "on", "true"}
            and email.endswith("@example.test")
            and email.startswith("pilot215-")
        )
    return env in {"test", "development", "local"} and value in {"1", "true", "on"}
