from datetime import date, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import hash_password, save_tenant_upload
from app.core.tenant import (
    SCHOOL_ADMIN_ROLES,
    get_current_user,
    get_tenant_school_id,
    record_audit,
    require_plan_feature,
    require_roles,
)
from app.models.academic import (
    Attendance,
    CalendarEvent,
    Exam,
    Homework,
    ParentProfile,
    ParentStudentLink,
    SchoolClass,
    Student,
    Teacher,
)
from app.models.core import AuditLog, EmailAccount, School, Setting, User
from app.models.operations import FeeRecord, Notice, Payment
from app.services.bulk_import import bulk_import_users_csv, provision_user_with_email
from app.services.dns_verifier import verify_domain_txt_record

router = APIRouter(prefix="/school", tags=["School Workspace & Identity"])


class SchoolBrandingIn(BaseModel):
    name: Optional[str] = None
    logo_url: Optional[str] = None
    primary_color: Optional[str] = None
    secondary_color: Optional[str] = None
    principal_name: Optional[str] = None
    academic_year: Optional[str] = None
    website: Optional[str] = None
    address: Optional[str] = None
    mobile: Optional[str] = None


class CreateUserAccountIn(BaseModel):
    username: str = Field(min_length=2, max_length=80)
    full_name: str = Field(min_length=2, max_length=150)
    role: str
    password: str = Field(min_length=8, max_length=128)
    personal_email: str = ""
    phone: str = ""
    class_id: str = ""
    id_number: str = ""


class ResetUserPasswordIn(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)


class EmailAliasesIn(BaseModel):
    aliases: List[str]


class CustomDomainIn(BaseModel):
    custom_domain: str = Field(min_length=4, max_length=255)


class LinkParentStudentIn(BaseModel):
    parent_user_id: str
    student_id: str
    relationship: str = "Parent"


class SchoolSettingIn(BaseModel):
    key: str
    value: dict


@router.get("/dashboard")
def school_dashboard(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    school = db.query(School).filter(School.id == school_id).first()
    total_students = db.query(Student).filter(Student.school_id == school_id).count()
    total_teachers = db.query(Teacher).filter(Teacher.school_id == school_id).count()
    total_parents = db.query(ParentProfile).filter(ParentProfile.school_id == school_id).count()
    total_classes = db.query(SchoolClass).filter(SchoolClass.school_id == school_id).count()

    today = date.today()
    today_att = db.query(Attendance).filter(Attendance.school_id == school_id, Attendance.date == today).all()
    if today_att:
        att_pct = round((sum(1 for a in today_att if a.status in ("present", "late")) / len(today_att)) * 100, 1)
    else:
        recent_att = db.query(Attendance).filter(Attendance.school_id == school_id, Attendance.date >= today - timedelta(days=30)).all()
        att_pct = round((sum(1 for a in recent_att if a.status in ("present", "late")) / len(recent_att)) * 100, 1) if recent_att else 100.0

    # Attendance 7-day trend for Chart.js
    attendance_trend = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        day_recs = db.query(Attendance).filter(Attendance.school_id == school_id, Attendance.date == d).all()
        rate = round((sum(1 for r in day_recs if r.status in ("present", "late")) / len(day_recs)) * 100, 1) if day_recs else None
        attendance_trend.append({"date": d.isoformat(), "rate": rate, "count": len(day_recs)})

    upcoming_exams = (
        db.query(Exam)
        .filter(Exam.school_id == school_id, Exam.exam_date >= today)
        .order_by(Exam.exam_date.asc())
        .limit(5)
        .all()
    )

    fees = db.query(FeeRecord).filter(FeeRecord.school_id == school_id).all()
    total_billed = sum(f.amount for f in fees)
    total_collected = sum(f.paid_amount for f in fees)
    pending_fees = max(0.0, total_billed - total_collected)

    payments = (
        db.query(Payment)
        .filter(Payment.school_id == school_id, Payment.payment_scope == "school_fee", Payment.status == "succeeded")
        .order_by(Payment.paid_at.desc())
        .limit(30)
        .all()
    )

    notices = (
        db.query(Notice)
        .filter(Notice.school_id == school_id)
        .order_by(Notice.is_pinned.desc(), Notice.created_at.desc())
        .limit(6)
        .all()
    )

    events = (
        db.query(CalendarEvent)
        .filter(CalendarEvent.school_id == school_id)
        .order_by(CalendarEvent.start_date.asc())
        .limit(6)
        .all()
    )

    recent_audit = (
        db.query(AuditLog)
        .filter(AuditLog.school_id == school_id)
        .order_by(AuditLog.created_at.desc())
        .limit(10)
        .all()
    )
    users_map = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}

    pending_tasks_count = db.query(Homework).filter(Homework.school_id == school_id).count()

    return {
        "school_name": school.name if school else "",
        "metrics": {
            "total_students": total_students,
            "total_teachers": total_teachers,
            "total_parents": total_parents,
            "total_classes": total_classes,
            "attendance_rate": att_pct,
            "upcoming_exams_count": len(upcoming_exams),
            "fee_collected": round(total_collected, 2),
            "fee_pending": round(pending_fees, 2),
            "total_revenue": round(total_collected, 2),
            "published_tasks": pending_tasks_count,
        },
        "attendance_trend": attendance_trend,
        "upcoming_exams": [
            {
                "id": e.id,
                "title": e.title,
                "exam_type": e.exam_type,
                "exam_date": e.exam_date.isoformat(),
                "start_time": e.start_time,
                "room": e.room,
            }
            for e in upcoming_exams
        ],
        "notices": [
            {
                "id": n.id,
                "title": n.title,
                "content": n.content,
                "priority": n.priority,
                "target_role": n.target_role,
                "is_pinned": n.is_pinned,
                "created_at": n.created_at.isoformat(),
            }
            for n in notices
        ],
        "calendar_events": [
            {
                "id": ev.id,
                "title": ev.title,
                "event_type": ev.event_type,
                "start_date": ev.start_date.isoformat(),
                "end_date": ev.end_date.isoformat(),
                "location": ev.location,
            }
            for ev in events
        ],
        "recent_activity": [
            {
                "id": a.id,
                "action": a.action,
                "resource_type": a.resource_type,
                "actor": users_map.get(a.user_id, "System"),
                "created_at": a.created_at.isoformat(),
            }
            for a in recent_audit
        ],
        "recent_payments": [
            {
                "id": p.id,
                "amount": p.amount,
                "receipt_number": p.receipt_number,
                "gateway": p.gateway,
                "paid_at": p.paid_at.isoformat(),
            }
            for p in payments[:6]
        ],
    }


@router.get("/branding")
def get_branding(school_id: str = Depends(get_tenant_school_id), db: Session = Depends(get_db)):
    school = db.query(School).filter(School.id == school_id).first()
    return {
        "id": school.id,
        "school_code": school.school_code,
        "name": school.name,
        "logo_url": school.logo_url,
        "primary_color": school.primary_color,
        "secondary_color": school.secondary_color,
        "principal_name": school.principal_name,
        "academic_year": school.academic_year,
        "website": school.website,
        "address": school.address,
        "mobile": school.mobile,
        "default_email_domain": school.default_email_domain,
        "custom_domain": school.custom_domain,
        "domain_verified": school.domain_verified,
        "domain_verification_token": school.domain_verification_token,
    }


@router.put("/branding")
def update_branding(
    request: Request,
    payload: SchoolBrandingIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    school = db.query(School).filter(School.id == school_id).first()
    for field in ("name", "logo_url", "primary_color", "secondary_color", "principal_name", "academic_year", "website", "address", "mobile"):
        val = getattr(payload, field)
        if val is not None:
            setattr(school, field, val)
    record_audit(db, school_id=school_id, user_id=current_user.id, action="update_branding", resource_type="school", resource_id=school_id, request=request)
    db.commit()
    return {"message": "School branding updated", "school_name": school.name, "primary_color": school.primary_color}


@router.post("/logo")
async def upload_school_logo(
    file: UploadFile = File(...),
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    saved = await save_tenant_upload(file, school_id, subfolder="branding")
    school = db.query(School).filter(School.id == school_id).first()
    school.logo_url = saved["file_url"]
    db.commit()
    return saved


@router.get("/users")
def list_school_users(
    role: Optional[str] = None,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(User).filter(User.school_id == school_id)
    if role:
        q = q.filter(User.role == role)
    users = q.order_by(User.created_at.desc()).all()
    emails_map = {e.user_id: e for e in db.query(EmailAccount).filter(EmailAccount.school_id == school_id).all()}
    students_map = {s.user_id: s for s in db.query(Student).filter(Student.school_id == school_id).all()}
    classes_map = {c.id: f"{c.name} {c.section}" for c in db.query(SchoolClass).filter(SchoolClass.school_id == school_id).all()}
    teachers_map = {t.user_id: t for t in db.query(Teacher).filter(Teacher.school_id == school_id).all()}

    return [
        {
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "personal_email": u.personal_email,
            "full_name": u.full_name,
            "role": u.role,
            "phone": u.phone,
            "is_active": u.is_active,
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            "aliases": emails_map[u.id].aliases_json if u.id in emails_map else [],
            "student_id": students_map[u.id].id if u.id in students_map else None,
            "admission_number": students_map[u.id].admission_number if u.id in students_map else None,
            "class_id": students_map[u.id].class_id if u.id in students_map else None,
            "class_name": classes_map.get(students_map[u.id].class_id, "") if u.id in students_map and students_map[u.id].class_id else "",
            "loop_points": students_map[u.id].loop_points if u.id in students_map else 0,
            "employee_id": teachers_map[u.id].employee_id if u.id in teachers_map else None,
        }
        for u in users
    ]


@router.post("/users", status_code=201)
def create_school_user(
    request: Request,
    payload: CreateUserAccountIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    allowed = {"school_admin", "principal", "vice_principal", "teacher", "student", "parent", "librarian", "accountant", "transport_manager", "receptionist"}
    if payload.role not in allowed:
        raise HTTPException(status_code=400, detail="Invalid school role")
    school = db.query(School).filter(School.id == school_id).first()
    try:
        created = provision_user_with_email(
            db,
            school=school,
            username=payload.username,
            full_name=payload.full_name,
            role=payload.role,
            password=payload.password,
            personal_email=payload.personal_email,
            phone=payload.phone,
            class_id=payload.class_id,
            admission_or_emp_id=payload.id_number,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    record_audit(
        db,
        school_id=school_id,
        user_id=current_user.id,
        action="provision_user",
        resource_type="user",
        resource_id=created["user_id"],
        details={"email": created["email"], "role": payload.role},
        request=request,
    )
    db.commit()
    return created


@router.post("/users/bulk-import")
async def bulk_import_users(
    request: Request,
    file: UploadFile = File(...),
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    raw = await file.read()
    text = raw.decode("utf-8-sig", errors="replace")
    school = db.query(School).filter(School.id == school_id).first()
    result = bulk_import_users_csv(db, school, text)
    record_audit(
        db,
        school_id=school_id,
        user_id=current_user.id,
        action="bulk_import_users",
        resource_type="user",
        details={"created_count": result["created_count"], "error_count": result["error_count"]},
        request=request,
    )
    db.commit()
    return result


@router.post("/users/{user_id}/toggle-active")
def toggle_user_active(
    request: Request,
    user_id: str,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id, User.school_id == school_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    if target.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot disable your own active admin session")
    target.is_active = not target.is_active
    acct = db.query(EmailAccount).filter(EmailAccount.user_id == target.id, EmailAccount.school_id == school_id).first()
    if acct:
        acct.is_active = target.is_active
    record_audit(db, school_id=school_id, user_id=current_user.id, action="toggle_user_active", resource_type="user", resource_id=user_id, details={"is_active": target.is_active}, request=request)
    db.commit()
    return {"user_id": target.id, "is_active": target.is_active}


@router.post("/users/{user_id}/reset-password")
def admin_reset_password(
    request: Request,
    user_id: str,
    payload: ResetUserPasswordIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id, User.school_id == school_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    target.password_hash = hash_password(payload.new_password)
    target.must_change_password = True
    record_audit(db, school_id=school_id, user_id=current_user.id, action="admin_reset_password", resource_type="user", resource_id=user_id, request=request)
    db.commit()
    return {"message": f"Password reset for {target.email}"}


@router.put("/users/{user_id}/aliases")
def update_email_aliases(
    user_id: str,
    payload: EmailAliasesIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    acct = db.query(EmailAccount).filter(EmailAccount.user_id == user_id, EmailAccount.school_id == school_id).first()
    if not acct:
        raise HTTPException(status_code=404, detail="Email account not found")
    cleaned = [a.strip().lower() for a in payload.aliases if "@" in a]
    acct.aliases_json = cleaned
    db.commit()
    return {"email_address": acct.email_address, "aliases": acct.aliases_json}


@router.post("/custom-domain")
def configure_custom_domain(
    request: Request,
    payload: CustomDomainIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    require_plan_feature(db, school_id, "custom_domain_enabled", "Custom Domain Support")
    domain = payload.custom_domain.strip().lower().rstrip(".")
    conflict = db.query(School).filter(School.custom_domain == domain, School.id != school_id).first()
    if conflict:
        raise HTTPException(status_code=409, detail="Domain is already claimed by another school")

    school = db.query(School).filter(School.id == school_id).first()
    school.custom_domain = domain
    school.domain_verified = False
    record_audit(db, school_id=school_id, user_id=current_user.id, action="configure_custom_domain", resource_type="school", resource_id=school_id, details={"domain": domain}, request=request)
    db.commit()
    return {
        "custom_domain": school.custom_domain,
        "domain_verified": False,
        "txt_host": f"_educorner.{domain}",
        "txt_value": f"educorner-verify={school.domain_verification_token}",
        "mx_instructions": "Point MX to mx.educorner.app (priority 10) after TXT verification.",
    }


@router.post("/custom-domain/verify")
def verify_custom_domain(
    request: Request,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    require_plan_feature(db, school_id, "custom_domain_enabled", "Custom Domain Support")
    school = db.query(School).filter(School.id == school_id).first()
    if not school.custom_domain or not school.domain_verification_token:
        raise HTTPException(status_code=400, detail="Configure a custom domain first")
    result = verify_domain_txt_record(school.custom_domain, school.domain_verification_token)
    if result["verified"]:
        school.domain_verified = True
        record_audit(db, school_id=school_id, user_id=current_user.id, action="custom_domain_verified", resource_type="school", resource_id=school_id, details={"domain": school.custom_domain}, request=request)
        db.commit()
    return result


@router.post("/link-parent-student")
def link_parent_student(
    payload: LinkParentStudentIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    parent = db.query(ParentProfile).filter(ParentProfile.user_id == payload.parent_user_id, ParentProfile.school_id == school_id).first()
    if not parent:
        raise HTTPException(status_code=404, detail="Parent profile not found in this school")
    student = db.query(Student).filter(Student.id == payload.student_id, Student.school_id == school_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found in this school")
    existing = db.query(ParentStudentLink).filter(
        ParentStudentLink.school_id == school_id,
        ParentStudentLink.parent_id == parent.id,
        ParentStudentLink.student_id == student.id,
    ).first()
    if not existing:
        db.add(ParentStudentLink(school_id=school_id, parent_id=parent.id, student_id=student.id, relationship=payload.relationship))
        db.commit()
    return {"message": "Parent linked to student"}


@router.get("/my-children")
def get_my_children(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "parent":
        return []
    parent = db.query(ParentProfile).filter(ParentProfile.school_id == school_id, ParentProfile.user_id == current_user.id).first()
    if not parent:
        return []
    links = db.query(ParentStudentLink).filter(ParentStudentLink.school_id == school_id, ParentStudentLink.parent_id == parent.id).all()
    if not links:
        return []
    students = db.query(Student).filter(Student.school_id == school_id, Student.id.in_([l.student_id for l in links])).all()
    users = {u.id: u for u in db.query(User).filter(User.school_id == school_id).all()}
    classes = {c.id: c for c in db.query(SchoolClass).filter(SchoolClass.school_id == school_id).all()}
    return [
        {
            "student_id": s.id,
            "user_id": s.user_id,
            "full_name": users[s.user_id].full_name if s.user_id in users else "",
            "admission_number": s.admission_number,
            "class_id": s.class_id,
            "class_name": f"{classes[s.class_id].name} {classes[s.class_id].section}" if s.class_id in classes else "Unassigned",
            "loop_points": s.loop_points,
        }
        for s in students
    ]


@router.get("/settings")
def get_settings_list(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    rows = db.query(Setting).filter(Setting.school_id == school_id).all()
    return {r.key: r.value_json for r in rows}


@router.put("/settings")
def upsert_setting(
    payload: SchoolSettingIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    row = db.query(Setting).filter(Setting.school_id == school_id, Setting.key == payload.key).first()
    if row:
        row.value_json = payload.value
    else:
        db.add(Setting(school_id=school_id, key=payload.key, value_json=payload.value))
    db.commit()
    return {"key": payload.key, "value": payload.value}


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = 100,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    logs = db.query(AuditLog).filter(AuditLog.school_id == school_id).order_by(AuditLog.created_at.desc()).limit(min(limit, 300)).all()
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}
    return [
        {
            "id": l.id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "actor": users.get(l.user_id, "System"),
            "details": l.details_json,
            "ip_address": l.ip_address,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]
