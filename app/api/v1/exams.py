import uuid
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenant import (
    SCHOOL_ADMIN_ROLES,
    enforce_school_record,
    get_current_user,
    get_tenant_school_id,
    require_roles,
)
from app.models.academic import (
    Certificate,
    Exam,
    Mark,
    ParentProfile,
    ParentStudentLink,
    SchoolClass,
    Student,
    Subject,
)
from app.models.core import School, User

router = APIRouter(prefix="/exams", tags=["Exams, Marks & Report Cards"])


class ExamIn(BaseModel):
    class_id: str
    subject_id: Optional[str] = None
    title: str
    exam_type: str = "unit_test"
    exam_date: date
    start_time: str = "09:00"
    end_time: str = "11:00"
    max_marks: float = 100.0
    passing_marks: float = 35.0
    room: str = ""


class MarkEntryIn(BaseModel):
    student_id: str
    marks_obtained: float
    remarks: str = ""
    is_absent: bool = False


class BulkMarksIn(BaseModel):
    entries: List[MarkEntryIn]


class CertificateIn(BaseModel):
    student_id: str
    title: str
    category: str = "Academic Excellence"
    description: str = ""
    issued_date: date


def _compute_grade(marks_obtained: float, max_marks: float, is_absent: bool) -> str:
    if is_absent:
        return "AB"
    if max_marks <= 0:
        return "N/A"
    pct = (marks_obtained / max_marks) * 100
    if pct >= 90:
        return "A+"
    if pct >= 80:
        return "A"
    if pct >= 70:
        return "B+"
    if pct >= 60:
        return "B"
    if pct >= 50:
        return "C"
    if pct >= 35:
        return "D"
    return "F"


@router.get("")
def list_exams(
    class_id: Optional[str] = None,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Exam).filter(Exam.school_id == school_id)
    if class_id:
        q = q.filter(Exam.class_id == class_id)
    elif current_user.role == "student":
        st = db.query(Student).filter(Student.school_id == school_id, Student.user_id == current_user.id).first()
        if st and st.class_id:
            q = q.filter(Exam.class_id == st.class_id)
    exams = q.order_by(Exam.exam_date.asc()).all()
    classes = {c.id: f"{c.name} {c.section}" for c in db.query(SchoolClass).filter(SchoolClass.school_id == school_id).all()}
    subjects = {s.id: s.name for s in db.query(Subject).filter(Subject.school_id == school_id).all()}
    return [
        {
            "id": e.id,
            "class_id": e.class_id,
            "class_name": classes.get(e.class_id, ""),
            "subject_id": e.subject_id,
            "subject_name": subjects.get(e.subject_id, "All Subjects"),
            "title": e.title,
            "exam_type": e.exam_type,
            "exam_date": e.exam_date.isoformat(),
            "start_time": e.start_time,
            "end_time": e.end_time,
            "max_marks": e.max_marks,
            "passing_marks": e.passing_marks,
            "room": e.room,
        }
        for e in exams
    ]


@router.post("", status_code=201)
def create_exam(
    payload: ExamIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "teacher")),
    db: Session = Depends(get_db),
):
    enforce_school_record(db.query(SchoolClass).filter(SchoolClass.id == payload.class_id, SchoolClass.school_id == school_id).first(), school_id, "Class")
    exam = Exam(school_id=school_id, created_by_user_id=current_user.id, **payload.model_dump())
    db.add(exam)
    db.commit()
    db.refresh(exam)
    return exam


@router.get("/{exam_id}/marks")
def get_exam_marks_sheet(
    exam_id: str,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "teacher")),
    db: Session = Depends(get_db),
):
    exam = enforce_school_record(db.query(Exam).filter(Exam.id == exam_id, Exam.school_id == school_id).first(), school_id, "Exam")
    students = db.query(Student).filter(Student.school_id == school_id, Student.class_id == exam.class_id).all()
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}
    marks_map = {m.student_id: m for m in db.query(Mark).filter(Mark.school_id == school_id, Mark.exam_id == exam.id).all()}
    return [
        {
            "student_id": st.id,
            "student_name": users.get(st.user_id, st.admission_number),
            "admission_number": st.admission_number,
            "marks_obtained": marks_map[st.id].marks_obtained if st.id in marks_map else 0.0,
            "grade": marks_map[st.id].grade if st.id in marks_map else "",
            "remarks": marks_map[st.id].remarks if st.id in marks_map else "",
            "is_absent": marks_map[st.id].is_absent if st.id in marks_map else False,
            "recorded": st.id in marks_map,
        }
        for st in students
    ]


@router.post("/{exam_id}/marks")
def record_exam_marks(
    exam_id: str,
    payload: BulkMarksIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "teacher")),
    db: Session = Depends(get_db),
):
    exam = enforce_school_record(db.query(Exam).filter(Exam.id == exam_id, Exam.school_id == school_id).first(), school_id, "Exam")
    for entry in payload.entries:
        st = db.query(Student).filter(Student.id == entry.student_id, Student.school_id == school_id).first()
        if not st:
            continue
        grade = _compute_grade(entry.marks_obtained, exam.max_marks, entry.is_absent)
        existing = db.query(Mark).filter(Mark.school_id == school_id, Mark.exam_id == exam.id, Mark.student_id == st.id).first()
        if existing:
            existing.marks_obtained = 0.0 if entry.is_absent else entry.marks_obtained
            existing.grade = grade
            existing.remarks = entry.remarks
            existing.is_absent = entry.is_absent
            existing.recorded_by_user_id = current_user.id
        else:
            db.add(Mark(
                school_id=school_id,
                exam_id=exam.id,
                student_id=st.id,
                marks_obtained=0.0 if entry.is_absent else entry.marks_obtained,
                grade=grade,
                remarks=entry.remarks,
                is_absent=entry.is_absent,
                recorded_by_user_id=current_user.id,
            ))
    db.commit()
    return {"saved": len(payload.entries)}


@router.get("/report-card/{student_id}")
def get_report_card(
    student_id: str,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "student":
        own = db.query(Student).filter(Student.school_id == school_id, Student.user_id == current_user.id).first()
        if not own or own.id != student_id:
            raise HTTPException(status_code=403, detail="Students can only view their own report card")
    elif current_user.role == "parent":
        parent = db.query(ParentProfile).filter(ParentProfile.school_id == school_id, ParentProfile.user_id == current_user.id).first()
        link = db.query(ParentStudentLink).filter(
            ParentStudentLink.school_id == school_id,
            ParentStudentLink.parent_id == (parent.id if parent else ""),
            ParentStudentLink.student_id == student_id,
        ).first()
        if not link:
            raise HTTPException(status_code=403, detail="Not authorized for this student's report card")

    st = enforce_school_record(db.query(Student).filter(Student.id == student_id, Student.school_id == school_id).first(), school_id, "Student")
    user = db.query(User).filter(User.id == st.user_id).first()
    school = db.query(School).filter(School.id == school_id).first()
    cls = db.query(SchoolClass).filter(SchoolClass.id == st.class_id).first() if st.class_id else None

    marks = db.query(Mark).filter(Mark.school_id == school_id, Mark.student_id == st.id).all()
    exams = {e.id: e for e in db.query(Exam).filter(Exam.school_id == school_id).all()}
    subjects = {s.id: s.name for s in db.query(Subject).filter(Subject.school_id == school_id).all()}

    items = []
    total_obt = 0.0
    total_max = 0.0
    for m in marks:
        ex = exams.get(m.exam_id)
        if not ex:
            continue
        total_obt += m.marks_obtained
        total_max += ex.max_marks
        items.append({
            "exam_title": ex.title,
            "exam_type": ex.exam_type,
            "exam_date": ex.exam_date.isoformat(),
            "subject": subjects.get(ex.subject_id, "General"),
            "marks_obtained": m.marks_obtained,
            "max_marks": ex.max_marks,
            "percentage": round((m.marks_obtained / ex.max_marks) * 100, 1) if ex.max_marks > 0 else 0.0,
            "grade": m.grade,
            "remarks": m.remarks,
            "passed": (not m.is_absent) and m.marks_obtained >= ex.passing_marks,
        })

    overall_pct = round((total_obt / total_max) * 100, 1) if total_max > 0 else 0.0
    overall_grade = _compute_grade(total_obt, total_max, False) if total_max > 0 else "N/A"
    certs = db.query(Certificate).filter(Certificate.school_id == school_id, Certificate.student_id == st.id).all()

    return {
        "school": {
            "name": school.name,
            "logo_url": school.logo_url,
            "primary_color": school.primary_color,
            "principal_name": school.principal_name,
            "academic_year": school.academic_year,
            "address": school.address,
        },
        "student": {
            "id": st.id,
            "full_name": user.full_name if user else "",
            "admission_number": st.admission_number,
            "roll_number": st.roll_number,
            "class_name": f"{cls.name} {cls.section}" if cls else "Unassigned",
            "loop_points": st.loop_points,
        },
        "overall_obtained": total_obt,
        "overall_max": total_max,
        "overall_percentage": overall_pct,
        "overall_grade": overall_grade,
        "subjects": items,
        "certificates": [
            {
                "id": c.id,
                "title": c.title,
                "category": c.category,
                "description": c.description,
                "issued_date": c.issued_date.isoformat(),
                "certificate_code": c.certificate_code,
            }
            for c in certs
        ],
    }


@router.get("/certificates")
def list_certificates(
    student_id: Optional[str] = None,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Certificate).filter(Certificate.school_id == school_id)
    if current_user.role == "student":
        st = db.query(Student).filter(Student.school_id == school_id, Student.user_id == current_user.id).first()
        q = q.filter(Certificate.student_id == (st.id if st else ""))
    elif student_id:
        q = q.filter(Certificate.student_id == student_id)
    certs = q.order_by(Certificate.issued_date.desc()).all()
    students = {s.id: s for s in db.query(Student).filter(Student.school_id == school_id).all()}
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}
    return [
        {
            "id": c.id,
            "student_id": c.student_id,
            "student_name": users.get(students[c.student_id].user_id, "") if c.student_id in students else "",
            "title": c.title,
            "category": c.category,
            "description": c.description,
            "issued_date": c.issued_date.isoformat(),
            "certificate_code": c.certificate_code,
        }
        for c in certs
    ]


@router.post("/certificates", status_code=201)
def issue_certificate(
    payload: CertificateIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "teacher")),
    db: Session = Depends(get_db),
):
    enforce_school_record(db.query(Student).filter(Student.id == payload.student_id, Student.school_id == school_id).first(), school_id, "Student")
    cert = Certificate(
        school_id=school_id,
        issued_by_user_id=current_user.id,
        certificate_code=f"CERT-{uuid.uuid4().hex[:8].upper()}",
        **payload.model_dump(),
    )
    db.add(cert)
    db.commit()
    db.refresh(cert)
    return cert
