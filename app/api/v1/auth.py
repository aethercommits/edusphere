from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_csrf_token,
    generate_secure_token,
    hash_password,
    verify_password,
)
from app.core.tenant import get_current_user, record_audit
from app.models.core import EmailAccount, School, SubscriptionPlan, User
from app.tasks.notifications import dispatch_email_async

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()


class BootstrapSuperAdminIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class RegisterSchoolIn(BaseModel):
    school_name: str = Field(min_length=2, max_length=200)
    school_code: str = Field(min_length=2, max_length=40, pattern=r"^[a-zA-Z0-9_-]+$")
    logo_url: str = ""
    principal_name: str = Field(min_length=2, max_length=150)
    admin_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    mobile: str = Field(min_length=6, max_length=40)
    address: str = Field(min_length=4, max_length=500)
    country: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    city: str = Field(min_length=2, max_length=100)
    website: str = ""
    student_capacity: int = Field(ge=10, le=100000, default=500)
    subscription_plan_slug: str = "free_trial"
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: Optional[str] = None
    school_code: Optional[str] = None
    username: Optional[str] = None
    password: str = Field(min_length=1)


class OAuthLoginIn(BaseModel):
    id_token: str
    school_code: Optional[str] = None


class VerifySchoolIn(BaseModel):
    token: str


class RefreshIn(BaseModel):
    refresh_token: str


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


def _serialize_user(user: User, school: Optional[School]) -> dict:
    return {
        "id": user.id,
        "school_id": user.school_id,
        "username": user.username,
        "email": user.email,
        "personal_email": user.personal_email,
        "full_name": user.full_name,
        "role": user.role,
        "phone": user.phone,
        "avatar_url": user.avatar_url,
        "is_active": user.is_active,
        "school": {
            "id": school.id,
            "school_code": school.school_code,
            "name": school.name,
            "logo_url": school.logo_url,
            "primary_color": school.primary_color,
            "secondary_color": school.secondary_color,
            "academic_year": school.academic_year,
            "default_email_domain": school.default_email_domain,
            "custom_domain": school.custom_domain,
            "domain_verified": school.domain_verified,
            "status": school.status,
            "subscription_plan": school.subscription_plan.slug if school.subscription_plan else "free_trial",
            "ai_enabled": school.subscription_plan.ai_enabled if school.subscription_plan else True,
            "custom_domain_enabled": school.subscription_plan.custom_domain_enabled if school.subscription_plan else False,
        }
        if school
        else None,
    }


@router.get("/bootstrap-status")
def bootstrap_status(db: Session = Depends(get_db)):
    has_superadmin = db.query(User).filter(User.role == "super_admin").first() is not None
    plans = db.query(SubscriptionPlan).filter(SubscriptionPlan.is_active == True).order_by(SubscriptionPlan.price_monthly.asc()).all()
    return {
        "initialized": has_superadmin,
        "oauth_google_enabled": bool(settings.GOOGLE_CLIENT_ID),
        "oauth_microsoft_enabled": bool(settings.MICROSOFT_CLIENT_ID),
        "plans": [
            {
                "id": p.id,
                "slug": p.slug,
                "name": p.name,
                "description": p.description,
                "price_monthly": p.price_monthly,
                "price_yearly": p.price_yearly,
                "max_students": p.max_students,
                "max_teachers": p.max_teachers,
                "storage_limit_mb": p.storage_limit_mb,
                "ai_enabled": p.ai_enabled,
                "custom_domain_enabled": p.custom_domain_enabled,
                "max_email_accounts": p.max_email_accounts,
                "advanced_analytics": p.advanced_analytics,
                "features": p.features_json or [],
            }
            for p in plans
        ],
    }


@router.post("/bootstrap-superadmin", status_code=201)
@limiter.limit("5/minute")
def bootstrap_superadmin(request: Request, payload: BootstrapSuperAdminIn, db: Session = Depends(get_db)):
    if db.query(User).filter(User.role == "super_admin").first():
        raise HTTPException(status_code=409, detail="Platform Super Admin is already initialized")
    email_lower = payload.email.lower()
    if db.query(User).filter(User.email == email_lower).first():
        raise HTTPException(status_code=409, detail="Email is already registered")

    sa = User(
        school_id=None,
        username="superadmin",
        email=email_lower,
        personal_email=email_lower,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role="super_admin",
        is_active=True,
        email_verified=True,
    )
    db.add(sa)
    db.flush()
    record_audit(db, school_id=None, user_id=sa.id, action="bootstrap_superadmin", resource_type="user", resource_id=sa.id, request=request)
    db.commit()
    return {"message": "Platform Super Admin created. You can now sign in."}


@router.get("/school-lookup/{school_code}")
def lookup_school_branding(school_code: str, db: Session = Depends(get_db)):
    code = school_code.strip().lower()
    school = db.query(School).filter(School.school_code == code).first()
    if not school:
        raise HTTPException(status_code=404, detail="School code not found")
    return {
        "id": school.id,
        "school_code": school.school_code,
        "name": school.name,
        "logo_url": school.logo_url,
        "primary_color": school.primary_color,
        "secondary_color": school.secondary_color,
        "default_email_domain": school.default_email_domain,
        "custom_domain": school.custom_domain if school.domain_verified else None,
        "status": school.status,
    }


@router.post("/register-school", status_code=201)
@limiter.limit("10/minute")
def register_school(
    request: Request,
    payload: RegisterSchoolIn,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    code = payload.school_code.strip().lower()
    if db.query(School).filter(School.school_code == code).first():
        raise HTTPException(status_code=409, detail="School code is already taken")

    contact_email = payload.email.lower()
    if db.query(School).filter(School.email == contact_email).first():
        raise HTTPException(status_code=409, detail="A school is already registered with this email")

    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.slug == payload.subscription_plan_slug).first()
    if not plan:
        plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.slug == "free_trial").first()
    if not plan:
        raise HTTPException(status_code=400, detail="Invalid subscription plan")

    default_domain = f"{code}.{settings.SCHOOL_EMAIL_BASE_DOMAIN}"
    official_admin_email = f"admin@{default_domain}"
    if db.query(User).filter(User.email == official_admin_email).first():
        raise HTTPException(status_code=409, detail="School domain email conflict")

    verification_token = generate_secure_token(32)
    domain_token = generate_secure_token(18)

    school = School(
        school_code=code,
        name=payload.school_name.strip(),
        logo_url=payload.logo_url.strip(),
        principal_name=payload.principal_name.strip(),
        admin_name=payload.admin_name.strip(),
        email=contact_email,
        mobile=payload.mobile.strip(),
        address=payload.address.strip(),
        country=payload.country.strip(),
        state=payload.state.strip(),
        city=payload.city.strip(),
        website=payload.website.strip(),
        student_capacity=payload.student_capacity,
        default_email_domain=default_domain,
        domain_verification_token=domain_token,
        subscription_plan_id=plan.id,
        subscription_status="trialing" if plan.slug == "free_trial" else "active",
        status="pending_verification",
        verification_token=verification_token,
    )
    db.add(school)
    db.flush()

    admin_user = User(
        school_id=school.id,
        username="admin",
        email=official_admin_email,
        personal_email=contact_email,
        password_hash=hash_password(payload.password),
        full_name=payload.admin_name.strip(),
        role="school_admin",
        phone=payload.mobile.strip(),
        is_active=True,
        email_verified=False,
    )
    db.add(admin_user)
    db.flush()

    db.add(EmailAccount(
        school_id=school.id,
        user_id=admin_user.id,
        email_address=official_admin_email,
        domain=default_domain,
        aliases_json=[],
        is_active=True,
    ))

    record_audit(
        db,
        school_id=school.id,
        user_id=admin_user.id,
        action="school_registered",
        resource_type="school",
        resource_id=school.id,
        details={"school_code": code, "plan": plan.slug},
        request=request,
    )
    db.commit()

    verify_url = f"{settings.APP_BASE_URL}/verify-school?token={verification_token}"
    html = (
        f"<h2>Welcome to EduCorner, {school.name}!</h2>"
        f"<p>Your unique School ID is <b>{school.id}</b> and School Code is <b>{school.school_code}</b>.</p>"
        f"<p>Your official School Admin login email is <b>{official_admin_email}</b>.</p>"
        f"<p>Click below to verify your email and activate your isolated school workspace:</p>"
        f"<p><a href='{verify_url}'>{verify_url}</a></p>"
    )
    background_tasks.add_task(dispatch_email_async, [contact_email], f"Verify {school.name} on EduCorner", html)

    return {
        "school_id": school.id,
        "school_code": school.school_code,
        "official_admin_email": official_admin_email,
        "status": school.status,
        "verification_token": verification_token if not settings.SMTP_HOST else None,
        "verify_url": verify_url if not settings.SMTP_HOST else None,
        "message": "School registered. Please verify your email to activate your workspace.",
    }


@router.post("/verify-school")
def verify_school(request: Request, payload: VerifySchoolIn, db: Session = Depends(get_db)):
    school = db.query(School).filter(School.verification_token == payload.token.strip()).first()
    if not school:
        raise HTTPException(status_code=400, detail="Invalid or expired verification token")

    school.status = "active"
    school.verified_at = datetime.now(timezone.utc)
    school.verification_token = None

    admin_users = db.query(User).filter(User.school_id == school.id, User.role == "school_admin").all()
    for u in admin_users:
        u.email_verified = True

    record_audit(
        db,
        school_id=school.id,
        user_id=admin_users[0].id if admin_users else None,
        action="school_verified_and_activated",
        resource_type="school",
        resource_id=school.id,
        request=request,
    )
    db.commit()
    return {
        "school_id": school.id,
        "school_code": school.school_code,
        "status": school.status,
        "official_admin_email": admin_users[0].email if admin_users else "",
        "message": "School workspace verified and activated. You can now sign in.",
    }


def _issue_login_response(user: User, school: Optional[School], response: Response, db: Session, request: Request) -> dict:
    user.last_login_at = datetime.now(timezone.utc)
    access_token = create_access_token(user.id, user.school_id, user.role, user.username)
    refresh_token = create_refresh_token(user.id, user.school_id)
    csrf_token = generate_csrf_token(user.id)

    record_audit(
        db,
        school_id=user.school_id,
        user_id=user.id,
        action="user_login",
        resource_type="user",
        resource_id=user.id,
        request=request,
    )
    db.commit()

    response.set_cookie("csrf_token", csrf_token, httponly=False, samesite="lax", secure=settings.APP_ENV == "production")
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "csrf_token": csrf_token,
        "token_type": "bearer",
        "user": _serialize_user(user, school),
    }


@router.post("/login")
@limiter.limit("20/minute")
def login(request: Request, response: Response, payload: LoginIn, db: Session = Depends(get_db)):
    user: Optional[User] = None
    school: Optional[School] = None

    if payload.school_code and payload.username:
        code = payload.school_code.strip().lower()
        school = db.query(School).filter(School.school_code == code).first()
        if not school:
            raise HTTPException(status_code=401, detail="Invalid school code or credentials")
        uname = payload.username.strip().lower()
        user = (
            db.query(User)
            .filter(User.school_id == school.id, (User.username == uname) | (User.email == uname))
            .first()
        )
    elif payload.email:
        ident = payload.email.strip().lower()
        # Check main email or email account aliases
        user = db.query(User).filter(User.email == ident).first()
        if not user:
            # Check EmailAccount aliases
            accts = db.query(EmailAccount).all()
            for acct in accts:
                if ident in [a.lower() for a in (acct.aliases_json or [])]:
                    user = db.query(User).filter(User.id == acct.user_id).first()
                    break
        if user and user.school_id:
            school = db.query(School).filter(School.id == user.school_id).first()
            # If user also specified school_code, enforce match
            if payload.school_code and school and school.school_code != payload.school_code.strip().lower():
                raise HTTPException(status_code=403, detail="Account does not belong to the selected school")
    else:
        raise HTTPException(status_code=400, detail="Provide Email + Password or School Code + Username + Password")

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Your account has been disabled by your school administrator")

    if user.role != "super_admin":
        if not school:
            raise HTTPException(status_code=403, detail="School workspace not found")
        if school.status == "pending_verification":
            raise HTTPException(status_code=403, detail="Please verify your school registration email before signing in")
        if school.status == "suspended":
            raise HTTPException(status_code=403, detail="This school workspace is currently suspended")
        # Enforce user email belongs to school's assigned domain or custom domain
        allowed_domains = {school.default_email_domain.lower()}
        if school.custom_domain and school.domain_verified:
            allowed_domains.add(school.custom_domain.lower())
        user_domain = user.email.split("@")[-1].lower() if "@" in user.email else ""
        if user_domain not in allowed_domains:
            raise HTTPException(status_code=403, detail="Email domain does not belong to this school")

    return _issue_login_response(user, school, response, db, request)


@router.post("/oauth/{provider}")
@limiter.limit("15/minute")
async def oauth_login(provider: str, request: Request, response: Response, payload: OAuthLoginIn, db: Session = Depends(get_db)):
    prov = provider.lower()
    if prov not in ("google", "microsoft"):
        raise HTTPException(status_code=400, detail="Unsupported OAuth provider")

    if prov == "google" and not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=501, detail="Google Sign-In is not configured on this server")
    if prov == "microsoft" and not settings.MICROSOFT_CLIENT_ID:
        raise HTTPException(status_code=501, detail="Microsoft Sign-In is not configured on this server")

    verified_email = None
    async with httpx.AsyncClient(timeout=8.0) as client:
        if prov == "google":
            r = await client.get("https://oauth2.googleapis.com/tokeninfo", params={"id_token": payload.id_token})
            if r.status_code != 200:
                raise HTTPException(status_code=401, detail="Invalid Google ID token")
            info = r.json()
            if info.get("aud") != settings.GOOGLE_CLIENT_ID:
                raise HTTPException(status_code=401, detail="Google token audience mismatch")
            verified_email = (info.get("email") or "").lower()
        else:
            r = await client.get(
                "https://graph.microsoft.com/v1.0/me",
                headers={"Authorization": f"Bearer {payload.id_token}"},
            )
            if r.status_code != 200:
                raise HTTPException(status_code=401, detail="Invalid Microsoft token")
            info = r.json()
            verified_email = (info.get("mail") or info.get("userPrincipalName") or "").lower()

    if not verified_email:
        raise HTTPException(status_code=401, detail="Unable to extract verified email from OAuth token")

    user = db.query(User).filter(
        (User.email == verified_email) | (User.personal_email == verified_email)
    ).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=403, detail="No active EduCorner account linked to this email")

    school = db.query(School).filter(School.id == user.school_id).first() if user.school_id else None
    if payload.school_code and school and school.school_code != payload.school_code.strip().lower():
        raise HTTPException(status_code=403, detail="Account does not belong to selected school")
    if school and school.status != "active":
        raise HTTPException(status_code=403, detail="School workspace is not active")

    return _issue_login_response(user, school, response, db, request)


@router.post("/refresh")
def refresh_access_token(payload: RefreshIn, db: Session = Depends(get_db)):
    data = decode_token(payload.refresh_token, expected_type="refresh")
    user = db.query(User).filter(User.id == data.get("sub")).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    access_token = create_access_token(user.id, user.school_id, user.role, user.username)
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/forgot-password")
@limiter.limit("10/minute")
def forgot_password(request: Request, payload: ForgotPasswordIn, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    ident = payload.email.strip().lower()
    user = db.query(User).filter((User.email == ident) | (User.personal_email == ident)).first()
    if user and user.is_active:
        token = generate_secure_token(24)
        user.reset_token = token
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(hours=2)
        db.commit()
        target = user.personal_email or user.email
        reset_url = f"{settings.APP_BASE_URL}/reset-password?token={token}"
        background_tasks.add_task(
            dispatch_email_async,
            [target],
            "EduCorner Password Reset",
            f"<p>Reset your EduCorner password using this link: <a href='{reset_url}'>{reset_url}</a></p>",
        )
    return {"message": "If an account matches that email, password reset instructions have been dispatched."}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.reset_token == payload.token.strip()).first()
    if not user or not user.reset_token_expires_at:
        raise HTTPException(status_code=400, detail="Invalid reset token")
    exp = user.reset_token_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Reset token has expired")
    user.password_hash = hash_password(payload.new_password)
    user.reset_token = None
    user.reset_token_expires_at = None
    user.must_change_password = False
    db.commit()
    return {"message": "Password reset successfully"}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    school = db.query(School).filter(School.id == current_user.school_id).first() if current_user.school_id else None
    return _serialize_user(current_user, school)


@router.post("/change-password")
def change_password(payload: ChangePasswordIn, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    current_user.password_hash = hash_password(payload.new_password)
    current_user.must_change_password = False
    db.commit()
    return {"message": "Password updated"}


@router.get("/csrf-token")
def get_csrf_token(current_user: User = Depends(get_current_user)):
    return {"csrf_token": generate_csrf_token(current_user.id)}
