"""
One-off: add missing 'name' column to analysts table if it was created before the model had it.
Run from backend (with PostgreSQL running): python -m app.scripts.add_analyst_name
"""
from sqlalchemy import text
from app.config import settings
from app.database import engine


def main():
    url = settings.database_url
    if "mysql" in url.lower():
        print("ERROR: DATABASE_URL is MySQL. This app uses PostgreSQL.")
        print("Set .env to: DATABASE_URL=postgresql://lexvia:lexvia@localhost:5432/lexvia_ops")
        return
    # Redact password for display
    safe = url.split("@")[-1] if "@" in url else url
    print(f"Using DB: ...@{safe}")
    with engine.connect() as conn:
        conn.execute(text("ALTER TABLE analysts ADD COLUMN IF NOT EXISTS name VARCHAR(255)"))
        conn.commit()
    print("Done. analysts.name column is present.")


if __name__ == "__main__":
    main()
