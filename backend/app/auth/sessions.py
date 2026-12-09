"""Server-side sessions and a limit on failed sign-ins.

The cookie carries a random token. Only its SHA-256 is stored, and signing out deletes
the row, so a session really ends (a signed token could not be taken back).
"""

from __future__ import annotations

import hashlib
import secrets
import threading
import time
from collections import deque
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import AuthSession, User

SESSION_DAYS = 14


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _aware(moment: datetime) -> datetime:
    # SQLite returns naive datetimes; they were stored in UTC.
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def create_session(session: Session, user: User) -> str:
    """Store a new session for ``user`` (and drop expired ones). Returns the cookie token."""
    now = datetime.now(UTC)
    session.execute(delete(AuthSession).where(AuthSession.expires_at < now))
    token = secrets.token_urlsafe(32)
    session.add(
        AuthSession(user_id=user.id, token_hash=_digest(token), expires_at=now + timedelta(days=SESSION_DAYS))
    )
    session.commit()
    return token


def user_for_token(session: Session, token: str | None) -> User | None:
    """The user a cookie token signs in, or ``None`` if it is missing, unknown or expired."""
    if not token:
        return None
    row = session.scalar(select(AuthSession).where(AuthSession.token_hash == _digest(token)))
    if row is None or _aware(row.expires_at) <= datetime.now(UTC):
        return None
    return row.user


def end_session(session: Session, token: str | None) -> None:
    """Delete the session for ``token``, if there is one."""
    if token:
        session.execute(delete(AuthSession).where(AuthSession.token_hash == _digest(token)))
        session.commit()


class LoginLimiter:
    """Allows ``attempts`` failed sign-ins per email in ``window`` seconds, in memory.

    In memory means per API process and reset on restart, which is enough for one
    local or demo server. A shared store would be needed behind several processes.
    """

    def __init__(self, attempts: int = 5, window: float = 15 * 60, clock=time.monotonic):
        self.attempts, self.window, self.clock = attempts, window, clock
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, email: str) -> deque[float]:
        failures = self._failures.setdefault(email, deque())
        while failures and self.clock() - failures[0] > self.window:
            failures.popleft()
        return failures

    def blocked(self, email: str) -> bool:
        with self._lock:
            return len(self._recent(email)) >= self.attempts

    def failed(self, email: str) -> None:
        with self._lock:
            self._recent(email).append(self.clock())

    def succeeded(self, email: str) -> None:
        with self._lock:
            self._failures.pop(email, None)
