"""Sign-up, sign-in and the signed-in profile (ADR-0005).

Passwords are hashed with ``hashlib.scrypt``. A signed-in browser holds a random token
in an HttpOnly cookie, and the database keeps only its SHA-256. Every data route depends
on :func:`current_profile`, so a request without a valid session gets 401.
"""

from .deps import SESSION_COOKIE, current_profile, current_user
from .passwords import hash_password, verify_password
from .sessions import LoginLimiter, create_session, end_session, user_for_token

__all__ = [
    "SESSION_COOKIE",
    "LoginLimiter",
    "create_session",
    "current_profile",
    "current_user",
    "end_session",
    "hash_password",
    "user_for_token",
    "verify_password",
]
