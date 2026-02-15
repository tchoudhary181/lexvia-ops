"""
Flush (empty) all application tables. Data is deleted; table structure is kept.
Run from backend with PostgreSQL running: python -m app.scripts.flush_db
"""
from app.database import engine
from app.config import settings
from sqlalchemy import text

# Ensure all models are registered so Base.metadata has all tables
from app.models import (  # noqa: F401
    Task, Analyst, Client, APTConfig, ProductionEntry, ReportRun,
    Assignment, ExecutionLog, DayEndLog, StatusLog, ClientRate,
)


def main():
    if "mysql" in (settings.database_url or "").lower():
        print("ERROR: This app uses PostgreSQL. DATABASE_URL should be postgresql://...")
        return
    tables = [
        "report_runs",
        "production_entries",
        "execution_logs",
        "day_end_logs",
        "status_logs",
        "client_rates",
        "assignments",
        "tasks",
        "apt_config",
        "analysts",
        "clients",
    ]
    with engine.connect() as conn:
        conn.execute(text("TRUNCATE {} RESTART IDENTITY CASCADE".format(", ".join(tables))))
        conn.commit()
    print("Done. All tables flushed (empty).")


if __name__ == "__main__":
    main()
