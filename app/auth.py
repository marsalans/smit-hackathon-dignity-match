"""JWT HttpOnly cookie auth, bcrypt hashing, RBAC, and pending-approval guard."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

import bcrypt
import jwt
from fastapi import HTTPException, Request, Response, status

from app.config import (
    COOKIE_SECURE,
    JWT_ALGORITHM,
    JWT_EXPIRE_HOURS,
    JWT_SECRET,
    SESSION_COOKIE_NAME,
)
from app.db import find_one, get_doc

ALLOWED_ROLES = {
    "SUPER_ADMIN",
    "INTAKE_DESK",
    "HOSPITAL_ER",
    "FORENSIC_LAB",
    "BIOMETRIC_VERIFIER",
}


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_session_token(user: dict[str, Any]) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user["id"],
        "email": user["email"],
        "role": user["role"],
        "org_id": user.get("org_id", ""),
        "org_name": user.get("org_name", ""),
        "name": user.get("name", user["email"]),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=JWT_EXPIRE_HOURS)).timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        max_age=JWT_EXPIRE_HOURS * 3600,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")


def public_user_view(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": user["id"],
        "email": user["email"],
        "name": user.get("name", ""),
        "role": user.get("role", ""),
        "status": user.get("status", "ACTIVE"),
        "org_id": user.get("org_id", ""),
        "org_name": user.get("org_name", ""),
        "badge_id": user.get("badge_id", ""),
    }


def authenticate_user(email: str, password: str) -> dict[str, Any]:
    normalized = (email or "").strip().lower()
    user = find_one("staff_users", "email", normalized)
    if not user or not verify_password(password, user.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid agency email or password.",
        )
    if user.get("status") == "PENDING_APPROVAL":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account status is PENDING_APPROVAL awaiting CPLC Admin review.",
        )
    if user.get("status") == "REJECTED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account enrollment was rejected by CPLC Admin.",
        )
    return user


def get_optional_user(request: Request) -> dict[str, Any] | None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except Exception:
        return None
    user_id = payload.get("sub")
    if not user_id:
        return None
    user = get_doc("staff_users", user_id)
    if not user or user.get("status") != "ACTIVE":
        return None
    return user


def require_user(request: Request) -> dict[str, Any]:
    user = get_optional_user(request)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in at /login.",
        )
    return user


def require_roles(roles: Iterable[str]):
    allowed = set(roles)

    def _checker(request: Request) -> dict[str, Any]:
        user = require_user(request)
        if user.get("role") not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role {user.get('role')} is not authorized for this action.",
            )
        return user

    return _checker
