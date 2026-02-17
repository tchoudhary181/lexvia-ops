"""
Add date_received column to tasks table if it doesn't exist.
Run once after pulling pipeline changes: python -m app.scripts.migrate_add_date_received
Supports MySQL and PostgreSQL.
"""
from app.database import engine
from app.config import settings
from sqlalchemy import text


def _column_exists(conn, table: str, column: str) -> bool:
    is_mysql = "mysql" in (settings.database_url or "").lower()
    if is_mysql:
        r = conn.execute(text(
            "SELECT 1 FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = :t AND column_name = :c"
        ), {"t": table, "c": column})
    else:
        r = conn.execute(text(
            "SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = :t AND column_name = :c"
        ), {"t": table, "c": column})
    return r.scalar() is not None


def main():
    with engine.connect() as conn:
        if not _column_exists(conn, "tasks", "date_received"):
            conn.execute(text("ALTER TABLE tasks ADD COLUMN date_received DATE"))
            conn.commit()
            print("Migration done: tasks.date_received added.")
        else:
            print("Column tasks.date_received already exists.")


if __name__ == "__main__":
    main()
