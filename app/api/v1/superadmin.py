from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenant import record_audit, require_roles
from app.models.academic import Student, Teacher
from app.models.core import AuditLog, School, SubscriptionPlan, User
from app.models.operations import Payment

router = APIRouter(prefix="/superadmin", tags=["Platform Super Admin"])


class SchoolStatusIn(BaseModel):
    status: str  # active, suspended, pending_approval


class PlanUpdateIn(BaseModel):
    name: Optional[str] = None
    price_monthly: Optional[float] = None
    price_yearly: Optional[float] = None
    max_students: Optional[int] = None
    max_teachers: Optional[int] = None
    storage_limit_mb: Optional[int] = None
    ai_enabled: Optional[bool] = None
    custom_domain_enabled: Optional[bool] = None
    max_email_accounts: Optional[int] = None
    advanced_analytics: Optional[bool] = None
    is_active: Optional[bool] = None


class AssignSchoolPlanIn(BaseModel):
    plan_slug: str
    subscription_status: str = "active"


@router.get("/analytics")
def platform_analytics(
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    schools = db.query(School).all()
    plans = {p.id: p for p in db.query(SubscriptionPlan).all()}
    total_users = db.query(User).filter(User.role != "super_admin").count()
    total_students = db.query(Student).count()
    total_teachers = db.query(Teacher).count()

    active_schools = [s for s in schools if s.status == "active"]
    mrr = sum(
        plans[s.subscription_plan_id].price_monthly
        for s in active_schools
        if s.subscription_plan_id in plans and s.subscription_status == "active"
    )
    saas_payments = (
        db.query(Payment)
        .filter(Payment.payment_scope == "saas_subscription", Payment.status == "succeeded")
        .all()
    )

    plan_breakdown = {}
    for s in schools:
        p = plans.get(s.subscription_plan_id)
        key = p.name if p else "Unknown"
        plan_breakdown[key] = plan_breakdown.get(key, 0) + 1

    return {
        "total_schools": len(schools),
        "active_schools": len(active_schools),
        "pending_schools": sum(1 for s in schools if s.status in ("pending_verification", "pending_approval")),
        "suspended_schools": sum(1 for s in schools if s.status == "suspended"),
        "total_users": total_users,
        "total_students": total_students,
        "total_teachers": total_teachers,
        "estimated_mrr": round(mrr, 2),
        "collected_saas_revenue": round(sum(p.amount for p in saas_payments), 2),
        "plan_breakdown": plan_breakdown,
    }


@router.get("/schools")
def list_all_schools(
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    schools = db.query(School).order_by(School.created_at.desc()).all()
    plans = {p.id: p for p in db.query(SubscriptionPlan).all()}
    result = []
    for s in schools:
        students_cnt = db.query(Student).filter(Student.school_id == s.id).count()
        teachers_cnt = db.query(Teacher).filter(Teacher.school_id == s.id).count()
        users_cnt = db.query(User).filter(User.school_id == s.id).count()
        plan = plans.get(s.subscription_plan_id)
        result.append({
            "id": s.id,
            "school_code": s.school_code,
            "name": s.name,
            "principal_name": s.principal_name,
            "admin_name": s.admin_name,
            "email": s.email,
            "country": s.country,
            "city": s.city,
            "status": s.status,
            "subscription_status": s.subscription_status,
            "plan_slug": plan.slug if plan else "",
            "plan_name": plan.name if plan else "",
            "students_count": students_cnt,
            "teachers_count": teachers_cnt,
            "users_count": users_cnt,
            "student_capacity": s.student_capacity,
            "custom_domain": s.custom_domain,
            "domain_verified": s.domain_verified,
            "created_at": s.created_at.isoformat(),
        })
    return result


@router.put("/schools/{school_id}/status")
def update_school_status(
    request: Request,
    school_id: str,
    payload: SchoolStatusIn,
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    if payload.status not in ("active", "suspended", "pending_approval"):
        raise HTTPException(status_code=400, detail="Invalid status")
    school = db.query(School).filter(School.id == school_id).first()
    if not school:
        raise HTTPException(status_code=404, detail="School not found")
    school.status = payload.status
    record_audit(db, school_id=school.id, user_id=current_user.id, action=f"superadmin_set_school_{payload.status}", resource_type="school", resource_id=school.id, request=request)
    db.commit()
    return {"id": school.id, "status": school.status}


@router.put("/schools/{school_id}/plan")
def assign_school_plan(
    request: Request,
    school_id: str,
    payload: AssignSchoolPlanIn,
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    school = db.query(School).filter(School.id == school_id).first()
    if not school:
        raise HTTPException(status_code=404, detail="School not found")
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.slug == payload.plan_slug).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Subscription plan not found")
    school.subscription_plan_id = plan.id
    school.subscription_status = payload.subscription_status
    record_audit(db, school_id=school.id, user_id=current_user.id, action="superadmin_assign_plan", resource_type="school", resource_id=school.id, details={"plan": plan.slug}, request=request)
    db.commit()
    return {"school_id": school.id, "plan": plan.slug, "subscription_status": school.subscription_status}


@router.get("/plans")
def list_plans(
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    return db.query(SubscriptionPlan).order_by(SubscriptionPlan.price_monthly.asc()).all()


@router.put("/plans/{plan_id}")
def update_plan(
    plan_id: str,
    payload: PlanUpdateIn,
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(plan, k, v)
    db.commit()
    db.refresh(plan)
    return plan


@router.get("/audit-logs")
def platform_audit_logs(
    limit: int = 100,
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 300)).all()
    return [
        {
            "id": l.id,
            "school_id": l.school_id,
            "user_id": l.user_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "details": l.details_json,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]
