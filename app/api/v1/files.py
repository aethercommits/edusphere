from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import decode_token
from app.models.core import User

router = APIRouter(prefix="/files", tags=["Tenant Isolated Files"])
settings = get_settings()
opt_bearer = HTTPBearer(auto_error=False)


@router.get("/{school_id}/{subfolder}/{filename}")
def get_tenant_file(
    school_id: str,
    subfolder: str,
    filename: str,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(opt_bearer),
    db: Session = Depends(get_db),
):
    if subfolder != "branding":
        token = credentials.credentials if credentials else request.cookies.get("access_token")
        if not token:
            raise HTTPException(status_code=401, detail="Authentication required")
        payload = decode_token(token, expected_type="access")
        user = db.query(User).filter(User.id == payload.get("sub")).first()
        if not user or not user.is_active:
            raise HTTPException(status_code=401, detail="Invalid user")
        if user.role != "super_admin" and user.school_id != school_id:
            raise HTTPException(status_code=403, detail="Access denied to another school's files")

    base = Path(settings.UPLOAD_DIR).resolve()
    target = (base / school_id / subfolder / filename).resolve()
    if not str(target).startswith(str(base)):
        raise HTTPException(status_code=400, detail="Invalid file path")
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(path=str(target), filename=filename)
