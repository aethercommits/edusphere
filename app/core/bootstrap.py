import logging
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.core import SubscriptionPlan, User

logger = logging.getLogger("educorner.bootstrap")
settings = get_settings()

DEFAULT_PLANS = [
    {
        "slug": "free_trial",
        "name": "Free Trial",
        "description": "14-day full-access starter workspace for evaluating EduCorner.",
        "price_monthly": 0.0,
        "price_yearly": 0.0,
        "max_students": 100,
        "max_teachers": 15,
        "storage_limit_mb": 1024,
        "ai_enabled": True,
        "custom_domain_enabled": False,
        "max_email_accounts": 120,
        "advanced_analytics": False,
        "features_json": [
            "Up to 100 Students & 15 Teachers",
            "1 GB Isolated File Storage",
            "School Email Subdomain (@code.educorner.app)",
            "Core Loop Learning Portals & Gamification",
            "AI Insights & FAQ Assistant",
        ],
    },
    {
        "slug": "basic",
        "name": "Basic",
        "description": "Essential digital campus & LMS for growing schools.",
        "price_monthly": 99.0,
        "price_yearly": 990.0,
        "max_students": 500,
        "max_teachers": 50,
        "storage_limit_mb": 10240,
        "ai_enabled": False,
        "custom_domain_enabled": False,
        "max_email_accounts": 600,
        "advanced_analytics": False,
        "features_json": [
            "Up to 500 Students & 50 Teachers",
            "10 GB Isolated Storage",
            "Attendance, Homework, Exams & Report Cards",
            "Fee Collection & Online Receipts",
            "Parent-Teacher Real-Time Messaging",
        ],
    },
    {
        "slug": "professional",
        "name": "Professional",
        "description": "Complete multi-role campus suite with custom domain & AI analytics.",
        "price_monthly": 249.0,
        "price_yearly": 2490.0,
        "max_students": 2500,
        "max_teachers": 250,
        "storage_limit_mb": 51200,
        "ai_enabled": True,
        "custom_domain_enabled": True,
        "max_email_accounts": 3000,
        "advanced_analytics": True,
        "features_json": [
            "Up to 2,500 Students & 250 Teachers",
            "50 GB Isolated Storage",
            "Custom Domain Email & DNS Verification",
            "Full AI Risk Prediction & Progress Summaries",
            "Library, Transport & Front Desk Modules",
        ],
    },
    {
        "slug": "enterprise",
        "name": "Enterprise",
        "description": "Unlimited scale, priority SLA, and advanced governance for large networks.",
        "price_monthly": 599.0,
        "price_yearly": 5990.0,
        "max_students": 25000,
        "max_teachers": 2500,
        "storage_limit_mb": 512000,
        "ai_enabled": True,
        "custom_domain_enabled": True,
        "max_email_accounts": 30000,
        "advanced_analytics": True,
        "features_json": [
            "Up to 25,000 Students & 2,500 Teachers",
            "500 GB Isolated Storage",
            "Verified Custom Domain & Unlimited Aliases",
            "Enterprise AI Analytics & Automated Reports",
            "Dedicated Audit Compliance & Multi-Gateway Billing",
        ],
    },
]


def ensure_subscription_plans(db: Session) -> None:
    for item in DEFAULT_PLANS:
        existing = db.query(SubscriptionPlan).filter(SubscriptionPlan.slug == item["slug"]).first()
        if not existing:
            db.add(SubscriptionPlan(**item))
    db.commit()


def ensure_superadmin_from_env(db: Session) -> None:
    if not settings.SUPERADMIN_PASSWORD:
        return
    existing = db.query(User).filter(User.role == "super_admin").first()
    if existing:
        return
    superadmin = User(
        school_id=None,
        username="superadmin",
        email=settings.SUPERADMIN_EMAIL.lower(),
        personal_email=settings.SUPERADMIN_EMAIL.lower(),
        password_hash=hash_password(settings.SUPERADMIN_PASSWORD),
        full_name=settings.SUPERADMIN_NAME,
        role="super_admin",
        is_active=True,
        email_verified=True,
    )
    db.add(superadmin)
    db.commit()
    logger.info("Initialized Platform Super Admin from environment configuration")
