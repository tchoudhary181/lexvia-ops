import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from app.config import settings
from app.database import engine, Base, get_db, SessionLocal
# Import all models so Base.metadata creates all tables (tasks, assignments, execution_logs, day_end_logs, etc.)
from app.models import (
    APTConfig,
    Task,
    Analyst,
    Client,
    ProductionEntry,
    ReportRun,
    Assignment,
    ExecutionLog,
    DayEndLog,
    StatusLog,
    ClientRate,
)
from app.routers import tasks, analysts, clients, apt, production, reports, intake
from app.api import router as pipeline_router
from app.api.platform_routes import platform_router

logger = logging.getLogger("lexvia-ops")


def _run_migrations():
    """Add columns/tables if missing (existing DBs before platform changes)."""
    if "mysql" in (settings.database_url or "").lower():
        return
    try:
        from sqlalchemy import text
        with engine.connect() as conn:
            # tasks.date_received
            conn.execute(text("""
                DO $$ BEGIN
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'tasks' AND column_name = 'date_received')
                    THEN ALTER TABLE tasks ADD COLUMN date_received DATE; END IF;
                END $$;
            """))
            # tasks.matter_name
            conn.execute(text("""
                DO $$ BEGIN
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'tasks' AND column_name = 'matter_name')
                    THEN ALTER TABLE tasks ADD COLUMN matter_name VARCHAR(255); END IF;
                END $$;
            """))
            # execution_logs.completed_at, billable_flag
            conn.execute(text("""
                DO $$ BEGIN
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'execution_logs' AND column_name = 'completed_at')
                    THEN ALTER TABLE execution_logs ADD COLUMN completed_at TIMESTAMP; END IF;
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'execution_logs' AND column_name = 'billable_flag')
                    THEN ALTER TABLE execution_logs ADD COLUMN billable_flag BOOLEAN NOT NULL DEFAULT true; END IF;
                END $$;
            """))
            # tasks pipeline fields: reason_if_pending, task_assigned_by, lead_attorney, attorney, paralegal, clarification_dates
            for col, typ in [
                ("reason_if_pending", "TEXT"),
                ("task_assigned_by", "VARCHAR(500)"),
                ("lead_attorney", "VARCHAR(255)"),
                ("attorney", "VARCHAR(255)"),
                ("paralegal", "VARCHAR(255)"),
                ("clarification_dates", "VARCHAR(500)"),
            ]:
                r = conn.execute(text(
                    "SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'tasks' AND column_name = :c"
                ), {"c": col})
                if r.scalar() is None:
                    conn.execute(text(f"ALTER TABLE tasks ADD COLUMN {col} {typ}"))
            conn.commit()
    except Exception as e:
        logger.warning("Migrations: %s", e)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables
    try:
        Base.metadata.create_all(bind=engine)
        _run_migrations()
    except Exception as e:
        logger.warning("Could not create tables: %s", e, exc_info=True)
    yield
    # shutdown
    pass


app = FastAPI(
    title=settings.app_name,
    description="Task intake, pipeline, agent console, auto reports, HR productivity",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tasks.router, prefix=settings.api_prefix)
app.include_router(analysts.router, prefix=settings.api_prefix)
app.include_router(clients.router, prefix=settings.api_prefix)
app.include_router(apt.router, prefix=settings.api_prefix)
app.include_router(production.router, prefix=settings.api_prefix)
app.include_router(reports.router, prefix=settings.api_prefix)
app.include_router(intake.router, prefix=settings.api_prefix)
app.include_router(pipeline_router, prefix=settings.api_prefix)
app.include_router(platform_router, prefix=settings.api_prefix)


@app.exception_handler(Exception)
def log_unhandled_exception(request, exc):
    logger.exception("Unhandled error: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/")
def root():
    return {"app": settings.app_name, "docs": "/docs", "api": settings.api_prefix}


