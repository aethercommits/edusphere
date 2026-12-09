from datetime import date
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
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
from app.models.academic import Attendance, ParentProfile, ParentStudentLink, SchoolClass, Student
from app.models.core import User
from app.models.operations import Notification
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/attendance", tags=["Attendance"])


class AttendanceEntryIn(BaseModel):
    student_id: str
    status: str  # present, absent, late, excused
    remarks: str = ""


class MarkAttendanceIn(BaseModel):
    class_id: str
    subject_id: Optional[str] = None
    date: date
    entries: List[AttendanceEntryIn]


@router.get("/class-sheet")
def get_class_attendance_sheet(
    class_id: str,
    target_date: date,
    subject_id: Optional[str] = None,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "teacher")),
    db: Session = Depends(get_db),
):
    enforce_school_record(db.query(SchoolClass).filter(SchoolClass.id == class_id, SchoolClass.school_id == school_id).first(), school_id, "Class")
    students = db.query(Student).filter(Student.school_id == school_id, Student.class_id == class_id).all()
    users = {u.id: u for u in db.query(User).filter(User.school_id == school_id).all()}

    q = db.query(Attendance).filter(Attendance.school_id == school_id, Attendance.class_id == class_id, Attendance.date == target_date)
    if subject_id:
        q = q.filter(Attendance.subject_id == subject_id)
    else:
        q = q.filter(Attendance.subject_id.is_(None))
    existing = {a.student_id: a for a in q.all()}

    return [
        {
            "student_id": s.id,
            "full_name": users[s.user_id].full_name if s.user_id in users else "",
            "admission_number": s.admission_number,
            "roll_number": s.roll_number,
            "status": existing[s.id].status if s.id in existing else "present",
            "remarks": existing[s.id].remarks if s.id in existing else "",
            "marked": s.id in existing,
        }
        for s in students
    ]


@router.post("/mark")
async def mark_attendance(
    payload: MarkAttendanceIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "teacher")),
    db: Session = Depends(get_db),
):
    enforce_school_record(db.query(SchoolClass).filter(SchoolClass.id == payload.class_id, SchoolClass.school_id == school_id).first(), school_id, "Class")
    students_map = {s.id: s for s in db.query(Student).filter(Student.school_id == school_id).all()}
    users_map = {u.id: u for u in db.query(User).filter(User.school_id == school_id).all()}

    absent_notifications = []
    for entry in payload.entries:
        if entry.status not in ("present", "absent", "late", "excused"):
            raise HTTPException(status_code=400, detail=f"Invalid attendance status '{entry.status}'")
        st = students_map.get(entry.student_id)
        if not st:
            continue

        q = db.query(Attendance).filter(
            Attendance.school_id == school_id,
            Attendance.student_id == st.id,
            Attendance.date == payload.date,
        )
        if payload.subject_id:
            q = q.filter(Attendance.subject_id == payload.subject_id)
        else:
            q = q.filter(Attendance.subject_id.is_(None))
        rec = q.first()

        if rec:
            rec.status = entry.status
            rec.remarks = entry.remarks
            rec.marked_by_user_id = current_user.id
        else:
            rec = Attendance(
                school_id=school_id,
                student_id=st.id,
                class_id=payload.class_id,
                subject_id=payload.subject_id or None,
                date=payload.date,
                status=entry.status,
                remarks=entry.remarks,
                marked_by_user_id=current_user.id,
            )
            db.add(rec)

        if entry.status == "absent":
            student_name = users_map[st.user_id].full_name if st.user_id in users_map else st.admission_number
            links = db.query(ParentStudentLink).filter(ParentStudentLink.school_id == school_id, ParentStudentLink.student_id == st.id).all()
            for link in links:
                parent = db.query(ParentProfile).filter(ParentProfile.id == link.parent_id, ParentProfile.school_id == school_id).first()
                if parent:
                    notif = Notification(
                        school_id=school_id,
                        user_id=parent.user_id,
                        title="Attendance Alert",
                        body=f"{student_name} was marked absent on {payload.date.isoformat()}.",
                        category="attendance",
                        link_url="/attendance",
                    )
                    db.add(notif)
                    absent_notifications.append((parent.user_id, notif.title, notif.body))

    db.commit()

    for uid, title, body in absent_notifications:
        await ws_manager.send_to_user(school_id, uid, {"type": "notification", "title": title, "body": body})

    return {"marked_count": len(payload.entries), "date": payload.date.isoformat()}


@router.get("/records")
def get_attendance_records(
    student_id: Optional[str] = None,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_student_ids: List[str] = []
    if current_user.role == "student":
        st = db.query(Student).filter(Student.school_id == school_id, Student.user_id == current_user.id).first()
        if st:
            target_student_ids = [st.id]
    elif current_user.role == "parent":
        parent = db.query(ParentProfile).filter(ParentProfile.school_id == school_id, ParentProfile.user_id == current_user.id).first()
        if parent:
            links = db.query(ParentStudentLink).filter(ParentStudentLink.school_id == school_id, ParentStudentLink.parent_id == parent.id).all()
            allowed_ids = [l.student_id for l in links]
            if student_id:
                if student_id not in allowed_ids:
                    raise HTTPException(status_code=403, detail="Not authorized for this student")
                target_student_ids = [student_id]
            else:
                target_student_ids = allowed_ids
    elif student_id:
        enforce_school_record(db.query(Student).filter(Student.id == student_id, Student.school_id == school_id).first(), school_id, "Student")
        target_student_ids = [student_id]

    q = db.query(Attendance).filter(Attendance.school_id == school_id)
    if target_student_ids:
        q = q.filter(Attendance.student_id.in_(target_student_ids))
    elif current_user.role in ("student", "parent"):
        return {"summary": {"total": 0, "present": 0, "absent": 0, "late": 0, "rate": 100.0}, "records": []}

    rows = q.order_by(Attendance.date.desc()).limit(120).all()
    total = len(rows)
    present = sum(1 for r in rows if r.status == "present")
    late = sum(1 for r in rows if r.status == "late")
    absent = sum(1 for r in rows if r.status == "absent")
    excused = sum(1 for r in rows if r.status == "excused")
    rate = round(((present + late) / total) * 100, 1) if total else 100.0

    students = {s.id: s for s in db.query(Student).filter(Student.school_id == school_id).all()}
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}

    return {
        "summary": {"total": total, "present": present, "late": late, "absent": absent, "excused": excused, "rate": rate},
        "records": [
            {
                "id": r.id,
                "student_id": r.student_id,
                "student_name": users.get(students[r.student_id].user_id, "") if r.student_id in students else "",
                "date": r.date.isoformat(),
                "status": r.status,
                "remarks": r.remarks,
            }
            for r in rows
        ],
    }
