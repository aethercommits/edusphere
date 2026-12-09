from datetime import date, datetime, timezone
from typing import Optional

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
from app.models.academic import Student
from app.models.core import User
from app.models.operations import (
    AdmissionInquiry,
    LibraryBook,
    LibraryIssue,
    TransportAssignment,
    TransportRoute,
    VisitorLog,
)

router = APIRouter(prefix="/campus", tags=["Library, Transport & Front Desk"])


class BookIn(BaseModel):
    isbn: str = ""
    title: str
    author: str
    category: str = "General"
    total_copies: int = 1
    shelf_location: str = ""


class IssueBookIn(BaseModel):
    book_id: str
    borrower_user_id: str
    due_date: date


class RouteIn(BaseModel):
    route_name: str
    vehicle_number: str
    driver_name: str
    driver_phone: str
    stops_summary: str = ""
    capacity: int = 40


class AssignTransportIn(BaseModel):
    route_id: str
    student_id: str
    pickup_stop: str
    pickup_time: str = "07:30"


class VisitorIn(BaseModel):
    visitor_name: str
    phone: str
    purpose: str
    person_to_meet: str = ""
    badge_number: str = ""


class InquiryIn(BaseModel):
    student_name: str
    parent_name: str
    email: str = ""
    phone: str
    target_grade: str
    notes: str = ""


class InquiryStatusIn(BaseModel):
    status: str


# --- Library ---
@router.get("/library/books")
def list_books(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(LibraryBook).filter(LibraryBook.school_id == school_id).order_by(LibraryBook.title.asc()).all()


@router.post("/library/books", status_code=201)
def add_book(
    payload: BookIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "librarian")),
    db: Session = Depends(get_db),
):
    book = LibraryBook(school_id=school_id, available_copies=payload.total_copies, **payload.model_dump())
    db.add(book)
    db.commit()
    db.refresh(book)
    return book


@router.get("/library/issues")
def list_library_issues(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(LibraryIssue).filter(LibraryIssue.school_id == school_id)
    if current_user.role in ("student", "teacher"):
        q = q.filter(LibraryIssue.borrower_user_id == current_user.id)
    issues = q.order_by(LibraryIssue.issued_at.desc()).all()
    books = {b.id: b.title for b in db.query(LibraryBook).filter(LibraryBook.school_id == school_id).all()}
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}
    return [
        {
            "id": i.id,
            "book_id": i.book_id,
            "book_title": books.get(i.book_id, ""),
            "borrower_name": users.get(i.borrower_user_id, ""),
            "issued_at": i.issued_at.isoformat(),
            "due_date": i.due_date.isoformat(),
            "returned_at": i.returned_at.isoformat() if i.returned_at else None,
            "fine_amount": i.fine_amount,
            "status": i.status,
        }
        for i in issues
    ]


@router.post("/library/issues", status_code=201)
def issue_book(
    payload: IssueBookIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "librarian")),
    db: Session = Depends(get_db),
):
    book = enforce_school_record(db.query(LibraryBook).filter(LibraryBook.id == payload.book_id, LibraryBook.school_id == school_id).first(), school_id, "Book")
    if book.available_copies <= 0:
        raise HTTPException(status_code=400, detail="No copies available")
    enforce_school_record(db.query(User).filter(User.id == payload.borrower_user_id, User.school_id == school_id).first(), school_id, "Borrower")
    book.available_copies -= 1
    issue = LibraryIssue(
        school_id=school_id,
        book_id=book.id,
        borrower_user_id=payload.borrower_user_id,
        issued_at=date.today(),
        due_date=payload.due_date,
        status="issued",
    )
    db.add(issue)
    db.commit()
    db.refresh(issue)
    return issue


@router.post("/library/issues/{issue_id}/return")
def return_book(
    issue_id: str,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "librarian")),
    db: Session = Depends(get_db),
):
    issue = enforce_school_record(db.query(LibraryIssue).filter(LibraryIssue.id == issue_id, LibraryIssue.school_id == school_id).first(), school_id, "Library issue")
    if issue.status == "returned":
        raise HTTPException(status_code=400, detail="Book already returned")
    today = date.today()
    issue.returned_at = today
    issue.status = "returned"
    if today > issue.due_date:
        issue.fine_amount = float((today - issue.due_date).days * 1.0)
    book = db.query(LibraryBook).filter(LibraryBook.id == issue.book_id, LibraryBook.school_id == school_id).first()
    if book:
        book.available_copies = min(book.total_copies, book.available_copies + 1)
    db.commit()
    return {"status": "returned", "fine_amount": issue.fine_amount}


# --- Transport ---
@router.get("/transport/routes")
def list_routes(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    routes = db.query(TransportRoute).filter(TransportRoute.school_id == school_id).all()
    assigns = db.query(TransportAssignment).filter(TransportAssignment.school_id == school_id).all()
    counts = {}
    for a in assigns:
        counts[a.route_id] = counts.get(a.route_id, 0) + 1
    return [
        {
            "id": r.id,
            "route_name": r.route_name,
            "vehicle_number": r.vehicle_number,
            "driver_name": r.driver_name,
            "driver_phone": r.driver_phone,
            "stops_summary": r.stops_summary,
            "capacity": r.capacity,
            "assigned_students": counts.get(r.id, 0),
            "status": r.status,
        }
        for r in routes
    ]


@router.post("/transport/routes", status_code=201)
def create_route(
    payload: RouteIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "transport_manager")),
    db: Session = Depends(get_db),
):
    route = TransportRoute(school_id=school_id, **payload.model_dump())
    db.add(route)
    db.commit()
    db.refresh(route)
    return route


@router.get("/transport/assignments")
def list_transport_assignments(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = db.query(TransportAssignment).filter(TransportAssignment.school_id == school_id).all()
    routes = {r.id: r for r in db.query(TransportRoute).filter(TransportRoute.school_id == school_id).all()}
    students = {s.id: s for s in db.query(Student).filter(Student.school_id == school_id).all()}
    users = {u.id: u.full_name for u in db.query(User).filter(User.school_id == school_id).all()}
    return [
        {
            "id": a.id,
            "route_name": routes[a.route_id].route_name if a.route_id in routes else "",
            "vehicle_number": routes[a.route_id].vehicle_number if a.route_id in routes else "",
            "student_id": a.student_id,
            "student_name": users.get(students[a.student_id].user_id, "") if a.student_id in students else "",
            "pickup_stop": a.pickup_stop,
            "pickup_time": a.pickup_time,
        }
        for a in items
    ]


@router.post("/transport/assignments", status_code=201)
def assign_transport(
    payload: AssignTransportIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "transport_manager")),
    db: Session = Depends(get_db),
):
    enforce_school_record(db.query(TransportRoute).filter(TransportRoute.id == payload.route_id, TransportRoute.school_id == school_id).first(), school_id, "Route")
    enforce_school_record(db.query(Student).filter(Student.id == payload.student_id, Student.school_id == school_id).first(), school_id, "Student")
    item = TransportAssignment(school_id=school_id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


# --- Reception / Front Desk ---
@router.get("/reception/visitors")
def list_visitors(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "receptionist")),
    db: Session = Depends(get_db),
):
    return db.query(VisitorLog).filter(VisitorLog.school_id == school_id).order_by(VisitorLog.check_in_at.desc()).limit(100).all()


@router.post("/reception/visitors", status_code=201)
def check_in_visitor(
    payload: VisitorIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "receptionist")),
    db: Session = Depends(get_db),
):
    v = VisitorLog(school_id=school_id, logged_by_user_id=current_user.id, **payload.model_dump())
    db.add(v)
    db.commit()
    db.refresh(v)
    return v


@router.post("/reception/visitors/{visitor_id}/checkout")
def check_out_visitor(
    visitor_id: str,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "receptionist")),
    db: Session = Depends(get_db),
):
    v = enforce_school_record(db.query(VisitorLog).filter(VisitorLog.id == visitor_id, VisitorLog.school_id == school_id).first(), school_id, "Visitor log")
    v.check_out_at = datetime.now(timezone.utc)
    db.commit()
    return {"checked_out": True}


@router.get("/reception/inquiries")
def list_inquiries(
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "receptionist")),
    db: Session = Depends(get_db),
):
    return db.query(AdmissionInquiry).filter(AdmissionInquiry.school_id == school_id).order_by(AdmissionInquiry.created_at.desc()).all()


@router.post("/reception/inquiries", status_code=201)
def create_inquiry(
    payload: InquiryIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "receptionist")),
    db: Session = Depends(get_db),
):
    inq = AdmissionInquiry(school_id=school_id, **payload.model_dump())
    db.add(inq)
    db.commit()
    db.refresh(inq)
    return inq


@router.put("/reception/inquiries/{inquiry_id}/status")
def update_inquiry_status(
    inquiry_id: str,
    payload: InquiryStatusIn,
    school_id: str = Depends(get_tenant_school_id),
    current_user: User = Depends(require_roles(*SCHOOL_ADMIN_ROLES, "receptionist")),
    db: Session = Depends(get_db),
):
    inq = enforce_school_record(db.query(AdmissionInquiry).filter(AdmissionInquiry.id == inquiry_id, AdmissionInquiry.school_id == school_id).first(), school_id, "Inquiry")
    inq.status = payload.status
    db.commit()
    return inq
