import json
import logging
from datetime import date, datetime
from typing import List, Optional, Generator
from fastapi import APIRouter, Depends, Query, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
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


def _row_tuple_to_dict(t: tuple) -> dict:
    """Convert (entry_date, client_name, task_type, analyst_id, volume, row_data) to JSON-serializable dict."""
    entry_date, client_name, task_type, analyst_id, volume, row_data = t
    return {
        "entry_date": entry_date.isoformat() if hasattr(entry_date, "isoformat") else str(entry_date),
        "client_name": client_name,
        "task_type": task_type,
        "analyst_id": analyst_id,
        "volume": volume,
        "extra_data": row_data,
    }


def _stream_import_events(
    db: Session,
    to_insert: list,
    start: date,
    end: date,
    task_types_in_file: set,
    month: str,
    message: str,
    default_apt_minutes: int = 15,
    batch_size: int = 50,
) -> Generator[str, None, None]:
    """Yield SSE events while inserting rows. Commits once at the end; on error rolls back and yields error event with row number."""
    try:
        yield f"event: start\ndata: {json.dumps({'total': len(to_insert)})}\n\n"
        db.query(ProductionEntry).filter(
            ProductionEntry.entry_date >= start,
            ProductionEntry.entry_date < end,
        ).delete(synchronize_session=False)
        for row_num, row_tuple in enumerate(to_insert, start=1):
            entry_date, client_name, task_type, analyst_id, volume, row_data = row_tuple[0], row_tuple[1], row_tuple[2], row_tuple[3], row_tuple[4], row_tuple[5]
            db.add(
                ProductionEntry(
                    entry_date=entry_date,
                    client_name=client_name,
                    task_type=task_type,
                    analyst_id=analyst_id,
                    volume=volume,
                    extra_data=row_data,
                )
            )
            db.flush()
            if row_num % batch_size == 0 or row_num == len(to_insert):
                batch_start = ((row_num - 1) // batch_size) * batch_size
                batch = to_insert[batch_start:row_num]
                batch_dicts = [_row_tuple_to_dict(t[:6]) for t in batch]
                yield f"event: batch\ndata: {json.dumps(batch_dicts)}\n\n"
        db.commit()
        # APT auto-add (optional, keep same as non-stream)
        apt_list = db.query(APTConfig).all()
        existing_apt_norm = {_normalize_task_type(a.task_type) for a in apt_list}
        for tt in sorted(task_types_in_file):
            if tt and _normalize_task_type(tt) not in existing_apt_norm:
                db.add(APTConfig(task_type=tt, minutes=default_apt_minutes))
                existing_apt_norm.add(_normalize_task_type(tt))
        db.commit()
        rows = (
            db.query(ProductionEntry)
            .filter(ProductionEntry.entry_date >= start, ProductionEntry.entry_date < end)
            .order_by(ProductionEntry.id)
            .all()
        )
        stored_rows = [
            {
                "id": e.id,
                "entry_date": e.entry_date.isoformat() if e.entry_date else None,
                "client_name": e.client_name,
                "task_type": e.task_type,
                "analyst_id": e.analyst_id,
                "volume": e.volume,
                "extra_data": e.extra_data,
            }
            for e in rows
        ]
        done_message = message + f" Imported {len(to_insert)} production entries for {month}. All report columns (except comment) stored."
        yield f"event: done\ndata: {json.dumps({'stored_rows': stored_rows, 'imported': len(to_insert), 'message': done_message})}\n\n"
    except IntegrityError:
        db.rollback()
        sheet_name = to_insert[row_num - 1][6] if row_num <= len(to_insert) and len(to_insert[row_num - 1]) > 6 else "Unknown"
        yield f"event: error\ndata: {json.dumps({'detail': f'Import rolled back: duplicate or constraint error at row {row_num} (sheet: {sheet_name}). No data was changed.'})}\n\n"
    except Exception as e:
        db.rollback()
        logger.exception("Production stream import failed")
        yield f"event: error\ndata: {json.dumps({'detail': str(e)})}\n\n"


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
    stream: bool = Query(False, description="If true, stream ingestion progress as Server-Sent Events"),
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
            "one column for who did the work (e.g. Done By, Analyst, Owner) "
            "and one for task type (or we use the sheet name). "
            "Check your first row and try again."
        )
        return {
            "message": f"{message} {hint}",
            "diagnostic": message,
            "records_count": 0,
            "files_processed": len(uploaded),
            "aggregated_csv": "",
            "analyst_summary_csv": "",
            "pivot_csv": "",
            "imported": 0,
            "unmatched_analyst_values": [],
            "stored_fields": [
                {"field": "entry_date", "type": "date", "description": "Date from report or first day of month"},
                {"field": "client_name", "type": "string", "description": "Firm/client name from report"},
                {"field": "task_type", "type": "string", "description": "Task/activity type from report"},
                {"field": "analyst_id", "type": "integer", "description": "Resolved from analyst column"},
                {"field": "volume", "type": "integer", "description": "Count/volume from report"},
                {"field": "extra_data", "type": "object", "description": "All other report columns except comment as JSON"},
            ],
            "stored_rows": [],
        }
    csv_strings = get_csv_strings(aggregator, export_pivot=True)
    apt_list = db.query(APTConfig).all()
    apt_map = {_normalize_task_type(a.task_type): a.minutes for a in apt_list}
    available = minutes_per_day * working_days

    # Describe and show the fields stored in the database (production_entries table)
    stored_fields = [
        {"field": "entry_date", "type": "date", "description": "Date from report or first day of month"},
        {"field": "client_name", "type": "string", "description": "Firm/client name from report"},
        {"field": "task_type", "type": "string", "description": "Task/activity type from report"},
        {"field": "analyst_id", "type": "integer", "description": "Resolved from analyst column (initials/full name)"},
        {"field": "volume", "type": "integer", "description": "Count/volume from report"},
        {"field": "extra_data", "type": "object", "description": "All other report columns (except comment/comments/notes/remarks) as JSON"},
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
        "stored_fields": stored_fields,
        "stored_rows": [],
    }
    if month and all_records:
        from datetime import datetime as dt
        analysts = db.query(Analyst).all()
        by_initials = {}
        for a in analysts:
            for part in (getattr(a, "initials", None) or "").split(","):
                key = part.strip().upper()
                if key:
                    by_initials[key] = a
        by_name = {(getattr(a, "full_name", None) or "").strip().lower(): a for a in analysts if (getattr(a, "full_name", None) or "").strip()}
        start, end = _month_range(month)
        unmatched = set()
        task_types_in_file = set()
        to_insert = []  # (entry_date, client_name, task_type, analyst_id, volume, extra_data, sheet_name, analyst_str)
        for r in all_records:
            analyst_str = (r.get("analyst") or "").strip()
            task_type = (r.get("task") or "").strip()
            if not task_type:
                continue
            task_types_in_file.add(task_type)
            analyst_id = _resolve_analyst_id(analyst_str, by_initials, by_name, analysts)
            if analyst_id is None and analyst_str:
                unmatched.add(analyst_str)
            client_name = (r.get("firm_name") or "").strip() or ""
            volume = r.get("volume", 1)
            if not isinstance(volume, (int, float)) or volume < 1:
                volume = 1
            volume = int(volume)
            date_str = (r.get("date") or "").strip()
            entry_date = start
            if date_str and len(date_str) >= 10:
                try:
                    entry_date = dt.strptime(date_str[:10], "%Y-%m-%d").date()
                except ValueError:
                    try:
                        entry_date = dt.fromisoformat(date_str[:10].replace("Z", "")).date()
                    except Exception:
                        pass
            row_data = r.get("row_data") or {}
            sheet_name = (r.get("sheet_name") or "").strip() or "Unknown"
            to_insert.append((entry_date, client_name, task_type, analyst_id, volume, row_data if row_data else None, sheet_name, analyst_str))

        # Only delete and insert when we have at least one row (avoid wiping month when all analysts unmatched).
        # Allow multiple rows with same (date, client, task, analyst, volume) — e.g. same person, same day, two different matters.
        created = 0
        if to_insert:
            if stream:
                return StreamingResponse(
                    _stream_import_events(db, to_insert, start, end, task_types_in_file, month, message, default_apt_minutes),
                    media_type="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
                )
            try:
                db.query(ProductionEntry).filter(
                    ProductionEntry.entry_date >= start,
                    ProductionEntry.entry_date < end,
                ).delete(synchronize_session=False)
                for row_num, t in enumerate(to_insert, start=1):
                    entry_date, client_name, task_type, analyst_id, volume, row_data = t[0], t[1], t[2], t[3], t[4], t[5]
                    db.add(
                        ProductionEntry(
                            entry_date=entry_date,
                            client_name=client_name,
                            task_type=task_type,
                            analyst_id=analyst_id,
                            volume=volume,
                            extra_data=row_data,
                        )
                    )
                    db.flush()
                    created += 1
                db.commit()
            except IntegrityError:
                db.rollback()
                sheet_name = to_insert[row_num - 1][6] if row_num <= len(to_insert) and len(to_insert[row_num - 1]) > 6 else "Unknown"
                raise HTTPException(
                    status_code=400,
                    detail=f"Import rolled back: duplicate or constraint error at row {row_num} (sheet: {sheet_name}). No data was changed."
                )
            except Exception as e:
                db.rollback()
                logger.exception("Production import failed")
                raise HTTPException(
                    status_code=500,
                    detail=f"Import rolled back due to an error. No data was changed. ({e})"
                )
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
            out["message"] = message + f" Imported {created} production entries for {month}. All report columns (except comment) stored."
        elif all_records and not to_insert:
            out["message"] = (message or "") + f" 0 rows imported for {month}: no rows had a task type."
        # Always return current rows for this month when month was provided (so UI shows DB state)
        rows = (
            db.query(ProductionEntry)
            .filter(ProductionEntry.entry_date >= start, ProductionEntry.entry_date < end)
            .order_by(ProductionEntry.id)
            .all()
        )
        out["stored_rows"] = [
            {
                "id": e.id,
                "entry_date": e.entry_date.isoformat() if e.entry_date else None,
                "client_name": e.client_name,
                "task_type": e.task_type,
                "analyst_id": e.analyst_id,
                "volume": e.volume,
                "extra_data": e.extra_data,
            }
            for e in rows
        ]
        if unmatched:
            out["message"] = (out["message"] or message) + f" Unmatched analyst values stored with analyst_id NULL: {', '.join(sorted(unmatched)[:10])}{'…' if len(unmatched) > 10 else ''}."
        if created == 0 and month and all_records:
            out["diagnostic"] = "No rows had both analyst and task; check that the analyst column has values and that we detected the right columns."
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
                "utilization_pct": round(min(pct, 120), 1),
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
