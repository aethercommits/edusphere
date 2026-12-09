from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.v1 import academic, ai, attendance, auth, campus, communication, exams, fees, files, homework, schools, superadmin
from app.core.bootstrap import ensure_subscription_plans, ensure_superadmin_from_env
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.rate_limit import limiter
import app.models  # noqa: F401  Ensure all models register with SQLAlchemy metadata

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_subscription_plans(db)
        ensure_superadmin_from_env(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="EduCorner Multi-Tenant School SaaS API",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    if settings.APP_ENV == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.get("/api/health")
def health_check():
    return {"status": "healthy", "service": "EduCorner API"}


prefix = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=prefix)
app.include_router(schools.router, prefix=prefix)
app.include_router(superadmin.router, prefix=prefix)
app.include_router(academic.router, prefix=prefix)
app.include_router(attendance.router, prefix=prefix)
app.include_router(homework.router, prefix=prefix)
app.include_router(exams.router, prefix=prefix)
app.include_router(communication.router, prefix=prefix)
app.include_router(fees.router, prefix=prefix)
app.include_router(campus.router, prefix=prefix)
app.include_router(ai.router, prefix=prefix)
app.include_router(files.router, prefix=prefix)
