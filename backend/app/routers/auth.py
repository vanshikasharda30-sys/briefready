from datetime import timedelta

from fastapi import APIRouter, Request, Response, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app import schemas as s
from app.config import get_settings
from app.deps import DB, CurrentUser
from app.errors import AppError, conflict
from app.models import AuthSession, User, now
from app.security import (
    COOKIE,
    client_ip,
    hash_password,
    hash_token,
    limiter,
    start_session,
    verify_password,
)
from app.services.seed import create_demo_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _session_end():
    return now() + timedelta(days=get_settings().session_days)


@router.post("/signup", response_model=s.UserOut, status_code=status.HTTP_201_CREATED)
def signup(body: s.SignupIn, request: Request, response: Response, db: DB):
    limiter.check(f"signup:{client_ip(request)}", limit=60, seconds=3600)
    user = User(name=body.name, email=body.email.lower(), password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise conflict("email_taken", "An account with this email already exists. Try signing in.") from None
    start_session(db, response, user, _session_end())
    db.commit()
    return user


@router.post("/login", response_model=s.UserOut)
def login(body: s.LoginIn, response: Response, db: DB):
    email = body.email.lower()
    limiter.check(f"login:{email}", limit=10, seconds=900)
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(body.password, user.password_hash if user else None):
        raise AppError(401, "bad_credentials", "The email or password is not correct.")
    db.execute(delete(AuthSession).where(AuthSession.expires_at < now()))
    start_session(db, response, user, _session_end())
    db.commit()
    return user


@router.post("/demo", response_model=s.UserOut, status_code=status.HTTP_201_CREATED)
def demo(request: Request, response: Response, db: DB):
    """A private, temporary workspace with sample projects. No account or API key needed."""
    limiter.check(f"demo:{client_ip(request)}", limit=120, seconds=3600)
    db.execute(delete(User).where(User.is_demo, User.expires_at < now()))
    user = create_demo_user(db)
    start_session(db, response, user, user.expires_at)
    db.commit()
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: DB):
    if token := request.cookies.get(COOKIE):
        db.execute(delete(AuthSession).where(AuthSession.token_hash == hash_token(token)))
        db.commit()
    response.delete_cookie(COOKIE, path="/")


@router.get("/me", response_model=s.UserOut)
def me(user: CurrentUser):
    return user


@router.patch("/me", response_model=s.UserOut)
def update_me(body: s.ProfileIn, user: CurrentUser, db: DB):
    user.name = body.name
    db.commit()
    return user


@router.post("/password", status_code=204)
def change_password(body: s.PasswordIn, request: Request, user: CurrentUser, db: DB):
    if user.is_demo:
        raise conflict("demo_account", "The demo workspace has no password.")
    limiter.check(f"password:{user.id}", limit=10, seconds=900)
    if not verify_password(body.current_password, user.password_hash):
        raise AppError(403, "bad_credentials", "The current password is not correct.")
    user.password_hash = hash_password(body.new_password)
    # Sign out every other device.
    db.execute(delete(AuthSession).where(
        AuthSession.user_id == user.id, AuthSession.token_hash != hash_token(request.cookies[COOKIE])))
    db.commit()


@router.delete("/me", status_code=204)
def delete_me(body: s.DeleteAccountIn, response: Response, user: CurrentUser, db: DB):
    limiter.check(f"password:{user.id}", limit=10, seconds=900)
    if not user.is_demo and not verify_password(body.password, user.password_hash):
        raise AppError(403, "bad_credentials", "The password is not correct.")
    db.delete(user)
    db.commit()
    response.delete_cookie(COOKIE, path="/")
