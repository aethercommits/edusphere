import csv
import io
import secrets
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.core.tenant import check_plan_limit
from app.models.academic import ParentProfile, SchoolClass, Student, Teacher
from app.models.core import EmailAccount, School, User


def resolve_school_email_domain(school: School) -> str:
    if school.custom_domain and school.domain_verified:
        return school.custom_domain.lower()
    return school.default_email_domain.lower()


def provision_user_with_email(
    db: Session,
    *,
    school: School,
    username: str,
    full_name: str,
    role: str,
    password: str,
    personal_email: str = "",
    phone: str = "",
    class_id: str = "",
    admission_or_emp_id: str = "",
) -> Dict[str, Any]:
    clean_username = "".join(c for c in username.strip().lower() if c.isalnum() or c in (".", "_", "-"))
    if not clean_username:
        raise ValueError("Invalid username")

    domain = resolve_school_email_domain(school)
    official_email = f"{clean_username}@{domain}"

    if db.query(User).filter(User.email == official_email).first():
        raise ValueError(f"Email {official_email} already exists")
    if db.query(User).filter(User.school_id == school.id, User.username == clean_username).first():
        raise ValueError(f"Username '{clean_username}' already exists in this school")

    # Enforce plan limits
    if role == "student":
        cnt = db.query(Student).filter(Student.school_id == school.id).count()
        check_plan_limit(db, school.id, "max_students", cnt, "students")
    elif role == "teacher":
        cnt = db.query(Teacher).filter(Teacher.school_id == school.id).count()
        check_plan_limit(db, school.id, "max_teachers", cnt, "teachers")

    email_cnt = db.query(EmailAccount).filter(EmailAccount.school_id == school.id).count()
    check_plan_limit(db, school.id, "max_email_accounts", email_cnt, "school email accounts")

    user = User(
        school_id=school.id,
        username=clean_username,
        email=official_email,
        personal_email=personal_email or None,
        password_hash=hash_password(password),
        full_name=full_name.strip(),
        role=role,
        phone=phone.strip(),
        is_active=True,
        email_verified=True,
    )
    db.add(user)
    db.flush()

    email_acct = EmailAccount(
        school_id=school.id,
        user_id=user.id,
        email_address=official_email,
        domain=domain,
        aliases_json=[],
        is_active=True,
    )
    db.add(email_acct)

    if role == "student":
        adm = admission_or_emp_id.strip() or f"ADM-{clean_username.upper()}"
        target_cls_id = None
        if class_id:
            cls = db.query(SchoolClass).filter(SchoolClass.id == class_id, SchoolClass.school_id == school.id).first()
            if cls:
                target_cls_id = cls.id
        db.add(Student(
            school_id=school.id,
            user_id=user.id,
            class_id=target_cls_id,
            admission_number=adm,
        ))
    elif role == "teacher":
        emp = admission_or_emp_id.strip() or f"EMP-{clean_username.upper()}"
        db.add(Teacher(
            school_id=school.id,
            user_id=user.id,
            employee_id=emp,
        ))
    elif role == "parent":
        db.add(ParentProfile(
            school_id=school.id,
            user_id=user.id,
        ))

    return {
        "user_id": user.id,
        "username": clean_username,
        "email": official_email,
        "full_name": user.full_name,
        "role": role,
        "temporary_password": password,
    }


def bulk_import_users_csv(db: Session, school: School, csv_text: str) -> Dict[str, Any]:
    """Import users from CSV columns: username,full_name,role,personal_email,phone,class_name,id_number,password"""
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    classes = {
        f"{c.name} {c.section}".strip().lower(): c.id
        for c in db.query(SchoolClass).filter(SchoolClass.school_id == school.id).all()
    }
    created: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []

    for idx, row in enumerate(reader, start=2):
        try:
            username = (row.get("username") or "").strip()
            full_name = (row.get("full_name") or "").strip()
            role = (row.get("role") or "student").strip().lower()
            password = (row.get("password") or "").strip() or secrets.token_urlsafe(8)
            cls_key = (row.get("class_name") or "").strip().lower()
            cls_id = classes.get(cls_key, "")
            res = provision_user_with_email(
                db,
                school=school,
                username=username,
                full_name=full_name,
                role=role,
                password=password,
                personal_email=(row.get("personal_email") or "").strip(),
                phone=(row.get("phone") or "").strip(),
                class_id=cls_id,
                admission_or_emp_id=(row.get("id_number") or "").strip(),
            )
            created.append(res)
        except Exception as exc:
            errors.append({"row": idx, "username": row.get("username", ""), "error": str(exc)})

    db.commit()
    return {"created_count": len(created), "error_count": len(errors), "created": created, "errors": errors}
