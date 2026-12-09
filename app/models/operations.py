from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)

from app.core.database import Base
from app.models.core import new_uuid, utcnow


class Notice(Base):
    __tablename__ = "notices"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(220), nullable=False)
    content = Column(Text, nullable=False)
    priority = Column(String(20), nullable=False, default="normal")  # normal, important, emergency
    target_role = Column(String(30), nullable=False, default="all")  # all, student, parent, teacher, staff
    target_class_id = Column(String(36), ForeignKey("classes.id", ondelete="SET NULL"), nullable=True)
    is_pinned = Column(Boolean, nullable=False, default=False)
    send_email = Column(Boolean, nullable=False, default=False)
    send_sms = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class FeeRecord(Base):
    __tablename__ = "fees"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    class_id = Column(String(36), ForeignKey("classes.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(200), nullable=False)
    category = Column(String(40), nullable=False, default="tuition")
    amount = Column(Float, nullable=False)
    paid_amount = Column(Float, nullable=False, default=0.0)
    due_date = Column(Date, nullable=False, index=True)
    status = Column(String(20), nullable=False, default="pending")  # pending, partial, paid, overdue
    academic_year = Column(String(30), nullable=False, default="2026-2027")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Payment(Base):
    __tablename__ = "payments"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    fee_id = Column(String(36), ForeignKey("fees.id", ondelete="SET NULL"), nullable=True, index=True)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="SET NULL"), nullable=True)
    payment_scope = Column(String(30), nullable=False, default="school_fee")  # school_fee, saas_subscription
    amount = Column(Float, nullable=False)
    currency = Column(String(10), nullable=False, default="USD")
    gateway = Column(String(30), nullable=False, default="stripe")  # stripe, razorpay, manual
    gateway_payment_id = Column(String(150), default="")
    gateway_order_id = Column(String(150), default="")
    payment_method = Column(String(50), default="card")
    receipt_number = Column(String(80), unique=True, nullable=False)
    status = Column(String(30), nullable=False, default="succeeded")
    paid_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    paid_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Message(Base):
    __tablename__ = "messages"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    recipient_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject = Column(String(200), default="")
    body = Column(Text, nullable=False)
    is_read = Column(Boolean, nullable=False, default=False)
    read_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    body = Column(Text, nullable=False)
    category = Column(String(40), nullable=False, default="general")
    link_url = Column(String(255), default="")
    is_read = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class LibraryBook(Base):
    __tablename__ = "library_books"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    isbn = Column(String(40), default="")
    title = Column(String(220), nullable=False)
    author = Column(String(150), nullable=False)
    category = Column(String(80), default="General")
    total_copies = Column(Integer, nullable=False, default=1)
    available_copies = Column(Integer, nullable=False, default=1)
    shelf_location = Column(String(60), default="")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class LibraryIssue(Base):
    __tablename__ = "library_issues"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    book_id = Column(String(36), ForeignKey("library_books.id", ondelete="CASCADE"), nullable=False, index=True)
    borrower_user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    issued_at = Column(Date, nullable=False)
    due_date = Column(Date, nullable=False)
    returned_at = Column(Date, nullable=True)
    fine_amount = Column(Float, nullable=False, default=0.0)
    status = Column(String(20), nullable=False, default="issued")  # issued, returned, overdue


class TransportRoute(Base):
    __tablename__ = "transport_routes"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    route_name = Column(String(150), nullable=False)
    vehicle_number = Column(String(50), nullable=False)
    driver_name = Column(String(150), nullable=False)
    driver_phone = Column(String(40), nullable=False)
    stops_summary = Column(Text, default="")
    capacity = Column(Integer, nullable=False, default=40)
    status = Column(String(30), nullable=False, default="active")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class TransportAssignment(Base):
    __tablename__ = "transport_assignments"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    route_id = Column(String(36), ForeignKey("transport_routes.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    pickup_stop = Column(String(150), nullable=False)
    pickup_time = Column(String(20), default="07:30")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class VisitorLog(Base):
    __tablename__ = "visitor_logs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    visitor_name = Column(String(150), nullable=False)
    phone = Column(String(40), nullable=False)
    purpose = Column(String(200), nullable=False)
    person_to_meet = Column(String(150), default="")
    badge_number = Column(String(40), default="")
    check_in_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    check_out_at = Column(DateTime(timezone=True), nullable=True)
    logged_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class AdmissionInquiry(Base):
    __tablename__ = "admission_inquiries"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    student_name = Column(String(150), nullable=False)
    parent_name = Column(String(150), nullable=False)
    email = Column(String(200), default="")
    phone = Column(String(40), nullable=False)
    target_grade = Column(String(50), nullable=False)
    notes = Column(Text, default="")
    status = Column(String(30), nullable=False, default="new")  # new, contacted, scheduled, admitted, closed
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
