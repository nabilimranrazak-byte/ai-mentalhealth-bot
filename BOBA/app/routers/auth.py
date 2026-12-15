import hashlib, secrets, time
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from passlib.hash import pbkdf2_sha256
from pydantic import BaseModel, Field
from ..db import get_db
from ..models import LoginSession, User

router = APIRouter(prefix="/auth")
COOKIE = "boba_session"
TTL = 86400
DESKTOP_TTL = 90 * TTL


class Credentials(BaseModel):
    email: str = Field(max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=6, max_length=256)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def current(request: Request, db: Session = Depends(get_db)):
    session = db.get(LoginSession, digest(request.cookies.get(COOKIE, "")))
    if session and session.expires > time.time():
        user = db.get(User, session.user_id_fk)
        if user:
            return user
    raise HTTPException(401, "Sign in to continue.")


def identity(user):
    return dict(email=user.email, user_id=user.user_id)


def issue(user, db, response, request):
    ttl = DESKTOP_TTL if getattr(request.app.state, "desktop", False) else TTL
    token = secrets.token_urlsafe(32)
    db.query(LoginSession).filter(LoginSession.expires <= int(time.time())).delete()
    db.add(
        LoginSession(
            digest=digest(token), user_id_fk=user.id, expires=int(time.time()) + ttl
        )
    )
    db.commit()
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", max_age=ttl)
    return identity(user)


@router.post("/register")
def register(
    data: Credentials,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    user = User(
        email=data.email.lower(),
        user_id=secrets.token_hex(16),
        password_hash=pbkdf2_sha256.using(rounds=600000).hash(data.password),
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email already registered. Sign in instead.")
    return issue(user, db, response, request)


@router.post("/login")
def login(
    data: Credentials,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter_by(email=data.email.lower()).first()
    if (
        not user
        or not user.password_hash
        or not pbkdf2_sha256.verify(data.password, user.password_hash)
    ):
        raise HTTPException(401, "Incorrect email or password.")
    return issue(user, db, response, request)


@router.get("/me")
def me(
    request: Request,
    response: Response,
    user=Depends(current),
    db: Session = Depends(get_db),
):
    # Renew only after current() verifies the existing, unexpired cookie.
    if getattr(request.app.state, "desktop", False):
        token = request.cookies[COOKIE]
        session = db.get(LoginSession, digest(token))
        if session and session.expires < time.time() + DESKTOP_TTL - TTL:
            session.expires = int(time.time()) + DESKTOP_TTL
            db.commit()
            response.set_cookie(
                COOKIE, token, httponly=True, samesite="strict", max_age=DESKTOP_TTL
            )
    return identity(user)


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    db.query(LoginSession).filter_by(
        digest=digest(request.cookies.get(COOKIE, ""))
    ).delete()
    db.commit()
    response.delete_cookie(COOKIE)
    return {"ok": True}
