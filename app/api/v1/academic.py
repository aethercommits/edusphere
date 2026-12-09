from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import save_tenant_upload
from app.core.tenant import (
    SCHOOL_ADMIN_ROLES,
    STAFF_ROLES,
    enforce_school_record,
    get_current_user,
    get_tenant_school_id,
    require_roles,
)
from app.models.academic import (
    CalendarEvent,
    SchoolClass,
    Student,
    StudyMaterial,
    Subject,
    Timetable,
)
from app.models.core import School, User

router = APIRouter(prefix="/academic", tags=["Academic & Resources"])


class ClassIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    section: str = Field(default="A", max_length=30)
    grade_level: int = Field(ge=1, le=16, default=1)
    academic_year: str = "2026-2027"
    class_teacher_id: Optional[str] = None
    room_number: str = ""
    capacity: int = 40


class SubjectIn(BaseModel):
    class_id: str
    name: str = Field(min_length=1, max_length=120)
    code: str = Field(min_length=1, max_length=40)
    teacher_id: Optional[str] = None
    credits: int = 1
    description: str = ""


class AssignStudentClassIn(BaseModel):
    class_id: str
    roll_number: str = ""


class TimetableIn(BaseModel):
    class_id: str
    subject_id: str
    teacher_id: Optional[str] = None
    day_of_week: str
    start_time: str
    end_time: str
    room: str = ""


class CalendarEventIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    event_type: str = "event"
    start_date: datetime
    end_date: datetime
    location: str = ""


@router.get("/classes")
def list_classes(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    classes = db.query(SchoolClass).filter(SchoolClass.school_id == school_id).order_by(SchoolClass.grade_level.asc(), SchoolClass.name.asc()).all()
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}
    result = []
    for c in classes:
        st_count = db.query(Student).filter(Student.school_id == school_id, Student.class_id == c.id).count()
        result.append({
            "id": c.id,
            "name": c.name,
            "section": c.section,
            "grade_level": c.grade_level,
            "academic_year": c.academic_year,
            "class_teacher_id": c.class_teacher_id,
            "class_teacher_name": users.get(c.class_teacher_id, "Unassigned") if c.class_teacher_id else "Unassigned",
            "room_number": c.room_number,
            "capacity": c.capacity,
            "students_count": st_count,
        })
    return result


@router.post("/classes", status_code=201)
def create_class(
    payload: ClassIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    existing = db.query(SchoolClass).filter(
        SchoolClass.school_id == school_id,
        SchoolClass.name == payload.name.strip(),
        SchoolClass.section == payload.section.strip(),
        SchoolClass.academic_year == payload.academic_year,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="Class with this name and section already exists")

    cls = SchoolClass(
        school_id=school_id,
        name=payload.name.strip(),
        section=payload.section.strip(),
        grade_level=payload.grade_level,
        academic_year=payload.academic_year,
        class_teacher_id=payload.class_teacher_id or None,
        room_number=payload.room_number,
        capacity=payload.capacity,
    )
    db.add(cls)
    db.commit()
    db.refresh(cls)
    return cls


@router.get("/subjects")
def list_subjects(
    class_id: Optional[str] = None,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Subject).filter(Subject.school_id == school_id)
    if class_id:
        q = q.filter(Subject.class_id == class_id)
    subjects = q.order_by(Subject.name.asc()).all()
    classes = {c.id: f"{c.name} {c.section}" for c in db.query(SchoolClass).filter(SchoolClass.school_id == school_id).all()}
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}
    return [
        {
            "id": s.id,
            "class_id": s.class_id,
            "class_name": classes.get(s.class_id, ""),
            "name": s.name,
            "code": s.code,
            "teacher_id": s.teacher_id,
            "teacher_name": users.get(s.teacher_id, "Unassigned") if s.teacher_id else "Unassigned",
            "credits": s.credits,
            "description": s.description,
        }
        for s in subjects
    ]


@router.post("/subjects", status_code=201)
def create_subject(
    payload: SubjectIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "teacher")),
    db: Session = Depends(get_db),
):
    cls = db.query(SchoolClass).filter(SchoolClass.id == payload.class_id, SchoolClass.school_id == school_id).first()
    enforce_school_record(cls, school_id, "Class")
    subj = Subject(
        school_id=school_id,
        class_id=payload.class_id,
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        teacher_id=payload.teacher_id or None,
        credits=payload.credits,
        description=payload.description,
    )
    db.add(subj)
    db.commit()
    db.refresh(subj)
    return subj


@router.get("/students")
def list_students(
    class_id: Optional[str] = None,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Student).filter(Student.school_id == school_id)
    if class_id:
        q = q.filter(Student.class_id == class_id)
    students = q.all()
    users = {u.id: u for u in db.query(User).filter(User.school_id == school_id).all()}
    classes = {c.id: f"{c.name} {c.section}" for c in db.query(SchoolClass).filter(SchoolClass.school_id == school_id).all()}
    return [
        {
            "id": st.id,
            "user_id": st.user_id,
            "full_name": users[st.user_id].full_name if st.user_id in users else "",
            "email": users[st.user_id].email if st.user_id in users else "",
            "admission_number": st.admission_number,
            "roll_number": st.roll_number,
            "class_id": st.class_id,
            "class_name": classes.get(st.class_id, "Unassigned"),
            "loop_points": st.loop_points,
            "badges": st.badges_json or [],
            "guardian_name": st.guardian_name,
            "guardian_phone": st.guardian_phone,
        }
        for st in students
    ]


@router.put("/students/{student_id}/assign-class")
def assign_student_class(
    student_id: str,
    payload: AssignStudentClassIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    st = enforce_school_record(db.query(Student).filter(Student.id == student_id, Student.school_id == school_id).first(), school_id, "Student")
    cls = enforce_school_record(db.query(SchoolClass).filter(SchoolClass.id == payload.class_id, SchoolClass.school_id == school_id).first(), school_id, "Class")
    st.class_id = cls.id
    if payload.roll_number:
        st.roll_number = payload.roll_number
    db.commit()
    return {"message": "Student assigned to class"}


@router.get("/digital-id")
def get_my_digital_id(
    student_id: Optional[str] = None,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    school = db.query(School).filter(School.id == school_id).first()
    target_user = current_user
    st = None
    if student_id:
        st = enforce_school_record(db.query(Student).filter(Student.id == student_id, Student.school_id == school_id).first(), school_id, "Student")
        target_user = db.query(User).filter(User.id == st.user_id).first()
    elif current_user.role == "student":
        st = db.query(Student).filter(Student.user_id == current_user.id, Student.school_id == school_id).first()

    cls = db.query(SchoolClass).filter(SchoolClass.id == st.class_id).first() if (st and st.class_id) else None
    return {
        "card_code": f"EDU-{school.school_code.upper()}-{(st.admission_number if st else target_user.username.upper())}",
        "full_name": target_user.full_name,
        "role": target_user.role,
        "email": target_user.email,
        "school_name": school.name,
        "school_code": school.school_code,
        "school_logo": school.logo_url,
        "primary_color": school.primary_color,
        "secondary_color": school.secondary_color,
        "academic_year": school.academic_year,
        "admission_number": st.admission_number if st else None,
        "roll_number": st.roll_number if st else None,
        "class_name": f"{cls.name} {cls.section}" if cls else None,
        "blood_group": st.blood_group if st else None,
        "guardian_phone": st.guardian_phone if st else target_user.phone,
        "loop_points": st.loop_points if st else 0,
    }


@router.get("/timetable")
def get_timetable(
    class_id: Optional[str] = None,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Timetable).filter(Timetable.school_id == school_id)
    if class_id:
        q = q.filter(Timetable.class_id == class_id)
    elif current_user.role == "student":
        st = db.query(Student).filter(Student.user_id == current_user.id, Student.school_id == school_id).first()
        if st and st.class_id:
            q = q.filter(Timetable.class_id == st.class_id)
    elif current_user.role == "teacher":
        q = q.filter(Timetable.teacher_id == current_user.id)

    slots = q.order_by(Timetable.start_time.asc()).all()
    classes = {c.id: f"{c.name} {c.section}" for c in db.query(SchoolClass).filter(SchoolClass.school_id == school_id).all()}
    subjects = {s.id: s.name for s in db.query(Subject).filter(Subject.school_id == school_id).all()}
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}
    return [
        {
            "id": t.id,
            "class_id": t.class_id,
            "class_name": classes.get(t.class_id, ""),
            "subject_id": t.subject_id,
            "subject_name": subjects.get(t.subject_id, ""),
            "teacher_id": t.teacher_id,
            "teacher_name": users.get(t.teacher_id, "TBA") if t.teacher_id else "TBA",
            "day_of_week": t.day_of_week,
            "start_time": t.start_time,
            "end_time": t.end_time,
            "room": t.room,
        }
        for t in slots
    ]


@router.post("/timetable", status_code=201)
def create_timetable_slot(
    payload: TimetableIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    enforce_school_record(db.query(SchoolClass).filter(SchoolClass.id == payload.class_id, SchoolClass.school_id == school_id).first(), school_id, "Class")
    enforce_school_record(db.query(Subject).filter(Subject.id == payload.subject_id, Subject.school_id == school_id).first(), school_id, "Subject")
    slot = Timetable(school_id=school_id, **payload.model_dump())
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return slot


@router.delete("/timetable/{slot_id}")
def delete_timetable_slot(
    slot_id: str,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    slot = enforce_school_record(db.query(Timetable).filter(Timetable.id == slot_id, Timetable.school_id == school_id).first(), school_id, "Timetable slot")
    db.delete(slot)
    db.commit()
    return {"deleted": True}


@router.get("/calendar")
def list_calendar_events(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    events = db.query(CalendarEvent).filter(CalendarEvent.school_id == school_id).order_by(CalendarEvent.start_date.asc()).all()
    return [
        {
            "id": e.id,
            "title": e.title,
            "description": e.description,
            "event_type": e.event_type,
            "start_date": e.start_date.isoformat(),
            "end_date": e.end_date.isoformat(),
            "location": e.location,
        }
        for e in events
    ]


@router.post("/calendar", status_code=201)
def create_calendar_event(
    payload: CalendarEventIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "teacher")),
    db: Session = Depends(get_db),
):
    ev = CalendarEvent(
        school_id=school_id,
        created_by_user_id=current_user.id,
        **payload.model_dump(),
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev


@router.get("/resources")
def list_study_materials(
    class_id: Optional[str] = None,
    subject_id: Optional[str] = None,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(StudyMaterial).filter(StudyMaterial.school_id == school_id)
    if class_id:
        q = q.filter(StudyMaterial.class_id == class_id)
    elif current_user.role == "student":
        st = db.query(Student).filter(Student.user_id == current_user.id, Student.school_id == school_id).first()
        if st and st.class_id:
            q = q.filter(StudyMaterial.class_id == st.class_id)
    if subject_id:
        q = q.filter(StudyMaterial.subject_id == subject_id)
    items = q.order_by(StudyMaterial.created_at.desc()).all()
    classes = {c.id: f"{c.name} {c.section}" for c in db.query(SchoolClass).filter(SchoolClass.school_id == school_id).all()}
    subjects = {s.id: s.name for s in db.query(Subject).filter(Subject.school_id == school_id).all()}
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}
    return [
        {
            "id": m.id,
            "title": m.title,
            "description": m.description,
            "resource_type": m.resource_type,
            "class_id": m.class_id,
            "class_name": classes.get(m.class_id, ""),
            "subject_id": m.subject_id,
            "subject_name": subjects.get(m.subject_id, "General"),
            "uploaded_by": users.get(m.uploaded_by_user_id, "Faculty"),
            "file_url": m.file_url,
            "external_url": m.external_url,
            "downloads_count": m.downloads_count,
            "created_at": m.created_at.isoformat(),
        }
        for m in items
    ]


@router.post("/resources", status_code=201)
async def upload_study_material(
    title: str = Form(...),
    class_id: str = Form(...),
    subject_id: str = Form(""),
    description: str = Form(""),
    resource_type: str = Form("document"),
    external_url: str = Form(""),
    file: Optional[UploadFile] = File(None),
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "teacher")),
    db: Session = Depends(get_db),
):
    enforce_school_record(db.query(SchoolClass).filter(SchoolClass.id == class_id, SchoolClass.school_id == school_id).first(), school_id, "Class")
    file_url = ""
    size_bytes = 0
    if file and file.filename:
        saved = await save_tenant_upload(file, school_id, subfolder="resources")
        file_url = saved["file_url"]
        size_bytes = saved["size_bytes"]

    mat = StudyMaterial(
        school_id=school_id,
        class_id=class_id,
        subject_id=subject_id or None,
        uploaded_by_user_id=current_user.id,
        title=title.strip(),
        description=description.strip(),
        resource_type=resource_type,
        file_url=file_url,
        external_url=external_url.strip(),
        file_size_bytes=size_bytes,
    )
    db.add(mat)
    db.commit()
    db.refresh(mat)
    return mat
