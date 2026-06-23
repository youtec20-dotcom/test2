from fastapi import Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
import os
from passlib.hash import pbkdf2_sha256
from itsdangerous import URLSafeTimedSerializer
from database import get_db
import models

SECRET_KEY = os.environ.get("SECRET_KEY", "smartflow-secret-key-2024-ar-warehouse")
serializer = URLSafeTimedSerializer(SECRET_KEY)

ROLE_HIERARCHY = {
    "admin": 5,
    "warehouse": 4,
    "procurement": 3,
    "project": 2,
    "site": 1,
    "viewer": 0,
}


def hash_password(password: str) -> str:
    return pbkdf2_sha256.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return pbkdf2_sha256.verify(plain, hashed)
    except Exception:
        return False


def create_session_token(user_id: int) -> str:
    return serializer.dumps({"user_id": user_id})


def decode_session_token(token: str):
    try:
        return serializer.loads(token, max_age=86400 * 7)
    except Exception:
        return None


def get_current_user(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get("session")
    if not token:
        return None
    data = decode_session_token(token)
    if not data:
        return None
    user = db.query(models.User).filter(
        models.User.id == data["user_id"],
        models.User.active == True
    ).first()
    return user


def require_user(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=303, headers={"Location": "/login"})
    return user


def require_role(min_role: str):
    def dependency(request: Request, db: Session = Depends(get_db)):
        user = get_current_user(request, db)
        if not user:
            raise HTTPException(status_code=303, headers={"Location": "/login"})
        if ROLE_HIERARCHY.get(user.role, 0) < ROLE_HIERARCHY.get(min_role, 0):
            raise HTTPException(status_code=403, detail="غير مصرح لك بهذا الإجراء")
        return user
    return dependency
