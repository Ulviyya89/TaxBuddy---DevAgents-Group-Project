"""Sign up, sign in, sign out, and who is signed in.

A session lives in an HttpOnly cookie (``SESSION_COOKIE``) that scripts on the page can't
read. Set ``COOKIE_SECURE=true`` when the app is served over HTTPS so the cookie is only
ever sent encrypted.
"""

from __future__ import annotations

import logging
import os

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import (
    SESSION_COOKIE,
    LoginLimiter,
    create_session,
    current_user,
    end_session,
    hash_password,
    verify_password,
)
from app.auth.passwords import DUMMY_HASH
from app.auth.sessions import SESSION_DAYS
from app.db.database import get_session
from app.db.models import Profile, User

from .schemas import MeOut, ProfileOut, SignInIn, SignUpIn

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger(__name__)
limiter = LoginLimiter()

WRONG_SIGN_IN = "Email or password is incorrect."


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_DAYS * 24 * 3600,
        httponly=True,
        samesite="lax",
        secure=os.getenv("COOKIE_SECURE", "").casefold() in {"1", "true", "yes"},
        path="/",
    )


def _me(user: User) -> MeOut:
    return MeOut(email=user.email, profile=ProfileOut.model_validate(user.profile))


@router.post("/register", response_model=MeOut, status_code=201)
def register(body: SignUpIn, response: Response, session: Session = Depends(get_session)) -> MeOut:
    """Create an account with its own empty profile, and sign it in.

    409 if the email already has an account.
    """
    if session.scalar(select(User.id).where(User.email == body.email)) is not None:
        raise HTTPException(
            status_code=409, detail="An account with this email already exists. Sign in instead."
        )
    profile = Profile()
    session.add(profile)
    session.flush()
    user = User(email=body.email, password_hash=hash_password(body.password), profile_id=profile.id)
    session.add(user)
    try:
        session.commit()
    except IntegrityError:  # the same email signed up at the same moment
        session.rollback()
        raise HTTPException(
            status_code=409, detail="An account with this email already exists. Sign in instead."
        ) from None
    _set_cookie(response, create_session(session, user))
    log.info("new account %d", user.id)
    return _me(user)


@router.post("/login", response_model=MeOut)
def login(body: SignInIn, response: Response, session: Session = Depends(get_session)) -> MeOut:
    """Sign in. 401 with one message for a wrong email or password, so the answer doesn't
    say which accounts exist. 429 after 5 failures for an email in 15 minutes."""
    if limiter.blocked(body.email):
        raise HTTPException(status_code=429, detail="Too many attempts. Wait 15 minutes, then try again.")
    user = session.scalar(select(User).where(User.email == body.email))
    if not verify_password(body.password, user.password_hash if user else DUMMY_HASH) or user is None:
        limiter.failed(body.email)
        raise HTTPException(status_code=401, detail=WRONG_SIGN_IN)
    limiter.succeeded(body.email)
    _set_cookie(response, create_session(session, user))
    return _me(user)


@router.post("/logout", status_code=204)
def logout(request: Request, session: Session = Depends(get_session)) -> Response:
    """End this browser's session. Succeeds even when nobody is signed in."""
    end_session(session, request.cookies.get(SESSION_COOKIE))
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(current_user)) -> MeOut:
    """The signed-in user and their profile. 401 when nobody is signed in."""
    return _me(user)
