from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..config import get_settings
from ..deps import DB, CurrentUser
from ..limiter import limiter
from ..models import HealthProfile, User
from ..schemas import ChangePasswordIn, LoginIn, RegisterIn, SessionOut, UserOut
from ..security import (
    REFRESH_COOKIE,
    create_access_token,
    hash_password,
    issue_refresh_token,
    revoke_all_for_user,
    revoke_token,
    rotate_refresh_token,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _set_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        max_age=s.refresh_token_days * 86400,
        httponly=True,
        secure=s.cookie_secure or s.env == "production",
        samesite=s.cookie_samesite,
        path="/api/auth",
    )


def _clear_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path="/api/auth")


def _session(db: DB, user: User, response: Response, request: Request) -> SessionOut:
    refresh = issue_refresh_token(db, user.id, user_agent=request.headers.get("user-agent"))
    db.commit()
    _set_cookie(response, refresh)
    return SessionOut(user=UserOut.model_validate(user), access_token=create_access_token(user.id))


@router.post("/register", response_model=SessionOut, status_code=201)
@limiter.limit("10/minute")
def register(body: RegisterIn, request: Request, response: Response, db: DB) -> SessionOut:
    if db.scalar(select(User.id).where(User.email == body.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    user = User(email=body.email, password_hash=hash_password(body.password), full_name=body.full_name)
    user.health = HealthProfile()
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists") from None
    return _session(db, user, response, request)


@router.post("/login", response_model=SessionOut)
@limiter.limit("10/minute")
def login(body: LoginIn, request: Request, response: Response, db: DB) -> SessionOut:
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not verify_password(user.password_hash if user else None, body.password) or not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    return _session(db, user, response, request)


@router.post("/refresh", response_model=SessionOut)
@limiter.limit("30/minute")
def refresh(request: Request, response: Response, db: DB) -> SessionOut:
    token = request.cookies.get(REFRESH_COOKIE)
    result = rotate_refresh_token(db, token, request.headers.get("user-agent")) if token else None
    if not result:
        db.commit()
        _clear_cookie(response)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired, please sign in again")
    user_id, new_token = result
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account no longer exists")
    db.commit()
    _set_cookie(response, new_token)
    return SessionOut(user=UserOut.model_validate(user), access_token=create_access_token(user.id))


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: DB) -> None:
    token = request.cookies.get(REFRESH_COOKIE)
    if token:
        revoke_token(db, token)
    _clear_cookie(response)


@router.post("/change-password", status_code=204)
@limiter.limit("5/minute")
def change_password(body: ChangePasswordIn, request: Request, response: Response, user: CurrentUser, db: DB) -> None:
    if not verify_password(user.password_hash, body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect")
    user.password_hash = hash_password(body.new_password)
    revoke_all_for_user(db, user.id)  # sign out other devices
    new_refresh = issue_refresh_token(db, user.id, user_agent=request.headers.get("user-agent"))
    db.commit()
    _set_cookie(response, new_refresh)
