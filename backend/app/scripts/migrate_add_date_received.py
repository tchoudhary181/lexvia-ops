"""
Add date_received column to tasks table if it doesn't exist.
Run once after pulling pipeline changes: python -m app.scripts.migrate_add_date_received
"""
from app.database import engine
from app.config import settings
from sqlalchemy import text

def main():
    if "mysql" in (settings.database_url or "").lower():
        print("This app uses PostgreSQL.")
        return
    with engine.connect() as conn:
        # PostgreSQL: add column only if not present
        conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'tasks' AND column_name = 'date_received'
                ) THEN
                    ALTER TABLE tasks ADD COLUMN date_received DATE;
                END IF;
            END $$;
        """))
        conn.commit()
    print("Migration done: tasks.date_received added if missing.")


if __name__ == "__main__":
    main()
