const API = '/api/v1';

export async function getTasks(params = {}) {
  const filtered = Object.fromEntries(
    Object.entries(params).filter(
      ([, v]) => v != null && v !== '' && v !== 'undefined'
    )
  );
  const q = new URLSearchParams(filtered).toString();
  const r = await fetch(`${API}/tasks${q ? `?${q}` : ''}`);
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

export async function getUnassignedTasks() {
  const r = await fetch(`${API}/tasks/unassigned`);
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

export async function createTask(body) {
  const r = await fetch(`${API}/tasks`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

export async function bulkCreateTasks(tasks, source = 'Cloudlex') {
  const r = await fetch(`${API}/tasks/bulk?source=${encodeURIComponent(source)}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(tasks),
  });
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

export async function updateTask(id, body) {
  const r = await fetch(`${API}/tasks/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

export async function getAnalysts() {
  const r = await fetch(`${API}/analysts`);
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

export async function createAnalyst(body) {
  const r = await fetch(`${API}/analysts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

export async function getPipelineWorkload() {
  const r = await fetch(`${API}/tasks/pipeline/workload`);
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

export async function getAPT() {
  const r = await fetch(`${API}/apt`);
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

export async function createOrUpdateAPT(body) {
  const r = await fetch(`${API}/apt`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

export async function deleteAPT(id) {
  const r = await fetch(`${API}/apt/${id}`, { method: 'DELETE' });
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

export async function deleteAllAPT() {
  const r = await fetch(`${API}/apt`, { method: 'DELETE' });
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

export async function getDailyStatusReport(date, clientName) {
  const p = new URLSearchParams({ date });
  if (clientName) p.set('client_name', clientName);
  const r = await fetch(`${API}/reports/daily-status?${p}`);
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

export async function getMonthlyProductionReport(month, clientName) {
  const p = new URLSearchParams({ month });
  if (clientName) p.set('client_name', clientName);
  const r = await fetch(`${API}/reports/monthly-production?${p}`);
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

export function getMonthlyProductionExportUrl(month) {
  return `${API}/reports/monthly-production/export?month=${encodeURIComponent(month)}`;
}

/** List production entries (task detail) for a month, optionally filtered by analyst. */
export async function getProduction(month, analystId = null) {
  const p = new URLSearchParams({ month });
  if (analystId != null) p.set('analyst_id', analystId);
  const r = await fetch(`${API}/production?${p}`);
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

/** Weekly distribution: volume by week (1-7, 8-15, 16-23, 24-31) per analyst for the month. */
export async function getWeeklyDistribution(month) {
  const r = await fetch(`${API}/production/weekly-distribution?month=${encodeURIComponent(month)}`);
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

/** Volume per task type for the month (for pie chart). */
export async function getProductionByTaskType(month) {
  const r = await fetch(`${API}/production/by-task-type?month=${encodeURIComponent(month)}`);
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

/** HR productivity from production entries (after uploading Monthly Production Report XLSX). */
export async function getHRProductivity(month, minutesPerDay = 480, workingDays = 22) {
  const p = new URLSearchParams({ month, minutes_per_day: minutesPerDay, working_days: workingDays });
  const r = await fetch(`${API}/production/hr-productivity?${p}`);
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

/** Upload one or more Excel production reports. Auto-detects analyst/task/date columns. Optionally import for month to update HR Dashboard. */
export async function uploadDynamicReport(files, options = {}) {
  const form = new FormData();
  const fileList = Array.isArray(files) ? files : (files ? [files] : []);
  fileList.forEach((file) => form.append('files', file));
  const params = new URLSearchParams();
  if (options.month) params.set('month', options.month);
  if (options.autoAddApt !== false) params.set('auto_add_apt', 'true');
  if (options.defaultAptMinutes != null) params.set('default_apt_minutes', String(options.defaultAptMinutes));
  if (options.minutesPerDay != null) params.set('minutes_per_day', String(options.minutesPerDay));
  if (options.workingDays != null) params.set('working_days', String(options.workingDays));
  const url = `${API}/production/upload-dynamic-report${params.toString() ? `?${params}` : ''}`;
  const r = await fetch(url, { method: 'POST', body: form });
  if (!r.ok) {
    const err = await r.json().catch(() => ({ detail: r.statusText }));
    throw new Error(err.detail || r.statusText);
  }
  return r.json();
}
