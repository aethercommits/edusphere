from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.core import new_uuid, utcnow


class SchoolClass(Base):
    __tablename__ = "classes"
    __table_args__ = (UniqueConstraint("school_id", "name", "section", "academic_year", name="uq_class_school_name_sec_yr"),)

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(80), nullable=False)
    section = Column(String(30), nullable=False, default="A")
    grade_level = Column(Integer, nullable=False, default=1)
    academic_year = Column(String(30), nullable=False, default="2026-2027")
    class_teacher_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    room_number = Column(String(40), default="")
    capacity = Column(Integer, nullable=False, default=40)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Subject(Base):
    __tablename__ = "subjects"
    __table_args__ = (UniqueConstraint("school_id", "class_id", "code", name="uq_subject_school_class_code"),)

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    class_id = Column(String(36), ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    code = Column(String(40), nullable=False)
    teacher_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    credits = Column(Integer, nullable=False, default=1)
    description = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (UniqueConstraint("school_id", "admission_number", name="uq_student_school_adm"),)

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    class_id = Column(String(36), ForeignKey("classes.id", ondelete="SET NULL"), nullable=True, index=True)
    admission_number = Column(String(60), nullable=False)
    roll_number = Column(String(40), default="")
    date_of_birth = Column(Date, nullable=True)
    gender = Column(String(20), default="")
    blood_group = Column(String(10), default="")
    guardian_name = Column(String(150), default="")
    guardian_phone = Column(String(40), default="")
    address = Column(Text, default="")
    loop_points = Column(Integer, nullable=False, default=0)
    badges_json = Column(JSON, default=list)
    admission_date = Column(Date, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User")
    school_class = relationship("SchoolClass")


class Teacher(Base):
    __tablename__ = "teachers"
    __table_args__ = (UniqueConstraint("school_id", "employee_id", name="uq_teacher_school_emp"),)

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    employee_id = Column(String(60), nullable=False)
    department = Column(String(100), default="General")
    qualification = Column(String(150), default="")
    experience_years = Column(Integer, nullable=False, default=0)
    specialization = Column(String(150), default="")
    joining_date = Column(Date, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User")


class ParentProfile(Base):
    __tablename__ = "parents"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    occupation = Column(String(120), default="")
    relationship_type = Column(String(40), default="Parent")
    address = Column(Text, default="")
    emergency_contact = Column(String(40), default="")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User")


class ParentStudentLink(Base):
    __tablename__ = "parent_student_links"
    __table_args__ = (UniqueConstraint("school_id", "parent_id", "student_id", name="uq_parent_student_school"),)

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    parent_id = Column(String(36), ForeignKey("parents.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    relationship = Column(String(40), default="Parent")


class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("school_id", "student_id", "date", "subject_id", name="uq_attendance_day_subj"),)

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    class_id = Column(String(36), ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = Column(String(36), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True)
    date = Column(Date, nullable=False, index=True)
    status = Column(String(20), nullable=False, default="present")
    remarks = Column(String(255), default="")
    marked_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Homework(Base):
    __tablename__ = "homework"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    class_id = Column(String(36), ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = Column(String(36), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    teacher_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    task_type = Column(String(30), nullable=False, default="homework")
    due_date = Column(DateTime(timezone=True), nullable=False, index=True)
    max_marks = Column(Float, nullable=False, default=100.0)
    loop_points_reward = Column(Integer, nullable=False, default=20)
    attachment_url = Column(String(500), default="")
    status = Column(String(30), nullable=False, default="published")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class HomeworkSubmission(Base):
    __tablename__ = "homework_submissions"
    __table_args__ = (UniqueConstraint("school_id", "homework_id", "student_id", name="uq_hw_submission_student"),)

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    homework_id = Column(String(36), ForeignKey("homework.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    content = Column(Text, default="")
    attachment_url = Column(String(500), default="")
    submitted_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    marks_obtained = Column(Float, nullable=True)
    feedback = Column(Text, default="")
    graded_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    graded_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(30), nullable=False, default="submitted")


class Exam(Base):
    __tablename__ = "exams"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    class_id = Column(String(36), ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = Column(String(36), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(200), nullable=False)
    exam_type = Column(String(40), nullable=False, default="unit_test")
    exam_date = Column(Date, nullable=False, index=True)
    start_time = Column(String(20), default="09:00")
    end_time = Column(String(20), default="11:00")
    max_marks = Column(Float, nullable=False, default=100.0)
    passing_marks = Column(Float, nullable=False, default=35.0)
    room = Column(String(60), default="")
    created_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Mark(Base):
    __tablename__ = "marks"
    __table_args__ = (UniqueConstraint("school_id", "exam_id", "student_id", name="uq_mark_exam_student"),)

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    exam_id = Column(String(36), ForeignKey("exams.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    marks_obtained = Column(Float, nullable=False, default=0.0)
    grade = Column(String(10), default="")
    remarks = Column(String(255), default="")
    is_absent = Column(Boolean, nullable=False, default=False)
    recorded_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    recorded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Certificate(Base):
    __tablename__ = "certificates"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    category = Column(String(60), nullable=False, default="Academic Excellence")
    description = Column(Text, default="")
    issued_date = Column(Date, nullable=False)
    certificate_code = Column(String(60), unique=True, nullable=False)
    issued_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Timetable(Base):
    __tablename__ = "timetables"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    class_id = Column(String(36), ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = Column(String(36), ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    teacher_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    day_of_week = Column(String(20), nullable=False)  # Monday .. Saturday
    start_time = Column(String(10), nullable=False)
    end_time = Column(String(10), nullable=False)
    room = Column(String(50), default="")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class CalendarEvent(Base):
    __tablename__ = "calendar_events"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, default="")
    event_type = Column(String(30), nullable=False, default="event")  # holiday, exam, event, ptm, deadline
    start_date = Column(DateTime(timezone=True), nullable=False, index=True)
    end_date = Column(DateTime(timezone=True), nullable=False)
    location = Column(String(150), default="")
    created_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class StudyMaterial(Base):
    __tablename__ = "study_materials"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    class_id = Column(String(36), ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = Column(String(36), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    uploaded_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, default="")
    resource_type = Column(String(30), nullable=False, default="document")  # pdf, video, slides, link, document
    file_url = Column(String(500), default="")
    external_url = Column(String(500), default="")
    file_size_bytes = Column(Integer, nullable=False, default=0)
    downloads_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
