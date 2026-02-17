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
  if (options.stream) params.set('stream', 'true');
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

/**
 * Upload with streaming: calls onStart(total), onBatch(rows) as data is ingested, then onDone(result) or onError(detail).
 * Returns a promise that resolves with the final result (stored_rows, message, imported) or rejects on error.
 */
export async function uploadDynamicReportStream(files, options = {}, callbacks = {}) {
  const { onStart, onBatch, onDone, onError } = callbacks;
  const form = new FormData();
  const fileList = Array.isArray(files) ? files : (files ? [files] : []);
  fileList.forEach((file) => form.append('files', file));
  const params = new URLSearchParams();
  if (options.month) params.set('month', options.month);
  params.set('stream', 'true');
  if (options.autoAddApt !== false) params.set('auto_add_apt', 'true');
  if (options.defaultAptMinutes != null) params.set('default_apt_minutes', String(options.defaultAptMinutes));
  if (options.minutesPerDay != null) params.set('minutes_per_day', String(options.minutesPerDay));
  if (options.workingDays != null) params.set('working_days', String(options.workingDays));
  const url = `${API}/production/upload-dynamic-report?${params}`;
  const r = await fetch(url, { method: 'POST', body: form });
  if (!r.ok) {
    const err = await r.json().catch(() => ({ detail: r.statusText }));
    const msg = err.detail || r.statusText;
    onError?.(msg);
    throw new Error(msg);
  }
  if (!r.headers.get('content-type')?.includes('text/event-stream')) {
    const data = await r.json();
    onDone?.(data);
    return data;
  }
  const reader = r.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let result = null;

  function processLines(lines) {
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      if (line.startsWith('event: ')) {
        const eventType = line.slice(7).trim();
        const next = lines[i + 1];
        const dataStr = next?.startsWith('data: ') ? next.slice(5).trim() : '';
        i += 2;
        try {
          const data = dataStr ? JSON.parse(dataStr) : {};
          if (eventType === 'start') {
            onStart?.(data.total ?? 0);
          } else if (eventType === 'batch') {
            onBatch?.(Array.isArray(data) ? data : []);
          } else if (eventType === 'done') {
            result = data;
            onDone?.(data);
          } else if (eventType === 'error') {
            onError?.(data.detail || 'Unknown error');
            throw new Error(data.detail || 'Unknown error');
          }
        } catch (e) {
          if (e instanceof SyntaxError) { /* skip parse error for non-JSON */ }
          else throw e;
        }
      } else {
        i += 1;
      }
    }
  }

  while (true) {
    const { done, value } = await reader.read();
    if (value) buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';
    processLines(lines);
    if (done) break;
  }
  // Process any remaining buffer (last event can be in the final chunk)
  if (buffer.trim()) {
    processLines(buffer.split('\n'));
  }
  return result;
}
