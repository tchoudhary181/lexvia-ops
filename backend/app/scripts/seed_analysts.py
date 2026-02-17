"""
Add analysts by initials so monthly report uploads can match.
Run from backend: python -m app.scripts.seed_analysts
"""
from app.database import SessionLocal
from app.models.analyst import Analyst

# Initials from "Unmatched analyst values" in upload (add more as needed).
# MAS: use full name "Mansi Sen" so "Mansi Sen" and "MAS" (and "MAS, MS") in file all count as one → total 1907.
INITIALS_TO_ADD = ["DEA", "IJ", "KAS", "KS", "NAS", "NR", "RBS", "YUG"]
# (full_name, initials) for analysts that need a full name so upload matches both name and initials
NAMED_INITIALS = [("Mansi Sen", "MAS, MS")]  # full_name + comma-separated initials


def main():
    db = SessionLocal()
    try:
        # Consider existing as any initial (including from comma-separated initials)
        existing = set()
        for a in db.query(Analyst).all():
            for part in (a.initials or "").split(","):
                key = part.strip().upper()
                if key:
                    existing.add(key)
        added = []
        for full_name, initials in NAMED_INITIALS:
            parts = [p.strip().upper() for p in initials.split(",") if p.strip()]
            if any(k in existing for k in parts):
                continue  # already have an analyst with one of these initials
            for key in parts:
                existing.add(key)
            a = Analyst(full_name=full_name, initials=initials)
            db.add(a)
            added.append(f"{full_name} ({initials})")
        for ini in INITIALS_TO_ADD:
            key = ini.strip().upper()
            if not key or key in existing:
                continue
            a = Analyst(full_name=ini, initials=ini)
            db.add(a)
            added.append(ini)
            existing.add(key)
        db.commit()
        if added:
            print("Added analysts (initials):", ", ".join(added))
        else:
            print("All listed analysts already exist. No changes.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
