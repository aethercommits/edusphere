from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenant import (
    SCHOOL_ADMIN_ROLES,
    get_current_user,
    get_tenant_school_id,
    require_plan_feature,
    require_roles,
)
from app.models.academic import ParentProfile, ParentStudentLink, Student
from app.models.core import User
from app.services.ai_engine import (
    answer_school_chatbot,
    compute_student_performance,
    generate_school_insights,
)

router = APIRouter(prefix="/ai", tags=["AI Analytics & Assistant"])


class ChatbotIn(BaseModel):
    question: str = Field(min_length=1, max_length=600)


@router.get("/insights")
def school_ai_insights(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "teacher", "accountant")),
    db: Session = Depends(get_db),
):
    require_plan_feature(db, school_id, "ai_enabled", "AI Insights")
    return generate_school_insights(db, school_id)


@router.get("/student-analysis/{student_id}")
def student_ai_analysis(
    student_id: str,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_plan_feature(db, school_id, "ai_enabled", "AI Student Analysis")
    if current_user.role == "student":
        own = db.query(Student).filter(Student.school_id == school_id, Student.user_id == current_user.id).first()
        if not own or own.id != student_id:
            raise HTTPException(status_code=403, detail="Unauthorized student analysis access")
    elif current_user.role == "parent":
        parent = db.query(ParentProfile).filter(ParentProfile.school_id == school_id, ParentProfile.user_id == current_user.id).first()
        link = db.query(ParentStudentLink).filter(
            ParentStudentLink.school_id == school_id,
            ParentStudentLink.parent_id == (parent.id if parent else ""),
            ParentStudentLink.student_id == student_id,
        ).first()
        if not link:
            raise HTTPException(status_code=403, detail="Unauthorized student analysis access")

    data = compute_student_performance(db, school_id, student_id)
    if not data:
        raise HTTPException(status_code=404, detail="Student not found")
    return data


@router.post("/chatbot")
async def school_chatbot(
    payload: ChatbotIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.school_id:
        require_plan_feature(db, current_user.school_id, "ai_enabled", "AI Chatbot")
    return await answer_school_chatbot(db, current_user, payload.question)
