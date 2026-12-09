"""FastAPI dependencies for the signed-in user and their profile."""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db.database import get_session
from app.db.models import Profile, User

from .sessions import user_for_token

SESSION_COOKIE = "taxbuddy_session"


def current_user(request: Request, session: Session = Depends(get_session)) -> User:
    """The user signed in by the session cookie.

    Raises:
        HTTPException: 401 when there is no valid session.
    """
    user = user_for_token(session, request.cookies.get(SESSION_COOKIE))
    if user is None:
        raise HTTPException(status_code=401, detail="Please sign in to continue.")
    return user


def current_profile(user: User = Depends(current_user)) -> Profile:
    """The signed-in user's profile. Every query for personal data filters by its id."""
    return user.profile
