from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.core.security import decode_token
from app.core.tenant import (
    SCHOOL_ADMIN_ROLES,
    enforce_school_record,
    get_current_user,
    get_tenant_school_id,
    require_roles,
)
from app.models.academic import SchoolClass, Student
from app.models.core import User
from app.models.operations import Message, Notification, Notice
from app.services.ws_manager import ws_manager
from app.tasks.notifications import dispatch_email_async

router = APIRouter(prefix="/communication", tags=["Communication, Notices & WebSockets"])


class NoticeIn(BaseModel):
    title: str = Field(min_length=2, max_length=220)
    content: str = Field(min_length=2)
    priority: str = "normal"  # normal, important, emergency
    target_role: str = "all"
    target_class_id: Optional[str] = None
    is_pinned: bool = False
    send_email: bool = False
    send_sms: bool = False


class SendMessageIn(BaseModel):
    recipient_id: str
    subject: str = ""
    body: str = Field(min_length=1)


@router.get("/notices")
def list_notices(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Notice).filter(Notice.school_id == school_id)
    notices = q.order_by(Notice.is_pinned.desc(), Notice.created_at.desc()).all()
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}

    student_class_id = None
    if current_user.role == "student":
        st = db.query(Student).filter(Student.school_id == school_id, Student.user_id == current_user.id).first()
        student_class_id = st.class_id if st else None

    result = []
    for n in notices:
        if current_user.role not in SCHOOL_ADMIN_ROLES and current_user.role != "teacher":
            if n.target_role != "all" and n.target_role != current_user.role:
                continue
            if n.target_class_id and student_class_id and n.target_class_id != student_class_id:
                continue
        result.append({
            "id": n.id,
            "title": n.title,
            "content": n.content,
            "priority": n.priority,
            "target_role": n.target_role,
            "target_class_id": n.target_class_id,
            "is_pinned": n.is_pinned,
            "author_name": users.get(n.author_id, "Administration"),
            "created_at": n.created_at.isoformat(),
        })
    return result


@router.post("/notices", status_code=201)
async def create_notice(
    payload: NoticeIn,
    background_tasks: BackgroundTasks,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "teacher", "receptionist")),
    db: Session = Depends(get_db),
):
    if payload.priority not in ("normal", "important", "emergency"):
        raise HTTPException(status_code=400, detail="Invalid notice priority")
    if payload.target_class_id:
        enforce_school_record(
            db.query(SchoolClass).filter(SchoolClass.id == payload.target_class_id, SchoolClass.school_id == school_id).first(),
            school_id,
            "Class",
        )

    notice = Notice(
        school_id=school_id,
        author_id=current_user.id,
        **payload.model_dump(),
    )
    db.add(notice)
    db.flush()

    # Create in-app notifications for matching school users
    q = db.query(User).filter(User.school_id == school_id, User.is_active == True)
    if payload.target_role != "all":
        q = q.filter(User.role == payload.target_role)
    recipients = q.all()

    email_targets = []
    for u in recipients:
        if u.id == current_user.id:
            continue
        db.add(Notification(
            school_id=school_id,
            user_id=u.id,
            title=f"[{payload.priority.upper()}] {payload.title}",
            body=payload.content[:200],
            category="notice" if payload.priority != "emergency" else "emergency",
            link_url="/notices",
        ))
        if payload.send_email:
            email_targets.append(u.personal_email or u.email)

    db.commit()

    await ws_manager.broadcast_school(school_id, {
        "type": "notice",
        "priority": payload.priority,
        "title": payload.title,
        "body": payload.content[:140],
    })

    if payload.send_email and email_targets:
        background_tasks.add_task(
            dispatch_email_async,
            email_targets,
            f"[{payload.priority.upper()}] {payload.title}",
            f"<h3>{payload.title}</h3><p>{payload.content}</p>",
        )

    db.refresh(notice)
    return notice


@router.get("/contacts")
def list_messaging_contacts(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    users = (
        db.query(User)
        .filter(User.school_id == school_id, User.is_active == True, User.id != current_user.id)
        .order_by(User.full_name.asc())
        .all()
    )
    return [
        {
            "id": u.id,
            "full_name": u.full_name,
            "role": u.role,
            "email": u.email,
        }
        for u in users
    ]


@router.get("/messages")
def list_conversations(
    peer_id: Optional[str] = None,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Message).filter(
        Message.school_id == school_id,
        (Message.sender_id == current_user.id) | (Message.recipient_id == current_user.id),
    )
    if peer_id:
        q = q.filter(
            ((Message.sender_id == current_user.id) & (Message.recipient_id == peer_id))
            | ((Message.sender_id == peer_id) & (Message.recipient_id == current_user.id))
        )
    msgs = q.order_by(Message.created_at.asc()).limit(200).all()

    # Mark incoming messages as read when fetching thread
    if peer_id:
        for m in msgs:
            if m.recipient_id == current_user.id and not m.is_read:
                m.is_read = True
                m.read_at = datetime.now(timezone.utc)
        db.commit()

    users = {u.id: u for u in db.query(User).filter(User.school_id == school_id).all()}
    return [
        {
            "id": m.id,
            "sender_id": m.sender_id,
            "sender_name": users[m.sender_id].full_name if m.sender_id in users else "",
            "sender_role": users[m.sender_id].role if m.sender_id in users else "",
            "recipient_id": m.recipient_id,
            "recipient_name": users[m.recipient_id].full_name if m.recipient_id in users else "",
            "subject": m.subject,
            "body": m.body,
            "is_read": m.is_read,
            "created_at": m.created_at.isoformat(),
        }
        for m in msgs
    ]


@router.post("/messages", status_code=201)
async def send_message(
    payload: SendMessageIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recipient = db.query(User).filter(User.id == payload.recipient_id, User.school_id == school_id, User.is_active == True).first()
    if not recipient:
        raise HTTPException(status_code=404, detail="Recipient not found in your school")

    msg = Message(
        school_id=school_id,
        sender_id=current_user.id,
        recipient_id=recipient.id,
        subject=payload.subject.strip(),
        body=payload.body.strip(),
    )
    db.add(msg)
    db.add(Notification(
        school_id=school_id,
        user_id=recipient.id,
        title=f"New message from {current_user.full_name}",
        body=payload.body[:120],
        category="message",
        link_url="/messages",
    ))
    db.commit()
    db.refresh(msg)

    await ws_manager.send_to_user(school_id, recipient.id, {
        "type": "message",
        "id": msg.id,
        "sender_id": current_user.id,
        "sender_name": current_user.full_name,
        "body": msg.body,
        "created_at": msg.created_at.isoformat(),
    })

    return {
        "id": msg.id,
        "sender_id": msg.sender_id,
        "recipient_id": msg.recipient_id,
        "body": msg.body,
        "created_at": msg.created_at.isoformat(),
    }


@router.get("/notifications")
def list_notifications(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = (
        db.query(Notification)
        .filter(Notification.school_id == school_id, Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(40)
        .all()
    )
    return [
        {
            "id": n.id,
            "title": n.title,
            "body": n.body,
            "category": n.category,
            "link_url": n.link_url,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in items
    ]


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(
        Notification.school_id == school_id,
        Notification.user_id == current_user.id,
        Notification.is_read == False,
    ).update({"is_read": True})
    db.commit()
    return {"ok": True}


@router.websocket("/ws/{school_id}")
async def tenant_websocket(websocket: WebSocket, school_id: str, token: str = Query(...)):
    try:
        payload = decode_token(token, expected_type="access")
    except Exception:
        await websocket.close(code=4001)
        return

    if payload.get("school_id") != school_id or not payload.get("sub"):
        await websocket.close(code=4003)
        return

    user_id = payload["sub"]
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id, User.school_id == school_id, User.is_active == True).first()
        if not user:
            await websocket.close(code=4003)
            return
    finally:
        db.close()

    await ws_manager.connect(school_id, user_id, websocket)
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect(school_id, user_id, websocket)
