import logging
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.academic import (
    Attendance,
    Exam,
    Homework,
    HomeworkSubmission,
    Mark,
    ParentProfile,
    ParentStudentLink,
    SchoolClass,
    Student,
    Subject,
)
from app.models.core import School, User
from app.models.operations import FeeRecord, Notice

logger = logging.getLogger("educorner.ai")
settings = get_settings()


def compute_attendance_risks(db: Session, school_id: str) -> List[Dict[str, Any]]:
    """Predict attendance risk per student using 30-day absence rate & consecutive absences."""
    students = db.query(Student).filter(Student.school_id == school_id).all()
    if not students:
        return []

    cutoff = date.today() - timedelta(days=45)
    records = (
        db.query(Attendance)
        .filter(Attendance.school_id == school_id, Attendance.date >= cutoff)
        .order_by(Attendance.date.desc())
        .all()
    )

    by_student: Dict[str, List[Attendance]] = defaultdict(list)
    for rec in records:
        by_student[rec.student_id].append(rec)

    users = {u.id: u for u in db.query(User).filter(User.school_id == school_id).all()}
    classes = {c.id: c for c in db.query(SchoolClass).filter(SchoolClass.school_id == school_id).all()}

    risks = []
    for st in students:
        recs = by_student.get(st.id, [])
        if not recs:
            continue
        total = len(recs)
        present_like = sum(1 for r in recs if r.status in ("present", "late"))
        absences = sum(1 for r in recs if r.status == "absent")
        rate = round((present_like / total) * 100, 1)

        # Consecutive absences from most recent
        consecutive_absent = 0
        for r in recs:
            if r.status == "absent":
                consecutive_absent += 1
            else:
                break

        # Recent 14 days vs prior trend
        recent_cutoff = date.today() - timedelta(days=14)
        recent = [r for r in recs if r.date >= recent_cutoff]
        recent_rate = (
            round((sum(1 for r in recent if r.status in ("present", "late")) / len(recent)) * 100, 1)
            if recent
            else rate
        )

        risk_score = 0
        if rate < 75:
            risk_score += int((75 - rate) * 1.8) + 25
        elif rate < 85:
            risk_score += int((85 - rate) * 1.5)
        risk_score += consecutive_absent * 15
        if recent_rate + 8 < rate:
            risk_score += 15
        risk_score = min(100, max(0, risk_score))

        if risk_score >= 25 or rate < 85:
            level = "high" if risk_score >= 60 else ("medium" if risk_score >= 35 else "watch")
            u = users.get(st.user_id)
            cls = classes.get(st.class_id) if st.class_id else None
            risks.append({
                "student_id": st.id,
                "student_name": u.full_name if u else st.admission_number,
                "admission_number": st.admission_number,
                "class_name": f"{cls.name} {cls.section}" if cls else "Unassigned",
                "attendance_rate": rate,
                "recent_14d_rate": recent_rate,
                "absences_count": absences,
                "consecutive_absences": consecutive_absent,
                "risk_score": risk_score,
                "risk_level": level,
                "recommendation": (
                    f"Schedule parent counseling & monitor daily check-in ({consecutive_absent} recent consecutive absences)."
                    if consecutive_absent >= 2
                    else f"Attendance at {rate}%. Send automated parent advisory and review morning check-ins."
                ),
            })

    risks.sort(key=lambda x: x["risk_score"], reverse=True)
    return risks


def compute_student_performance(db: Session, school_id: str, student_id: str) -> Dict[str, Any]:
    student = db.query(Student).filter(Student.id == student_id, Student.school_id == school_id).first()
    if not student:
        return {}

    user = db.query(User).filter(User.id == student.user_id).first()
    cls = db.query(SchoolClass).filter(SchoolClass.id == student.class_id).first() if student.class_id else None

    marks = db.query(Mark).filter(Mark.school_id == school_id, Mark.student_id == student_id).all()
    exams = {e.id: e for e in db.query(Exam).filter(Exam.school_id == school_id).all()}
    subjects = {s.id: s for s in db.query(Subject).filter(Subject.school_id == school_id).all()}

    subject_scores: Dict[str, List[float]] = defaultdict(list)
    exam_history = []
    for m in marks:
        ex = exams.get(m.exam_id)
        if not ex or ex.max_marks <= 0:
            continue
        pct = round((m.marks_obtained / ex.max_marks) * 100, 1)
        subj_name = subjects[ex.subject_id].name if ex.subject_id and ex.subject_id in subjects else "General"
        subject_scores[subj_name].append(pct)
        exam_history.append({
            "exam_title": ex.title,
            "subject": subj_name,
            "exam_date": ex.exam_date.isoformat(),
            "marks_obtained": m.marks_obtained,
            "max_marks": ex.max_marks,
            "percentage": pct,
            "grade": m.grade,
        })

    subject_averages = [
        {"subject": subj, "average_pct": round(sum(vals) / len(vals), 1), "assessments": len(vals)}
        for subj, vals in subject_scores.items()
    ]
    subject_averages.sort(key=lambda s: s["average_pct"], reverse=True)

    overall_avg = round(
        sum(item["average_pct"] for item in subject_averages) / len(subject_averages), 1
    ) if subject_averages else None

    # Homework completion
    class_homeworks = (
        db.query(Homework)
        .filter(Homework.school_id == school_id, Homework.class_id == student.class_id)
        .all()
        if student.class_id
        else []
    )
    submissions = (
        db.query(HomeworkSubmission)
        .filter(HomeworkSubmission.school_id == school_id, HomeworkSubmission.student_id == student.id)
        .all()
    )
    hw_completion_rate = (
        round((len(submissions) / len(class_homeworks)) * 100, 1) if class_homeworks else 100.0
    )

    # Attendance summary
    att = db.query(Attendance).filter(Attendance.school_id == school_id, Attendance.student_id == student.id).all()
    att_rate = (
        round((sum(1 for a in att if a.status in ("present", "late")) / len(att)) * 100, 1) if att else 100.0
    )

    strengths = [s["subject"] for s in subject_averages if s["average_pct"] >= 75]
    focus_areas = [s["subject"] for s in subject_averages if s["average_pct"] < 65]

    recommendations = []
    for subj in focus_areas:
        recommendations.append(
            f"Prioritize guided practice in {subj}: complete pending study materials and target +10% in next assessment."
        )
    if hw_completion_rate < 80:
        recommendations.append(
            f"Homework submission rate is {hw_completion_rate}%. Completing tasks on time boosts mastery and earns Loop Points."
        )
    if att_rate < 85:
        recommendations.append(
            f"Attendance is {att_rate}%. Improving daily attendance will reduce missed classroom explanations."
        )
    if not recommendations:
        recommendations.append("Consistent performance across subjects. Explore enrichment resources to stay ahead.")

    summary_text = (
        f"{user.full_name if user else 'Student'} ({cls.name + ' ' + cls.section if cls else 'Class N/A'}) "
        f"maintains {att_rate}% attendance and {hw_completion_rate}% task completion with {student.loop_points} Loop Points."
    )
    if overall_avg is not None:
        summary_text += f" Overall exam average is {overall_avg}%."
    if strengths:
        summary_text += f" Key strengths: {', '.join(strengths[:3])}."
    if focus_areas:
        summary_text += f" Focus areas: {', '.join(focus_areas[:3])}."

    return {
        "student_id": student.id,
        "student_name": user.full_name if user else student.admission_number,
        "class_name": f"{cls.name} {cls.section}" if cls else "Unassigned",
        "loop_points": student.loop_points,
        "overall_average": overall_avg,
        "attendance_rate": att_rate,
        "homework_completion_rate": hw_completion_rate,
        "subject_breakdown": subject_averages,
        "strengths": strengths,
        "focus_areas": focus_areas,
        "recommendations": recommendations,
        "progress_summary": summary_text,
        "exam_history": exam_history[-10:],
    }


def generate_school_insights(db: Session, school_id: str) -> Dict[str, Any]:
    school = db.query(School).filter(School.id == school_id).first()
    students = db.query(Student).filter(Student.school_id == school_id).all()
    attendance_risks = compute_attendance_risks(db, school_id)

    # Attendance overall last 30 days
    cutoff = date.today() - timedelta(days=30)
    att_recs = db.query(Attendance).filter(Attendance.school_id == school_id, Attendance.date >= cutoff).all()
    att_rate = round((sum(1 for a in att_recs if a.status in ("present", "late")) / len(att_recs)) * 100, 1) if att_recs else 100.0

    # Homework submission health
    hw_total = db.query(Homework).filter(Homework.school_id == school_id).count()
    sub_total = db.query(HomeworkSubmission).filter(HomeworkSubmission.school_id == school_id).count()

    # Fee health
    fees = db.query(FeeRecord).filter(FeeRecord.school_id == school_id).all()
    total_billed = sum(f.amount for f in fees)
    total_collected = sum(f.paid_amount for f in fees)
    collection_rate = round((total_collected / total_billed) * 100, 1) if total_billed > 0 else 100.0
    overdue_count = sum(1 for f in fees if f.status != "paid" and f.due_date < date.today())

    # Exam performance distribution
    marks = db.query(Mark).filter(Mark.school_id == school_id).all()
    exams = {e.id: e for e in db.query(Exam).filter(Exam.school_id == school_id).all()}
    pcts = []
    for m in marks:
        ex = exams.get(m.exam_id)
        if ex and ex.max_marks > 0:
            pcts.append((m.marks_obtained / ex.max_marks) * 100)
    avg_exam_pct = round(sum(pcts) / len(pcts), 1) if pcts else None

    insights = []
    high_risks = [r for r in attendance_risks if r["risk_level"] == "high"]
    if high_risks:
        insights.append({
            "type": "attendance_risk",
            "severity": "high",
            "title": f"{len(high_risks)} student(s) flagged at high attendance risk",
            "detail": f"Lowest attendance: {high_risks[0]['student_name']} ({high_risks[0]['attendance_rate']}%). Immediate parent outreach recommended.",
        })
    else:
        insights.append({
            "type": "attendance_health",
            "severity": "positive",
            "title": f"Healthy 30-day campus attendance at {att_rate}%",
            "detail": "No students currently meet critical absence thresholds.",
        })

    if overdue_count > 0:
        insights.append({
            "type": "fee_velocity",
            "severity": "medium",
            "title": f"{overdue_count} overdue fee invoice(s) pending follow-up",
            "detail": f"Collection rate stands at {collection_rate}%. Send automated reminders from Fees & Billing.",
        })
    elif total_billed > 0:
        insights.append({
            "type": "fee_velocity",
            "severity": "positive",
            "title": f"Strong fee collection rate ({collection_rate}%)",
            "detail": f"Collected {total_collected:,.2f} out of {total_billed:,.2f} billed.",
        })

    if avg_exam_pct is not None:
        insights.append({
            "type": "academic_performance",
            "severity": "positive" if avg_exam_pct >= 70 else "medium",
            "title": f"School-wide exam score average: {avg_exam_pct}%",
            "detail": f"Computed across {len(pcts)} graded exam records and {hw_total} published tasks ({sub_total} submissions).",
        })

    return {
        "school_name": school.name if school else "",
        "total_students": len(students),
        "attendance_rate_30d": att_rate,
        "average_exam_score": avg_exam_pct,
        "fee_collection_rate": collection_rate,
        "attendance_risks": attendance_risks[:15],
        "insights": insights,
    }


async def answer_school_chatbot(
    db: Session,
    user: User,
    question: str,
) -> Dict[str, Any]:
    """Answer user FAQs grounded strictly in the user's school_id & role permissions."""
    q = question.strip().lower()
    school_id = user.school_id
    if not school_id:
        return {"answer": "Platform Super Admin can manage schools, plans, and analytics from the left sidebar.", "sources": []}

    school = db.query(School).filter(School.id == school_id).first()
    context_facts: List[str] = []

    # Resolve target student(s) for student or parent
    target_students: List[Student] = []
    if user.role == "student":
        st = db.query(Student).filter(Student.school_id == school_id, Student.user_id == user.id).first()
        if st:
            target_students = [st]
    elif user.role == "parent":
        parent = db.query(ParentProfile).filter(ParentProfile.school_id == school_id, ParentProfile.user_id == user.id).first()
        if parent:
            links = db.query(ParentStudentLink).filter(ParentStudentLink.school_id == school_id, ParentStudentLink.parent_id == parent.id).all()
            sids = [l.student_id for l in links]
            if sids:
                target_students = db.query(Student).filter(Student.school_id == school_id, Student.id.in_(sids)).all()

    # Gather real school facts
    notices = (
        db.query(Notice)
        .filter(Notice.school_id == school_id)
        .order_by(Notice.created_at.desc())
        .limit(5)
        .all()
    )
    upcoming_exams = (
        db.query(Exam)
        .filter(Exam.school_id == school_id, Exam.exam_date >= date.today())
        .order_by(Exam.exam_date.asc())
        .limit(5)
        .all()
    )

    # Direct grounded answers for specific intents
    if any(k in q for k in ("homework", "task", "assignment", "due")):
        if target_students:
            class_ids = [s.class_id for s in target_students if s.class_id]
            hws = (
                db.query(Homework)
                .filter(Homework.school_id == school_id, Homework.class_id.in_(class_ids))
                .order_by(Homework.due_date.asc())
                .limit(5)
                .all()
                if class_ids
                else []
            )
            if hws:
                lines = [f"- {h.title} (due {h.due_date.strftime('%Y-%m-%d %H:%M')}, +{h.loop_points_reward} Loop Points)" for h in hws]
                return {"answer": "Here are the upcoming tasks for your class:\n" + "\n".join(lines), "sources": ["My Tasks"]}
            return {"answer": "You have no pending homework tasks right now.", "sources": ["My Tasks"]}

    if any(k in q for k in ("attendance", "absent", "present")):
        if target_students:
            parts = []
            for st in target_students:
                att = db.query(Attendance).filter(Attendance.school_id == school_id, Attendance.student_id == st.id).all()
                rate = round((sum(1 for a in att if a.status in ("present", "late")) / len(att)) * 100, 1) if att else 100.0
                parts.append(f"Attendance rate: {rate}% across {len(att)} recorded session(s).")
            return {"answer": " ".join(parts), "sources": ["Attendance"]}
        else:
            ins = generate_school_insights(db, school_id)
            return {
                "answer": f"30-day school attendance rate is {ins['attendance_rate_30d']}%. {len(ins['attendance_risks'])} student(s) currently require attendance follow-up.",
                "sources": ["AI Attendance Insights"],
            }

    if any(k in q for k in ("fee", "payment", "invoice", "pay", "dues")):
        if target_students:
            sids = [s.id for s in target_students]
            fees = db.query(FeeRecord).filter(FeeRecord.school_id == school_id, FeeRecord.student_id.in_(sids)).all()
            pending = [f for f in fees if f.status != "paid"]
            bal = sum(f.amount - f.paid_amount for f in pending)
            if pending:
                return {
                    "answer": f"You have {len(pending)} unpaid fee item(s) totaling {bal:,.2f}. You can pay online under the Fees & Payments section.",
                    "sources": ["Fees & Payments"],
                }
            return {"answer": "All assigned fee invoices are paid in full.", "sources": ["Fees & Payments"]}

    if any(k in q for k in ("exam", "test", "schedule", "marks", "grade")):
        if upcoming_exams:
            lines = [f"- {e.title} on {e.exam_date.isoformat()} ({e.start_time}-{e.end_time})" for e in upcoming_exams]
            return {"answer": "Upcoming scheduled exams:\n" + "\n".join(lines), "sources": ["Exams & Marks"]}
        return {"answer": "No upcoming exams are scheduled yet.", "sources": ["Exams & Marks"]}

    if any(k in q for k in ("notice", "circular", "announcement", "news", "alert")):
        if notices:
            lines = [f"- [{n.priority.upper()}] {n.title}: {n.content[:120]}" for n in notices[:3]]
            return {"answer": "Latest school circulars:\n" + "\n".join(lines), "sources": ["Circulars"]}
        return {"answer": "No circulars have been posted yet.", "sources": ["Circulars"]}

    if any(k in q for k in ("loop point", "points", "badge", "reward")):
        if target_students:
            st = target_students[0]
            return {
                "answer": f"Current Loop Points balance: {st.loop_points} pts. You earn Loop Points automatically when you submit homework and score well in graded tasks!",
                "sources": ["Loop Points"],
            }

    # Build grounded summary context for optional external LLM or smart fallback
    context_facts.append(f"School: {school.name if school else ''} ({school.school_code if school else ''})")
    context_facts.append(f"User role: {user.role}, name: {user.full_name}")
    context_facts.append(f"Recent notices count: {len(notices)}, upcoming exams: {len(upcoming_exams)}")

    if settings.OPENAI_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json={
                        "model": "gpt-4o-mini",
                        "messages": [
                            {"role": "system", "content": f"You are EduCorner Assistant for {school.name if school else 'the school'}. Only answer using these facts: {'; '.join(context_facts)}"},
                            {"role": "user", "content": question},
                        ],
                        "max_tokens": 220,
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return {"answer": data["choices"][0]["message"]["content"], "sources": ["EduCorner AI"]}
        except Exception as exc:
            logger.debug("External OpenAI fallback skipped: %s", exc)

    return {
        "answer": (
            f"I can help with {school.name if school else 'your school'}'s Tasks/Homework, Attendance, "
            "Exams & Marks, Fee Balance, Circulars, and Loop Points. Try asking: "
            "'What homework is due?', 'What is my attendance?', 'Show upcoming exams', or 'What are my pending fees?'"
        ),
        "sources": ["EduCorner Assistant"],
    }
