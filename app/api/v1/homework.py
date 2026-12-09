from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import save_tenant_upload
from app.core.tenant import (
    SCHOOL_ADMIN_ROLES,
    enforce_school_record,
    get_current_user,
    get_tenant_school_id,
    require_roles,
)
from app.models.academic import (
    Homework,
    HomeworkSubmission,
    ParentProfile,
    ParentStudentLink,
    SchoolClass,
    Student,
    Subject,
)
from app.models.core import User
from app.models.operations import Notification
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/homework", tags=["My Tasks & Loop Points"])


class GradeSubmissionIn(BaseModel):
    marks_obtained: float
    feedback: str = ""


def _refresh_badges(student: Student) -> None:
    badges = set(student.badges_json or [])
    if student.loop_points >= 20:
        badges.add("First Task Completed")
    if student.loop_points >= 100:
        badges.add("Loop Achiever")
    if student.loop_points >= 250:
        badges.add("Scholar Star")
    if student.loop_points >= 500:
        badges.add("Campus Legend")
    student.badges_json = sorted(badges)


@router.get("/tasks")
def list_tasks(
    class_id: Optional[str] = None,
    student_id: Optional[str] = None,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_student: Optional[Student] = None
    if current_user.role == "student":
        target_student = db.query(Student).filter(Student.school_id == school_id, Student.user_id == current_user.id).first()
    elif current_user.role == "parent" and student_id:
        parent = db.query(ParentProfile).filter(ParentProfile.school_id == school_id, ParentProfile.user_id == current_user.id).first()
        if parent:
            link = db.query(ParentStudentLink).filter(
                ParentStudentLink.school_id == school_id,
                ParentStudentLink.parent_id == parent.id,
                ParentStudentLink.student_id == student_id,
            ).first()
            if not link:
                raise HTTPException(status_code=403, detail="Unauthorized student access")
            target_student = db.query(Student).filter(Student.id == student_id, Student.school_id == school_id).first()

    q = db.query(Homework).filter(Homework.school_id == school_id)
    if class_id:
        q = q.filter(Homework.class_id == class_id)
    elif target_student and target_student.class_id:
        q = q.filter(Homework.class_id == target_student.class_id)
    elif current_user.role == "teacher":
        q = q.filter(Homework.teacher_id == current_user.id)

    tasks = q.order_by(Homework.due_date.asc()).all()
    classes = {c.id: f"{c.name} {c.section}" for c in db.query(SchoolClass).filter(SchoolClass.school_id == school_id).all()}
    subjects = {s.id: s.name for s in db.query(Subject).filter(Subject.school_id == school_id).all()}
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}

    subs_by_hw = {}
    if target_student:
        for s in db.query(HomeworkSubmission).filter(HomeworkSubmission.school_id == school_id, HomeworkSubmission.student_id == target_student.id).all():
            subs_by_hw[s.homework_id] = s

    sub_counts = {}
    for s in db.query(HomeworkSubmission).filter(HomeworkSubmission.school_id == school_id).all():
        sub_counts[s.homework_id] = sub_counts.get(s.homework_id, 0) + 1

    return [
        {
            "id": t.id,
            "class_id": t.class_id,
            "class_name": classes.get(t.class_id, ""),
            "subject_id": t.subject_id,
            "subject_name": subjects.get(t.subject_id, "General"),
            "teacher_name": users.get(t.teacher_id, "Teacher"),
            "title": t.title,
            "description": t.description,
            "task_type": t.task_type,
            "due_date": t.due_date.isoformat(),
            "max_marks": t.max_marks,
            "loop_points_reward": t.loop_points_reward,
            "attachment_url": t.attachment_url,
            "submissions_count": sub_counts.get(t.id, 0),
            "my_submission": {
                "id": subs_by_hw[t.id].id,
                "status": subs_by_hw[t.id].status,
                "submitted_at": subs_by_hw[t.id].submitted_at.isoformat(),
                "marks_obtained": subs_by_hw[t.id].marks_obtained,
                "feedback": subs_by_hw[t.id].feedback,
                "content": subs_by_hw[t.id].content,
                "attachment_url": subs_by_hw[t.id].attachment_url,
            }
            if t.id in subs_by_hw
            else None,
        }
        for t in tasks
    ]


@router.post("/tasks", status_code=201)
async def create_task(
    class_id: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    due_date: str = Form(...),
    subject_id: str = Form(""),
    task_type: str = Form("homework"),
    max_marks: float = Form(100.0),
    loop_points_reward: int = Form(20),
    file: Optional[UploadFile] = File(None),
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "teacher")),
    db: Session = Depends(get_db),
):
    enforce_school_record(db.query(SchoolClass).filter(SchoolClass.id == class_id, SchoolClass.school_id == school_id).first(), school_id, "Class")
    try:
        parsed_due = datetime.fromisoformat(due_date.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid due_date ISO format")

    attachment_url = ""
    if file and file.filename:
        saved = await save_tenant_upload(file, school_id, subfolder="homework")
        attachment_url = saved["file_url"]

    hw = Homework(
        school_id=school_id,
        class_id=class_id,
        subject_id=subject_id or None,
        teacher_id=current_user.id,
        title=title.strip(),
        description=description.strip(),
        task_type=task_type,
        due_date=parsed_due,
        max_marks=max_marks,
        loop_points_reward=loop_points_reward,
        attachment_url=attachment_url,
    )
    db.add(hw)
    db.flush()

    # Notify students in the class
    class_students = db.query(Student).filter(Student.school_id == school_id, Student.class_id == class_id).all()
    for st in class_students:
        db.add(Notification(
            school_id=school_id,
            user_id=st.user_id,
            title=f"New Task: {hw.title}",
            body=f"Due {parsed_due.strftime('%b %d, %Y')} • +{hw.loop_points_reward} Loop Points",
            category="homework",
            link_url="/tasks",
        ))
    db.commit()

    for st in class_students:
        await ws_manager.send_to_user(school_id, st.user_id, {"type": "notification", "title": f"New Task: {hw.title}"})

    db.refresh(hw)
    return hw


@router.post("/tasks/{homework_id}/submit")
async def submit_task(
    homework_id: str,
    content: str = Form(""),
    file: Optional[UploadFile] = File(None),
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    hw = enforce_school_record(db.query(Homework).filter(Homework.id == homework_id, Homework.school_id == school_id).first(), school_id, "Task")
    student = db.query(Student).filter(Student.school_id == school_id, Student.user_id == current_user.id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")

    attachment_url = ""
    if file and file.filename:
        saved = await save_tenant_upload(file, school_id, subfolder="submissions")
        attachment_url = saved["file_url"]

    existing = db.query(HomeworkSubmission).filter(
        HomeworkSubmission.school_id == school_id,
        HomeworkSubmission.homework_id == hw.id,
        HomeworkSubmission.student_id == student.id,
    ).first()

    now = datetime.now(timezone.utc)
    due = hw.due_date.replace(tzinfo=timezone.utc) if hw.due_date.tzinfo is None else hw.due_date
    status_label = "late" if now > due else "submitted"

    if existing:
        existing.content = content
        if attachment_url:
            existing.attachment_url = attachment_url
        existing.submitted_at = now
        existing.status = status_label
        sub = existing
    else:
        sub = HomeworkSubmission(
            school_id=school_id,
            homework_id=hw.id,
            student_id=student.id,
            content=content,
            attachment_url=attachment_url,
            submitted_at=now,
            status=status_label,
        )
        db.add(sub)
        # Award participation Loop Points on first submission
        bonus = max(5, hw.loop_points_reward // 2)
        student.loop_points += bonus
        _refresh_badges(student)

    db.commit()
    return {"submission_id": sub.id, "status": sub.status, "loop_points": student.loop_points}


@router.get("/tasks/{homework_id}/submissions")
def list_task_submissions(
    homework_id: str,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "teacher")),
    db: Session = Depends(get_db),
):
    enforce_school_record(db.query(Homework).filter(Homework.id == homework_id, Homework.school_id == school_id).first(), school_id, "Task")
    subs = db.query(HomeworkSubmission).filter(HomeworkSubmission.school_id == school_id, HomeworkSubmission.homework_id == homework_id).all()
    students = {s.id: s for s in db.query(Student).filter(Student.school_id == school_id).all()}
    users = {u.id: u for u in db.query(User).filter(User.school_id == school_id).all()}
    return [
        {
            "id": s.id,
            "student_id": s.student_id,
            "student_name": users[students[s.student_id].user_id].full_name if s.student_id in students and students[s.student_id].user_id in users else "",
            "admission_number": students[s.student_id].admission_number if s.student_id in students else "",
            "content": s.content,
            "attachment_url": s.attachment_url,
            "submitted_at": s.submitted_at.isoformat(),
            "marks_obtained": s.marks_obtained,
            "feedback": s.feedback,
            "status": s.status,
        }
        for s in subs
    ]


@router.post("/submissions/{submission_id}/grade")
async def grade_submission(
    submission_id: str,
    payload: GradeSubmissionIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "teacher")),
    db: Session = Depends(get_db),
):
    sub = enforce_school_record(
        db.query(HomeworkSubmission).filter(HomeworkSubmission.id == submission_id, HomeworkSubmission.school_id == school_id).first(),
        school_id,
        "Submission",
    )
    hw = db.query(Homework).filter(Homework.id == sub.homework_id, Homework.school_id == school_id).first()
    already_graded = sub.status == "graded"
    sub.marks_obtained = payload.marks_obtained
    sub.feedback = payload.feedback
    sub.graded_by_user_id = current_user.id
    sub.graded_at = datetime.now(timezone.utc)
    sub.status = "graded"

    student = db.query(Student).filter(Student.id == sub.student_id, Student.school_id == school_id).first()
    if student and not already_graded and hw:
        # Award remaining Loop Points scaled by performance
        ratio = min(1.0, max(0.0, payload.marks_obtained / hw.max_marks)) if hw.max_marks > 0 else 1.0
        award = int(round((hw.loop_points_reward // 2) + (hw.loop_points_reward * 0.5 * ratio)))
        student.loop_points += award
        _refresh_badges(student)
        db.add(Notification(
            school_id=school_id,
            user_id=student.user_id,
            title=f"Task Graded: {hw.title}",
            body=f"Score: {payload.marks_obtained}/{hw.max_marks} • Earned +{award} Loop Points!",
            category="grade",
            link_url="/tasks",
        ))
    db.commit()
    if student:
        await ws_manager.send_to_user(school_id, student.user_id, {"type": "notification", "title": "Task Graded"})
    return {"status": sub.status, "marks_obtained": sub.marks_obtained}


@router.get("/leaderboard")
def loop_points_leaderboard(
    class_id: Optional[str] = None,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Student).filter(Student.school_id == school_id)
    if class_id:
        q = q.filter(Student.class_id == class_id)
    top = q.order_by(Student.loop_points.desc()).limit(20).all()
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}
    classes = {c.id: f"{c.name} {c.section}" for c in db.query(SchoolClass).filter(SchoolClass.school_id == school_id).all()}
    return [
        {
            "rank": idx + 1,
            "student_id": s.id,
            "full_name": users.get(s.user_id, s.admission_number),
            "class_name": classes.get(s.class_id, "Unassigned"),
            "loop_points": s.loop_points,
            "badges": s.badges_json or [],
        }
        for idx, s in enumerate(top)
    ]
