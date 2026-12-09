import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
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


def utcnow():
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"

    id = Column(String(36), primary_key=True, default=new_uuid)
    slug = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, default="")
    price_monthly = Column(Float, nullable=False, default=0.0)
    price_yearly = Column(Float, nullable=False, default=0.0)
    currency = Column(String(10), nullable=False, default="USD")
    max_students = Column(Integer, nullable=False, default=100)
    max_teachers = Column(Integer, nullable=False, default=15)
    storage_limit_mb = Column(Integer, nullable=False, default=1024)
    ai_enabled = Column(Boolean, nullable=False, default=False)
    custom_domain_enabled = Column(Boolean, nullable=False, default=False)
    max_email_accounts = Column(Integer, nullable=False, default=120)
    advanced_analytics = Column(Boolean, nullable=False, default=False)
    features_json = Column(JSON, default=list)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class School(Base):
    __tablename__ = "schools"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(200), nullable=False)
    logo_url = Column(String(500), default="")
    primary_color = Column(String(20), nullable=False, default="#1D4ED8")
    secondary_color = Column(String(20), nullable=False, default="#4B7A3F")
    principal_name = Column(String(150), nullable=False)
    admin_name = Column(String(150), nullable=False)
    email = Column(String(200), nullable=False, index=True)
    mobile = Column(String(40), nullable=False)
    address = Column(Text, nullable=False)
    country = Column(String(100), nullable=False)
    state = Column(String(100), nullable=False)
    city = Column(String(100), nullable=False)
    website = Column(String(255), default="")
    student_capacity = Column(Integer, nullable=False, default=500)
    academic_year = Column(String(30), nullable=False, default="2026-2027")

    # Custom Domain & Email Identity
    default_email_domain = Column(String(255), nullable=False)
    custom_domain = Column(String(255), unique=True, nullable=True, index=True)
    domain_verified = Column(Boolean, nullable=False, default=False)
    domain_verification_token = Column(String(120), nullable=True)

    # Subscription & Lifecycle
    subscription_plan_id = Column(String(36), ForeignKey("subscription_plans.id"), nullable=False)
    subscription_status = Column(String(30), nullable=False, default="trialing")
    status = Column(String(30), nullable=False, default="pending_verification", index=True)
    verification_token = Column(String(128), nullable=True, index=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    subscription_plan = relationship("SubscriptionPlan")


class RoleDefinition(Base):
    __tablename__ = "roles"
    __table_args__ = (UniqueConstraint("school_id", "slug", name="uq_role_school_slug"),)

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=True, index=True)
    slug = Column(String(50), nullable=False)
    name = Column(String(100), nullable=False)
    description = Column(String(255), default="")
    permissions_json = Column(JSON, default=list)
    is_system = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("school_id", "username", name="uq_user_school_username"),)

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=True, index=True)
    username = Column(String(100), nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    personal_email = Column(String(255), nullable=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(180), nullable=False)
    role = Column(String(40), nullable=False, index=True)
    phone = Column(String(40), default="")
    avatar_url = Column(String(500), default="")
    oauth_provider = Column(String(30), nullable=True)
    oauth_subject = Column(String(255), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    email_verified = Column(Boolean, nullable=False, default=False)
    must_change_password = Column(Boolean, nullable=False, default=False)
    reset_token = Column(String(128), nullable=True, index=True)
    reset_token_expires_at = Column(DateTime(timezone=True), nullable=True)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    school = relationship("School")


class EmailAccount(Base):
    __tablename__ = "email_accounts"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    email_address = Column(String(255), unique=True, nullable=False, index=True)
    domain = Column(String(255), nullable=False)
    aliases_json = Column(JSON, default=list)
    quota_mb = Column(Integer, nullable=False, default=1024)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User")


class Setting(Base):
    __tablename__ = "settings"
    __table_args__ = (UniqueConstraint("school_id", "key", name="uq_setting_school_key"),)

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    key = Column(String(100), nullable=False)
    value_json = Column(JSON, default=dict)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    school_id = Column(String(36), ForeignKey("schools.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(80), nullable=False)
    resource_id = Column(String(100), nullable=True)
    details_json = Column(JSON, default=dict)
    ip_address = Column(String(64), default="")
    user_agent = Column(String(255), default="")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
