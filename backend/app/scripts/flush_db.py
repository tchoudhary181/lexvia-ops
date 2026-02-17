"""
Flush (empty) all application tables. Data is deleted; table structure is kept.
Run from backend: python -m app.scripts.flush_db
Supports MySQL and PostgreSQL.
"""
from app.database import engine
from app.config import settings
from sqlalchemy import text

# Ensure all models are registered so Base.metadata has all tables
from app.models import (  # noqa: F401
    Task, Analyst, Client, APTConfig, ProductionEntry, MonthlyProduction, ReportRun,
    Assignment, ExecutionLog, DayEndLog, StatusLog, ClientRate,
)

TABLES = [
    "report_runs", "monthly_production", "production_entries", "execution_logs", "day_end_logs",
    "status_logs", "client_rates", "assignments", "tasks", "apt_config",
    "analysts", "clients",
]


def main():
    is_mysql = "mysql" in (settings.database_url or "").lower()
    with engine.connect() as conn:
        if is_mysql:
            conn.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
            for t in TABLES:
                conn.execute(text(f"TRUNCATE TABLE `{t}`"))
            conn.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
        else:
            conn.execute(text("TRUNCATE {} RESTART IDENTITY CASCADE".format(", ".join(TABLES))))
        conn.commit()
    print("Done. All tables flushed (empty).")


if __name__ == "__main__":
    main()
