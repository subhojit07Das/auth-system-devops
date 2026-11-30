from pathlib import Path
from urllib.parse import urlencode
import secrets

# from datetime import datetime
# from types import SimpleNamespace

import jwt
from fastapi import APIRouter, BackgroundTasks, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_reset_token,
    decode_access_token,
    decode_reset_token,
    decode_verification_token,
    password_fingerprint,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import UserCreate
from app.services.email_service import send_verification_email
from app.schemas.auth import PasswordReset
from app.services.email_service import send_reset_email, send_verification_email
from app.services.user_service import (
    authenticate_user,
    create_user,
    get_user_by_email,
    get_user_by_id,
    mark_verified,
    update_password,
)

BASE_DIR = Path(__file__).resolve().parent.parent
template = Jinja2Templates(directory=BASE_DIR / "templates")

router = APIRouter(include_in_schema=False)

COOKIE_NAME = "access_token"

def get_page_user(request: Request, db: Session) -> User | None:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None

    user = get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        return None

    return user

def user_from_reset_token(db: Session, token: str) -> User | None:
    try:
        payload = decode_reset_token(token)
        user_id = int(payload["sub"])
        fingerprint = payload["pwd"]
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
    
    user = get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        return None
    
    if not secrets.compare_digest(fingerprint, password_fingerprint(user.hashed_password)):
        return None
    
    return user

@router.get("/signup", response_class=HTMLResponse)
def signup_page(request: Request):
    return template.TemplateResponse(request, "signup.html", {})

@router.post("/signup", response_class=HTMLResponse)
def signup_submit(
    request: Request,
    background_tasks: BackgroundTasks,
    full_name: str = Form(""),
    email: str = Form(""),
    password: str = Form(""),
    db: Session = Depends(get_db),
):
    def show_error(message: str, code: int):
        return template.TemplateResponse(
            request,
            "signup.html",
            {"error": message, "full_name": full_name, "email": email, "password": password},
            status_code=code,
        )

    try:
        user_in = UserCreate(full_name=full_name, email=email, password=password)
    except ValidationError:
        return show_error(
            "Please enter your name, a valid email, and a password of at least 8 character long.",
            400,
        )

    if get_user_by_email(db, user_in.email):
        return show_error(
            "This email is already registered.",
            409,
        )

    user = create_user(db, user_in)
    background_tasks.add_task(
        send_verification_email, user.email, user.full_name, user.id
    )

    return RedirectResponse(
        f"/check-email?{urlencode({'email': user.email})}", status_code=303
    )

@router.get("/check-email", response_class=HTMLResponse)
def check_email_page(request: Request, email: str = ""):
    return template.TemplateResponse(request, "check_email.html", {"email": email})

@router.get("/", response_class=HTMLResponse)
def login_page(request: Request, db: Session = Depends(get_db)):
    if get_page_user(request, db):
        return RedirectResponse("/dashboard", status_code=303)
    return template.TemplateResponse(request, "login.html", {})

@router.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    email: str = Form(""),
    password: str = Form(""),
    db: Session = Depends(get_db),
):
    def show_error(message: str, code: int):
        return template.TemplateResponse(
            request,
            "login.html",
            {"error": message, "email": email},
            status_code=code,
        )

    user = authenticate_user(db, email, password)
    if not user:
        return show_error("Invalid email or password.", 401)

    if not user.is_active:
        return show_error("This account is disabled.", 403)

    if not user.is_verified:
        return show_error("Please verify your email first.", 403)

    response = RedirectResponse("/dashboard", status_code=303)
    response.set_cookie(
        key=COOKIE_NAME,
        value=create_access_token(str(user.id)),
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True,
        samesite="lax",
    )

    return response

@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    user = get_page_user(request, db)
    if user is None:
        return RedirectResponse("/", status_code=303)
    return template.TemplateResponse(request, "dashboard.html", {"user": user})

@router.post("/logout")
def logout():
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie(COOKIE_NAME)
    return response

# Temporary dashboard preview 
# @router.get("/dashboard-preview", response_class=HTMLResponse)
# def dashboard_preview(request: Request):
#     fake_user = SimpleNamespace(
#         full_name="Test User",
#         email="test@example.com",
#         is_verified=True,
#         created_at=datetime(2026, 11, 24),
#     )

#     return template.TemplateResponse(request, "dashboard.html", {"user": fake_user})

@router.get("/verify", response_class=HTMLResponse)
def verify_page(request: Request, token: str = "", db: Session = Depends(get_db)):
    def failed():
        return template.TemplateResponse(
            request, "verify.html", {"sucess": False}, status_code=400
        )

    try:
        payload = decode_verification_token(token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return failed()

    user = get_user_by_id(db, user_id)
    if user is None:
        return failed()

    if not user.is_verified:
        mark_verified(db, user)

    return template.TemplateResponse(request, "verify.html", {"success": True})

@router.get("/forgot-password", response_class=HTMLResponse)
def forgot_password_page(request: Request):
    return template.TemplateResponse(request, "forgot_password.html", {})

@router.post("/forgot-password", response_class=HTMLResponse)
def forgot_password_submit(
    request: Request,
    background_tasks: BackgroundTasks,
    email: str = Form(""),
    db: Session = Depends(get_db),
):
    user = get_user_by_email(db, email.strip())
    if user and user.is_active:
        token = create_reset_token(str(user.id), user.hashed_password)
        background_tasks.add_task(send_reset_email, user.email, user.full_name, token)

    return template.TemplateResponse(
        request, "forgot_password.html", {"sent": True, "email": email}
    )

@router.get("/reset-password", response_class=HTMLResponse)
def reset_password_page(request: Request, token: str = "", db: Session = Depends(get_db)):
    if user_from_reset_token(db, token) is None:
        return template.TemplateResponse(
            request, "reset_password.html", {"invalid": True}, status_code=400
        )
    return template.TemplateResponse(request, "reset_password.html", {"token": token})


@router.post("/reset-password", response_class=HTMLResponse)
def reset_password_submit(
    request: Request,
    token: str = Form(""),
    password: str = Form(""),
    confirm_password: str = Form(""),
    db: Session = Depends(get_db),
):
    user = user_from_reset_token(db, token)
    if user is None:
        return template.TemplateResponse(
            request, "reset_password.html", {"invalid": True}, status_code=400
        )

    def show_error(message: str):
        return template.TemplateResponse(
            request,
            "reset_password.html",
            {"token": token, "error": message},
            status_code=400,
        )

    if password != confirm_password:
        return show_error("The two passwords do not match.")
    try:
        PasswordReset(password=password)
    except ValidationError:
        return show_error("Password must be at least 8 characters.")

    update_password(db, user, password)
    return template.TemplateResponse(request, "reset_password.html", {"done": True})
