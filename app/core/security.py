import hashlib
import hmac
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import bcrypt
import jwt
from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings

settings = get_settings()

ALLOWED_UPLOAD_EXTENSIONS = {
    ".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx",
    ".csv", ".txt", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".mp4", ".zip"
}


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(
    user_id: str,
    school_id: Optional[str],
    role: str,
    username: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload: Dict[str, Any] = {
        "sub": user_id,
        "school_id": school_id,
        "role": role,
        "username": username,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: str, school_id: Optional[str]) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload: Dict[str, Any] = {
        "sub": user_id,
        "school_id": school_id,
        "type": "refresh",
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str, expected_type: str = "access") -> Dict[str, Any]:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token")
    if payload.get("type") != expected_type:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
    return payload


def generate_csrf_token(session_hint: str = "") -> str:
    nonce = secrets.token_urlsafe(24)
    sig = hmac.new(settings.CSRF_SECRET.encode("utf-8"), f"{nonce}:{session_hint}".encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return f"{nonce}.{sig}"


def verify_csrf_token(token: str, session_hint: str = "") -> bool:
    if not token or "." not in token:
        return False
    nonce, sig = token.split(".", 1)
    expected = hmac.new(settings.CSRF_SECRET.encode("utf-8"), f"{nonce}:{session_hint}".encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return hmac.compare_digest(sig, expected)


def generate_secure_token(length: int = 32) -> str:
    return secrets.token_urlsafe(length)


async def save_tenant_upload(file: UploadFile, school_id: str, subfolder: str = "general") -> Dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"File type '{ext}' is not permitted")

    safe_school = "".join(c for c in school_id if c.isalnum() or c in ("-", "_"))
    safe_sub = "".join(c for c in subfolder if c.isalnum() or c in ("-", "_")) or "general"
    target_dir = Path(settings.UPLOAD_DIR) / safe_school / safe_sub
    target_dir.mkdir(parents=True, exist_ok=True)

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    content = await file.read()
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit")

    # Strip path traversal and create unique filename
    unique_name = f"{uuid.uuid4().hex}{ext}"
    dest = (target_dir / unique_name).resolve()
    if not str(dest).startswith(str(target_dir.resolve())):
        raise HTTPException(status_code=400, detail="Invalid upload path")

    with open(dest, "wb") as f:
        f.write(content)

    relative_key = f"{safe_school}/{safe_sub}/{unique_name}"
    return {
        "file_key": relative_key,
        "file_url": f"/api/v1/files/{relative_key}",
        "original_name": os.path.basename(file.filename),
        "size_bytes": len(content),
    }
