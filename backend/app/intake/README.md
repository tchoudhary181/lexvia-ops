# Task intake and duplicate handling

## How data gets into the database

1. **API:** `POST /api/v1/upload-intake` (or platform route) with one or more **Excel** files (`.xlsx` / `.xls`).
2. **Parse:** Files are read with the shared pipeline (sheet detection, column mapping) → list of raw records: `firm_name`, `date`, `analyst`, `task`, optional `matter_name`.
3. **Normalize:** Records are turned into task dicts: `client_name`, `matter_name`, `task_type`, `task_name`, `date_received`.
4. **Insert:** `TaskIntakeRepository.insert_tasks()` writes to the `tasks` table.

Query params:

- **source** – `Cron` or `CSV` (tagged on each task).
- **deduplicate** – `true` (default): skip rows that would be duplicates (see below). `false`: insert all rows (no duplicate check).

---

## How duplicate rows are handled

Duplicates are defined by the **same business key** (we never use this as the table primary key; the PK is always `tasks.id`):

- **client_name**
- **matter_name**
- **task_type**
- **date_received**

### Two levels of deduplication

1. **Within the same upload (in-memory)**  
   If the same `(client_name, matter_name, task_type, date_received)` appears more than once in the parsed list, only the first is inserted; the rest are counted as skipped.

2. **Against existing rows in the DB (when `deduplicate=true`)**  
   Before inserting a row, the code checks if a task already exists with the same `client_name`, `matter_name`, `task_type`, and `date_received`. If it does, the new row is skipped (again counted as skipped).

So re-uploading the same file with `deduplicate=true` is **idempotent**: no extra duplicate rows are created.

### Optional: date window (`within_days`)

In the repository, `exists_similar(..., within_days=1)` can be used to treat dates as “the same” if they fall within a window (e.g. ±1 day). Right now the default behavior is **exact date match** only.

---

## Where the logic lives

| What | File |
|------|------|
| Upload endpoint, `deduplicate` query param | `app/api/routes.py` (and platform_routes) |
| Parse Excel → records | `app/hr_dashboard_generator` (pipeline) |
| Records → task dicts | `app/intake/service.py` (`_records_to_task_dicts`) |
| Duplicate check + insert | `app/intake/repository.py` (`exists_similar`, `insert_tasks`) |

---

## Changing duplicate rules

To change what counts as a duplicate:

1. **Same key, different rule (e.g. date window):**  
   Adjust `exists_similar()` and/or the `(client_name, matter_name, task_type, date_received)` key in `insert_tasks()` in `app/intake/repository.py`.

2. **Different key (e.g. add `task_name`):**  
   Update the `key` tuple in `insert_tasks()` and the filters in `exists_similar()` so they use the same set of columns.

Do **not** use this business key as the table’s primary key; keep `id` as the only PK.
