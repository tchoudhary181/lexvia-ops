"""
One-off: add missing full_name and team columns to analysts table.
Run from backend: python -m app.scripts.add_analyst_name
Supports MySQL and PostgreSQL.
"""
from sqlalchemy import text
from app.config import settings
from app.database import engine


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
    safe = settings.database_url.split("@")[-1] if "@" in settings.database_url else settings.database_url
    print(f"Using DB: ...@{safe}")
    with engine.connect() as conn:
        added = []
        if not _column_exists(conn, "analysts", "full_name"):
            conn.execute(text("ALTER TABLE analysts ADD COLUMN full_name VARCHAR(255)"))
            added.append("full_name")
        if not _column_exists(conn, "analysts", "team"):
            conn.execute(text("ALTER TABLE analysts ADD COLUMN team VARCHAR(64)"))
            added.append("team")
        if added:
            conn.commit()
            print("Done. analysts columns added:", ", ".join(added))
        else:
            print("Columns analysts.full_name and analysts.team already present.")
        # Optional backfill: if old 'name' column exists, copy to full_name where full_name is null
        if _column_exists(conn, "analysts", "name"):
            conn.execute(text("UPDATE analysts SET full_name = name WHERE full_name IS NULL AND name IS NOT NULL"))
            conn.commit()
            print("Backfilled full_name from name where full_name was null.")


if __name__ == "__main__":
    main()
