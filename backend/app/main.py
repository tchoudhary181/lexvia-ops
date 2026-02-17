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
    MonthlyProduction,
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
    """Add columns/tables if missing (works for MySQL and PostgreSQL)."""
    try:
        from sqlalchemy import text
        is_mysql = "mysql" in (settings.database_url or "").lower()
        with engine.connect() as conn:
            # Column existence check (dialect-safe)
            def column_exists(table: str, column: str) -> bool:
                if is_mysql:
                    r = conn.execute(text(
                        "SELECT 1 FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = :t AND column_name = :c"
                    ), {"t": table, "c": column})
                else:
                    r = conn.execute(text(
                        "SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = :t AND column_name = :c"
                    ), {"t": table, "c": column})
                return r.scalar() is not None

            # tasks
            if not column_exists("tasks", "date_received"):
                conn.execute(text("ALTER TABLE tasks ADD COLUMN date_received DATE"))
            if not column_exists("tasks", "matter_name"):
                conn.execute(text("ALTER TABLE tasks ADD COLUMN matter_name VARCHAR(255)"))
            for col, typ in [
                ("reason_if_pending", "TEXT"),
                ("task_assigned_by", "VARCHAR(500)"),
                ("lead_attorney", "VARCHAR(255)"),
                ("attorney", "VARCHAR(255)"),
                ("paralegal", "VARCHAR(255)"),
                ("clarification_dates", "VARCHAR(500)"),
            ]:
                if not column_exists("tasks", col):
                    conn.execute(text(f"ALTER TABLE tasks ADD COLUMN {col} {typ}"))

            # execution_logs
            if not column_exists("execution_logs", "completed_at"):
                conn.execute(text("ALTER TABLE execution_logs ADD COLUMN completed_at TIMESTAMP"))
            if not column_exists("execution_logs", "billable_flag"):
                conn.execute(text("ALTER TABLE execution_logs ADD COLUMN billable_flag BOOLEAN NOT NULL DEFAULT true"))

            # analysts: full_name, team (PK remains id)
            if not column_exists("analysts", "full_name"):
                conn.execute(text("ALTER TABLE analysts ADD COLUMN full_name VARCHAR(255)"))
            if not column_exists("analysts", "team"):
                conn.execute(text("ALTER TABLE analysts ADD COLUMN team VARCHAR(64)"))
            # clients: firm_code
            if not column_exists("clients", "firm_code"):
                conn.execute(text("ALTER TABLE clients ADD COLUMN firm_code VARCHAR(64)"))
            # assignments: due_date
            if not column_exists("assignments", "due_date"):
                conn.execute(text("ALTER TABLE assignments ADD COLUMN due_date TIMESTAMP"))
            # production_entries: extra_data (all report columns except comment)
            if not column_exists("production_entries", "extra_data"):
                conn.execute(text("ALTER TABLE production_entries ADD COLUMN extra_data JSON"))
            # production_entries: analyst_id nullable (store rows even when analyst not matched)
            try:
                if is_mysql:
                    conn.execute(text("ALTER TABLE production_entries MODIFY COLUMN analyst_id INT NULL"))
                else:
                    conn.execute(text("ALTER TABLE production_entries ALTER COLUMN analyst_id DROP NOT NULL"))
            except Exception:
                pass  # already nullable or column type differs

            # PostgreSQL-only: extend tasksource enum
            if not is_mysql:
                try:
                    conn.execute(text("ALTER TYPE tasksource ADD VALUE IF NOT EXISTS 'Support'"))
                except Exception:
                    try:
                        conn.execute(text("ALTER TYPE tasksource ADD VALUE 'Support'"))
                    except Exception:
                        pass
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


