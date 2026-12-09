import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.tenant import (
    SCHOOL_ADMIN_ROLES,
    enforce_school_record,
    get_current_user,
    get_tenant_school_id,
    record_audit,
    require_roles,
)
from app.models.academic import ParentProfile, ParentStudentLink, SchoolClass, Student
from app.models.core import School, SubscriptionPlan, User
from app.models.operations import FeeRecord, Payment
from app.services.billing_gateway import (
    create_razorpay_order,
    create_stripe_checkout_session,
    verify_razorpay_signature,
)

router = APIRouter(prefix="/fees", tags=["Fees, Payments & SaaS Subscriptions"])
settings = get_settings()


class CreateFeeIn(BaseModel):
    student_id: Optional[str] = None
    class_id: Optional[str] = None
    title: str = Field(min_length=2, max_length=200)
    category: str = "tuition"
    amount: float = Field(gt=0)
    due_date: date


class PayFeeIn(BaseModel):
    amount: float = Field(gt=0)
    gateway: str = "stripe"  # stripe, razorpay, manual
    payment_method: str = "card"
    gateway_payment_id: str = ""
    gateway_order_id: str = ""
    gateway_signature: str = ""


class SubscriptionCheckoutIn(BaseModel):
    plan_slug: str
    billing_cycle: str = "monthly"  # monthly, yearly
    gateway: str = "stripe"


class SubscriptionConfirmIn(BaseModel):
    plan_slug: str
    billing_cycle: str = "monthly"
    gateway: str = "stripe"
    session_or_order_id: str = ""
    gateway_payment_id: str = ""
    gateway_signature: str = ""


@router.get("")
def list_fees(
    student_id: Optional[str] = None,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(FeeRecord).filter(FeeRecord.school_id == school_id)
    if current_user.role == "student":
        st = db.query(Student).filter(Student.school_id == school_id, Student.user_id == current_user.id).first()
        q = q.filter(FeeRecord.student_id == (st.id if st else ""))
    elif current_user.role == "parent":
        parent = db.query(ParentProfile).filter(ParentProfile.school_id == school_id, ParentProfile.user_id == current_user.id).first()
        links = db.query(ParentStudentLink).filter(
            ParentStudentLink.school_id == school_id,
            ParentStudentLink.parent_id == (parent.id if parent else ""),
        ).all()
        allowed = [l.student_id for l in links]
        if student_id:
            if student_id not in allowed:
                raise HTTPException(status_code=403, detail="Unauthorized fee lookup")
            q = q.filter(FeeRecord.student_id == student_id)
        else:
            q = q.filter(FeeRecord.student_id.in_(allowed or [""]))
    elif student_id:
        q = q.filter(FeeRecord.student_id == student_id)

    fees = q.order_by(FeeRecord.due_date.asc()).all()
    students = {s.id: s for s in db.query(Student).filter(Student.school_id == school_id).all()}
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}
    classes = {c.id: f"{c.name} {c.section}" for c in db.query(SchoolClass).filter(SchoolClass.school_id == school_id).all()}

    today = date.today()
    out = []
    for f in fees:
        st = students.get(f.student_id)
        computed_status = f.status
        if f.status != "paid" and f.due_date < today:
            computed_status = "overdue"
        out.append({
            "id": f.id,
            "student_id": f.student_id,
            "student_name": users.get(st.user_id, "") if st else "",
            "admission_number": st.admission_number if st else "",
            "class_name": classes.get(f.class_id, "") if f.class_id else "",
            "title": f.title,
            "category": f.category,
            "amount": f.amount,
            "paid_amount": f.paid_amount,
            "balance": round(max(0.0, f.amount - f.paid_amount), 2),
            "due_date": f.due_date.isoformat(),
            "status": computed_status,
            "academic_year": f.academic_year,
        })
    return out


@router.post("", status_code=201)
def create_fee_invoices(
    payload: CreateFeeIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "accountant")),
    db: Session = Depends(get_db),
):
    school = db.query(School).filter(School.id == school_id).first()
    targets = []
    if payload.student_id:
        st = enforce_school_record(db.query(Student).filter(Student.id == payload.student_id, Student.school_id == school_id).first(), school_id, "Student")
        targets = [st]
    elif payload.class_id:
        enforce_school_record(db.query(SchoolClass).filter(SchoolClass.id == payload.class_id, SchoolClass.school_id == school_id).first(), school_id, "Class")
        targets = db.query(Student).filter(Student.school_id == school_id, Student.class_id == payload.class_id).all()
    else:
        raise HTTPException(status_code=400, detail="Provide either student_id or class_id")

    created_ids = []
    for st in targets:
        rec = FeeRecord(
            school_id=school_id,
            student_id=st.id,
            class_id=st.class_id,
            title=payload.title.strip(),
            category=payload.category,
            amount=payload.amount,
            paid_amount=0.0,
            due_date=payload.due_date,
            status="pending",
            academic_year=school.academic_year,
        )
        db.add(rec)
        db.flush()
        created_ids.append(rec.id)
    db.commit()
    return {"created_count": len(created_ids), "fee_ids": created_ids}


@router.post("/{fee_id}/initiate-checkout")
async def initiate_fee_checkout(
    fee_id: str,
    gateway: str = "stripe",
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fee = enforce_school_record(db.query(FeeRecord).filter(FeeRecord.id == fee_id, FeeRecord.school_id == school_id).first(), school_id, "Fee record")
    balance = round(max(0.0, fee.amount - fee.paid_amount), 2)
    if balance <= 0:
        raise HTTPException(status_code=400, detail="Fee is already paid in full")

    if gateway == "razorpay":
        return await create_razorpay_order(
            amount=balance,
            currency="USD",
            receipt=f"FEE-{fee.id[:8]}",
            notes={"school_id": school_id, "fee_id": fee.id},
        )
    return await create_stripe_checkout_session(
        amount=balance,
        currency="USD",
        description=fee.title,
        success_url=f"{settings.APP_BASE_URL}/fees?paid=1",
        cancel_url=f"{settings.APP_BASE_URL}/fees?canceled=1",
        metadata={"school_id": school_id, "fee_id": fee.id},
    )


@router.post("/{fee_id}/pay")
def record_fee_payment(
    request: Request,
    fee_id: str,
    payload: PayFeeIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fee = enforce_school_record(db.query(FeeRecord).filter(FeeRecord.id == fee_id, FeeRecord.school_id == school_id).first(), school_id, "Fee record")
    if payload.gateway == "manual" and current_user.role not in (*SCHOOL_ADMIN_ROLES, "accountant"):
        raise HTTPException(status_code=403, detail="Only Accountant or Admin can record manual offline payments")

    if payload.gateway == "razorpay" and payload.gateway_signature:
        if not verify_razorpay_signature(payload.gateway_order_id, payload.gateway_payment_id, payload.gateway_signature):
            raise HTTPException(status_code=400, detail="Invalid Razorpay payment signature")

    balance = round(max(0.0, fee.amount - fee.paid_amount), 2)
    pay_amt = min(balance, payload.amount)
    if pay_amt <= 0:
        raise HTTPException(status_code=400, detail="Fee is already paid")

    fee.paid_amount = round(fee.paid_amount + pay_amt, 2)
    fee.status = "paid" if fee.paid_amount >= fee.amount else "partial"

    receipt = f"RCP-{uuid.uuid4().hex[:10].upper()}"
    payment = Payment(
        school_id=school_id,
        fee_id=fee.id,
        student_id=fee.student_id,
        payment_scope="school_fee",
        amount=pay_amt,
        currency="USD",
        gateway=payload.gateway,
        gateway_payment_id=payload.gateway_payment_id or f"pay_{uuid.uuid4().hex[:14]}",
        gateway_order_id=payload.gateway_order_id,
        payment_method=payload.payment_method,
        receipt_number=receipt,
        status="succeeded",
        paid_by_user_id=current_user.id,
    )
    db.add(payment)
    record_audit(db, school_id=school_id, user_id=current_user.id, action="fee_payment_recorded", resource_type="payment", resource_id=receipt, details={"amount": pay_amt, "gateway": payload.gateway}, request=request)
    db.commit()
    return {
        "receipt_number": receipt,
        "paid_amount": pay_amt,
        "remaining_balance": round(max(0.0, fee.amount - fee.paid_amount), 2),
        "fee_status": fee.status,
    }


@router.get("/payments")
def list_payments(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Payment).filter(Payment.school_id == school_id)
    if current_user.role == "student":
        st = db.query(Student).filter(Student.school_id == school_id, Student.user_id == current_user.id).first()
        q = q.filter(Payment.student_id == (st.id if st else ""))
    elif current_user.role == "parent":
        parent = db.query(ParentProfile).filter(ParentProfile.school_id == school_id, ParentProfile.user_id == current_user.id).first()
        links = db.query(ParentStudentLink).filter(ParentStudentLink.school_id == school_id, ParentStudentLink.parent_id == (parent.id if parent else "")).all()
        q = q.filter(Payment.student_id.in_([l.student_id for l in links] or [""]))

    payments = q.order_by(Payment.paid_at.desc()).limit(100).all()
    students = {s.id: s for s in db.query(Student).filter(Student.school_id == school_id).all()}
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}
    return [
        {
            "id": p.id,
            "receipt_number": p.receipt_number,
            "payment_scope": p.payment_scope,
            "student_name": users.get(students[p.student_id].user_id, "") if p.student_id in students else "",
            "amount": p.amount,
            "currency": p.currency,
            "gateway": p.gateway,
            "payment_method": p.payment_method,
            "status": p.status,
            "paid_at": p.paid_at.isoformat(),
        }
        for p in payments
    ]


@router.get("/subscription")
def get_school_subscription(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "accountant")),
    db: Session = Depends(get_db),
):
    school = db.query(School).filter(School.id == school_id).first()
    plans = db.query(SubscriptionPlan).filter(SubscriptionPlan.is_active == True).order_by(SubscriptionPlan.price_monthly.asc()).all()
    students_cnt = db.query(Student).filter(Student.school_id == school_id).count()
    teachers_cnt = db.query(User).filter(User.school_id == school_id, User.role == "teacher").count()
    return {
        "current_plan": school.subscription_plan.slug if school.subscription_plan else "free_trial",
        "subscription_status": school.subscription_status,
        "usage": {"students": students_cnt, "teachers": teachers_cnt},
        "available_plans": [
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


@router.post("/subscription/checkout")
async def create_subscription_checkout(
    payload: SubscriptionCheckoutIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.slug == payload.plan_slug).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    amount = plan.price_yearly if payload.billing_cycle == "yearly" else plan.price_monthly
    if amount <= 0:
        return {"mode": "free", "amount": 0.0, "plan_slug": plan.slug}

    if payload.gateway == "razorpay":
        return await create_razorpay_order(
            amount=amount,
            currency="USD",
            receipt=f"SUB-{school_id[:8]}",
            notes={"school_id": school_id, "plan_slug": plan.slug},
        )
    return await create_stripe_checkout_session(
        amount=amount,
        currency="USD",
        description=f"EduCorner {plan.name} ({payload.billing_cycle})",
        success_url=f"{settings.APP_BASE_URL}/billing?upgraded={plan.slug}",
        cancel_url=f"{settings.APP_BASE_URL}/billing",
        metadata={"school_id": school_id, "plan_slug": plan.slug},
    )


@router.post("/subscription/confirm")
def confirm_subscription_upgrade(
    request: Request,
    payload: SubscriptionConfirmIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.slug == payload.plan_slug).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    school = db.query(School).filter(School.id == school_id).first()

    if payload.gateway == "razorpay" and payload.gateway_signature:
        if not verify_razorpay_signature(payload.session_or_order_id, payload.gateway_payment_id, payload.gateway_signature):
            raise HTTPException(status_code=400, detail="Invalid Razorpay signature")

    amount = plan.price_yearly if payload.billing_cycle == "yearly" else plan.price_monthly
    school.subscription_plan_id = plan.id
    school.subscription_status = "trialing" if plan.slug == "free_trial" else "active"

    receipt = f"SAAS-{uuid.uuid4().hex[:10].upper()}"
    if amount > 0:
        db.add(Payment(
            school_id=school_id,
            payment_scope="saas_subscription",
            amount=amount,
            currency="USD",
            gateway=payload.gateway,
            gateway_order_id=payload.session_or_order_id,
            gateway_payment_id=payload.gateway_payment_id or f"sub_{uuid.uuid4().hex[:14]}",
            payment_method="card",
            receipt_number=receipt,
            status="succeeded",
            paid_by_user_id=current_user.id,
        ))
    record_audit(db, school_id=school_id, user_id=current_user.id, action="subscription_upgraded", resource_type="subscription", resource_id=plan.slug, details={"amount": amount}, request=request)
    db.commit()
    return {"plan": plan.slug, "subscription_status": school.subscription_status, "receipt_number": receipt}
