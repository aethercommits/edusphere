from typing import Iterable, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_token
from app.models.core import AuditLog, School, User

bearer_scheme = HTTPBearer(auto_error=False)

SCHOOL_ADMIN_ROLES = {"school_admin", "principal", "vice_principal"}
STAFF_ROLES = {
    "school_admin", "principal", "vice_principal", "teacher",
    "librarian", "accountant", "transport_manager", "receptionist",
}
ALL_TENANT_ROLES = STAFF_ROLES | {"student", "parent"}


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    token = None
    if credentials and credentials.credentials:
        token = credentials.credentials
    elif request.cookies.get("access_token"):
        token = request.cookies.get("access_token")

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    payload = decode_token(token, expected_type="access")
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account is disabled or not found")

    # Enforce strict tenant binding: token school_id must match user's school_id
    if payload.get("school_id") != user.school_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tenant context mismatch")

    if user.role != "super_admin":
        if not user.school_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is not bound to a school")
        school = db.query(School).filter(School.id == user.school_id).first()
        if not school or school.status == "suspended":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="School workspace is suspended or inactive",
            )
        if school.status == "pending_verification":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="School email verification is required before accessing workspace",
            )
    return user


def get_tenant_school_id(current_user: User = Depends(get_current_user)) -> str:
    """Guarantees an isolated non-null school_id derived solely from authenticated user."""
    if current_user.role == "super_admin" or not current_user.school_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint requires a school-scoped tenant user",
        )
    return current_user.school_id


def require_roles(*allowed_roles: str):
    allowed = set(allowed_roles)

    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied for role '{current_user.role}'",
            )
        return current_user

    return _dependency


def record_audit(
    db: Session,
    *,
    school_id: Optional[str],
    user_id: Optional[str],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    details: Optional[dict] = None,
    request: Optional[Request] = None,
) -> None:
    ip = ""
    ua = ""
    if request:
        ip = request.client.host if request.client else ""
        ua = (request.headers.get("user-agent") or "")[:255]
    entry = AuditLog(
        school_id=school_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details_json=details or {},
        ip_address=ip,
        user_agent=ua,
    )
    db.add(entry)


def enforce_school_record(record, school_id: str, label: str = "Resource"):
    if not record or getattr(record, "school_id", None) != school_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
    return record


def check_plan_limit(
    db: Session,
    school_id: str,
    limit_field: str,
    current_count: int,
    label: str,
) -> None:
    school = db.query(School).filter(School.id == school_id).first()
    if not school or not school.subscription_plan:
        return
    limit_val = getattr(school.subscription_plan, limit_field, None)
    if isinstance(limit_val, int) and limit_val > 0 and current_count >= limit_val:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Subscription plan limit reached for {label} ({limit_val}). Upgrade your plan to add more.",
        )


def require_plan_feature(db: Session, school_id: str, feature_flag: str, feature_label: str) -> None:
    school = db.query(School).filter(School.id == school_id).first()
    if not school or not school.subscription_plan:
        raise HTTPException(status_code=403, detail="Active subscription plan required")
    if not getattr(school.subscription_plan, feature_flag, False):
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"{feature_label} is not included in the {school.subscription_plan.name} plan. Please upgrade.",
        )
