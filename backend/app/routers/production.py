import logging
from datetime import date, datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, UploadFile, File
from sqlalchemy.orm import Session
from app.database import get_db

logger = logging.getLogger("lexvia-ops")
from app.models.production import ProductionEntry
from app.models.analyst import Analyst
from app.models.apt import APTConfig
from app.schemas.production import ProductionEntryCreate, ProductionEntryResponse
from app.hr_dashboard_generator import run_from_uploads, get_csv_strings

router = APIRouter(prefix="/production", tags=["production"])


def _month_range(month: str):
    """Return (start_date, end_date) for month YYYY-MM."""
    start = datetime.strptime(f"{month}-01", "%Y-%m-%d").date()
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1, day=1)
    else:
        end = start.replace(month=start.month + 1, day=1)
    return start, end


@router.get("", response_model=List[ProductionEntryResponse])
def list_production(
    month: str = Query(None),
    analyst_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(ProductionEntry)
    if month:
        start, end = _month_range(month)
        q = q.filter(ProductionEntry.entry_date >= start, ProductionEntry.entry_date < end)
    if analyst_id is not None:
        q = q.filter(ProductionEntry.analyst_id == analyst_id)
    return q.order_by(ProductionEntry.entry_date.desc()).all()


@router.post("", response_model=ProductionEntryResponse)
def create_production_entry(payload: ProductionEntryCreate, db: Session = Depends(get_db)):
    e = ProductionEntry(
        entry_date=payload.entry_date,
        client_name=payload.client_name,
        task_type=payload.task_type,
        analyst_id=payload.analyst_id,
        volume=payload.volume,
    )
    db.add(e)
    db.commit()
    db.refresh(e)
    return e


def _resolve_analyst_id(cell_value: Optional[str], by_initials: dict, by_name: dict, analysts: list) -> Optional[int]:
    """Resolve analyst name/initials from file to analyst_id."""
    if cell_value is None:
        return None
    s = (str(cell_value)).strip()
    if not s:
        return None
    a = by_initials.get(s.upper())
    if a:
        return a.id
    a = by_name.get(s.lower())
    if a:
        return a.id
    for a in analysts:
        name = (getattr(a, "name", None) or "").strip().lower()
        if name and name == s.lower():
            return a.id
        for part in (getattr(a, "initials", None) or "").split(","):
            if part.strip().upper() == s.upper():
                return a.id
    return None


@router.post("/upload-dynamic-report")
async def upload_dynamic_report(
    files: List[UploadFile] = File(..., description="One or more Excel production reports (any firm)"),
    month: Optional[str] = Query(None, description="If set, import extracted records into HR Dashboard for this month (YYYY-MM)"),
    auto_add_apt: bool = Query(True, description="When importing, add missing task types to APT"),
    default_apt_minutes: int = Query(15, description="Default minutes per task when auto-adding APT"),
    minutes_per_day: int = Query(480, description="Minutes available per day for utilization %"),
    working_days: int = Query(22, description="Working days per month for utilization %"),
    db: Session = Depends(get_db),
):
    """
    Upload one or more Excel production reports with unknown structure.
    Auto-detects analyst/task/date columns, aggregates counts, returns CSV strings for download.
    If month is provided, also imports records into production DB for Analyst productivity.
    """
    from fastapi import HTTPException

    if not files:
        raise HTTPException(status_code=400, detail="At least one file is required.")
    uploaded = []
    for f in files:
        if not f.filename or not (f.filename.lower().endswith(".xlsx") or f.filename.lower().endswith(".xls")):
            continue
        content = await f.read()
        uploaded.append((f.filename, content))
    if not uploaded:
        raise HTTPException(status_code=400, detail="No valid .xlsx or .xls files provided.")
    aggregator, all_records, message = run_from_uploads(uploaded)
    if aggregator is None:
        hint = (
            "Each sheet needs a header row with at least: "
            "one column containing Analyst/Agent/Owner/Initials/Completed By, "
            "and one containing Task/Activity/Process/Job Type/Category. "
            "Check your first row and try again."
        )
        return {
            "message": f"{message} {hint}",
            "records_count": 0,
            "files_processed": len(uploaded),
            "aggregated_csv": "",
            "analyst_summary_csv": "",
            "pivot_csv": "",
            "imported": 0,
            "unmatched_analyst_values": [],
            "productivity_result": [],
            "weekly_distribution": None,
            "by_task_type": [],
        }
    csv_strings = get_csv_strings(aggregator, export_pivot=True)
    apt_list = db.query(APTConfig).all()
    apt_map = {_normalize_task_type(a.task_type): a.minutes for a in apt_list}
    available = minutes_per_day * working_days

    # Build productivity and weekly distribution from extracted records so we can show them in the dashboard
    by_analyst_volume = {}
    by_analyst_task_minutes = {}
    by_analyst_weeks = {}
    for r in all_records:
        analyst_key = (r.get("analyst") or "").strip() or "—"
        task_type = (r.get("task") or "").strip()
        if not task_type:
            continue
        mins = apt_map.get(_normalize_task_type(task_type), 0)
        by_analyst_volume[analyst_key] = by_analyst_volume.get(analyst_key, 0) + 1
        by_analyst_task_minutes[analyst_key] = by_analyst_task_minutes.get(analyst_key, 0) + mins
        by_analyst_weeks.setdefault(analyst_key, [0, 0, 0, 0])
        by_analyst_weeks[analyst_key][0] += 1  # all in week 1 when no date

    productivity_result = []
    for name, vol in by_analyst_volume.items():
        total_mins = by_analyst_task_minutes.get(name, 0)
        pct = (total_mins / available * 100) if available else 0
        productivity_result.append({
            "analyst_id": None,
            "analyst_name": name,
            "total_volume": vol,
            "total_minutes": total_mins,
            "minutes_available": available,
            "utilization_pct": round(pct, 1),
        })

    week_labels = ["Week 1 (1-7)", "Week 2 (8-15)", "Week 3 (16-23)", "Week 4 (24-31)"]
    weeks_for_response = [{"week": i + 1, "label": week_labels[i], "by_analyst": {}, "total": 0} for i in range(4)]
    for name, w in by_analyst_weeks.items():
        for i, v in enumerate(w):
            if i < 4:
                weeks_for_response[i]["by_analyst"][name] = weeks_for_response[i]["by_analyst"].get(name, 0) + v
                weeks_for_response[i]["total"] += v

    employees_per_task = aggregator.get_employees_per_task()
    by_task_type = [
        {"task_type": k, "volume": v, "employees": employees_per_task.get(k, 0)}
        for k, v in sorted(aggregator.total_volume_per_task.items())
    ]
    out = {
        "message": message,
        "records_count": len(all_records),
        "files_processed": len(uploaded),
        "aggregated_csv": csv_strings["aggregated"],
        "analyst_summary_csv": csv_strings["analyst_summary"],
        "pivot_csv": csv_strings["pivot"],
        "imported": 0,
        "unmatched_analyst_values": [],
        "productivity_result": productivity_result,
        "weekly_distribution": {
            "month": month or "",
            "weeks": weeks_for_response,
            "by_analyst_weeks": by_analyst_weeks,
            "week_labels": week_labels,
        },
        "by_task_type": by_task_type,
    }
    if month and all_records:
        analysts = db.query(Analyst).all()
        by_initials = {}
        for a in analysts:
            for part in (getattr(a, "initials", None) or "").split(","):
                key = part.strip().upper()
                if key:
                    by_initials[key] = a
        by_name = {(getattr(a, "name", None) or "").strip().lower(): a for a in analysts if (getattr(a, "name", None) or "").strip()}
        agg = {}
        unmatched = set()
        task_types_in_file = set()
        for r in all_records:
            analyst_str = (r.get("analyst") or "").strip()
            task_type = (r.get("task") or "").strip()
            if not task_type:
                continue
            task_types_in_file.add(task_type)
            analyst_id = _resolve_analyst_id(analyst_str, by_initials, by_name, analysts)
            if analyst_id is None:
                if analyst_str:
                    unmatched.add(analyst_str)
                continue
            key = (analyst_id, task_type)
            agg[key] = agg.get(key, 0) + 1
        start, end = _month_range(month)
        db.query(ProductionEntry).filter(
            ProductionEntry.entry_date >= start,
            ProductionEntry.entry_date < end,
        ).delete(synchronize_session=False)
        db.commit()
        created = 0
        for (analyst_id, task_type), volume in agg.items():
            if volume <= 0:
                continue
            db.add(
                ProductionEntry(
                    entry_date=start,
                    client_name="",
                    task_type=task_type,
                    analyst_id=analyst_id,
                    volume=volume,
                )
            )
            created += 1
        db.commit()
        if auto_add_apt and task_types_in_file:
            apt_list = db.query(APTConfig).all()
            existing_apt_norm = {_normalize_task_type(a.task_type) for a in apt_list}
            for tt in sorted(task_types_in_file):
                if not tt or _normalize_task_type(tt) in existing_apt_norm:
                    continue
                db.add(APTConfig(task_type=tt, minutes=default_apt_minutes))
                existing_apt_norm.add(_normalize_task_type(tt))
            db.commit()
        out["imported"] = created
        out["unmatched_analyst_values"] = sorted(unmatched)
        if created:
            out["message"] = message + f" Imported {created} production entries for {month}. Analyst productivity and weekly distribution updated."
            # Overwrite productivity_result and weekly_distribution with analyst_id so View detail works
            by_analyst_vol = {}
            by_analyst_mins = {}
            for (analyst_id, task_type), volume in agg.items():
                key = _normalize_task_type(task_type)
                mins = apt_map.get(key, 0) * volume
                by_analyst_vol[analyst_id] = by_analyst_vol.get(analyst_id, 0) + volume
                by_analyst_mins[analyst_id] = by_analyst_mins.get(analyst_id, 0) + mins
            out["productivity_result"] = [
                {
                    "analyst_id": aid,
                    "analyst_name": None,
                    "total_volume": by_analyst_vol[aid],
                    "total_minutes": by_analyst_mins[aid],
                    "minutes_available": available,
                    "utilization_pct": round((by_analyst_mins[aid] / available * 100) if available else 0, 1),
                }
                for aid in by_analyst_vol
            ]
            out["weekly_distribution"] = {
                "month": month,
                "weeks": weeks_for_response,
                "by_analyst_weeks": {str(aid): [by_analyst_vol.get(aid, 0), 0, 0, 0] for aid in by_analyst_vol},
                "week_labels": week_labels,
            }
        if unmatched:
            out["message"] = (out["message"] or message) + f" Unmatched analyst values (add in Settings → Analysts): {', '.join(sorted(unmatched)[:10])}{'…' if len(unmatched) > 10 else ''}."
    return out


def _normalize_task_type(s: Optional[str]) -> str:
    """Normalize for case-insensitive APT lookup."""
    return (s or "").strip().lower()


@router.get("/hr-productivity")
def hr_productivity(
    month: str = Query(...),
    minutes_per_day: int = Query(480),
    working_days: int = Query(22),
    db: Session = Depends(get_db),
):
    """Analyst productivity from production entries: task count × APT, utilization %."""
    start, end = _month_range(month)
    entries = (
        db.query(ProductionEntry)
        .filter(ProductionEntry.entry_date >= start, ProductionEntry.entry_date < end)
        .all()
    )
    apt_list = db.query(APTConfig).all()
    apt_map = {_normalize_task_type(a.task_type): a.minutes for a in apt_list}
    by_analyst = {}
    task_types_in_production = set()
    for e in entries:
        task_types_in_production.add((e.task_type or "").strip())
        key = _normalize_task_type(e.task_type)
        mins = apt_map.get(key, 0) * e.volume
        by_analyst.setdefault(e.analyst_id, {"volume": 0, "minutes": 0})
        by_analyst[e.analyst_id]["volume"] += e.volume
        by_analyst[e.analyst_id]["minutes"] += mins
    available = minutes_per_day * working_days
    result = []
    for aid, data in by_analyst.items():
        pct = (data["minutes"] / available * 100) if available else 0
        result.append(
            {
                "analyst_id": aid,
                "total_volume": data["volume"],
                "total_minutes": data["minutes"],
                "minutes_available": available,
                "utilization_pct": round(pct, 1),
            }
        )
    apt_task_types_norm = {_normalize_task_type(a.task_type) for a in apt_list}
    task_types_without_apt = sorted(
        t for t in task_types_in_production if t and _normalize_task_type(t) not in apt_task_types_norm
    )
    return {
        "result": result,
        "task_types_without_apt": task_types_without_apt,
    }


def _week_of_month(d: date) -> int:
    """Return week number 1-4: Week 1 = days 1-7, Week 2 = 8-15, Week 3 = 16-23, Week 4 = 24-31."""
    day = d.day
    if day <= 7:
        return 1
    if day <= 15:
        return 2
    if day <= 23:
        return 3
    return 4


@router.get("/by-task-type")
def production_by_task_type(
    month: str = Query(...),
    db: Session = Depends(get_db),
):
    """Total volume and distinct employee count per task type for the month (for pie chart)."""
    start, end = _month_range(month)
    entries = (
        db.query(ProductionEntry)
        .filter(ProductionEntry.entry_date >= start, ProductionEntry.entry_date < end)
        .all()
    )
    by_type = {}
    analysts_per_task = {}
    for e in entries:
        tt = (e.task_type or "").strip() or "Other"
        by_type[tt] = by_type.get(tt, 0) + e.volume
        analysts_per_task.setdefault(tt, set()).add(e.analyst_id)
    by_task_type = [
        {"task_type": k, "volume": v, "employees": len(analysts_per_task.get(k, set()))}
        for k, v in sorted(by_type.items())
    ]
    return {"month": month, "by_task_type": by_task_type}


@router.get("/weekly-distribution")
def weekly_distribution(
    month: str = Query(...),
    db: Session = Depends(get_db),
):
    """Volume by week (1-7, 8-15, 16-23, 24-31) per analyst for the given month."""
    start, end = _month_range(month)
    entries = (
        db.query(ProductionEntry)
        .filter(ProductionEntry.entry_date >= start, ProductionEntry.entry_date < end)
        .all()
    )
    week_labels = ["Week 1 (1-7)", "Week 2 (8-15)", "Week 3 (16-23)", "Week 4 (24-31)"]
    by_week = [{"week": i + 1, "label": week_labels[i], "by_analyst": {}, "total": 0} for i in range(4)]
    by_analyst_weeks = {}  # analyst_id -> [v1, v2, v3, v4]
    for e in entries:
        w = _week_of_month(e.entry_date)
        idx = w - 1
        by_week[idx]["by_analyst"][e.analyst_id] = by_week[idx]["by_analyst"].get(e.analyst_id, 0) + e.volume
        by_week[idx]["total"] += e.volume
        by_analyst_weeks.setdefault(e.analyst_id, [0, 0, 0, 0])
        by_analyst_weeks[e.analyst_id][idx] += e.volume
    return {
        "month": month,
        "weeks": by_week,
        "by_analyst_weeks": by_analyst_weeks,
        "week_labels": week_labels,
    }
