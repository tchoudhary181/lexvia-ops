import { useState, useEffect } from 'react'
import * as XLSX from 'xlsx'
import { createTask, bulkCreateTasks, getTasks, getAPT } from '../api'

// Normalize header name for column mapping (Cloudlex-style and generic)
function colIndex(headers, ...names) {
  const lower = (s) => (s || '').toString().trim().toLowerCase()
  for (const n of names) {
    const i = headers.findIndex((h) => lower(h).includes(lower(n)))
    if (i >= 0) return i
  }
  return -1
}

// Parse CSV text to array of arrays (rows)
function parseCSV(text) {
  const lines = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean)
  if (lines.length === 0) return []
  return lines.map((line) => {
    const out = []
    let inQuotes = false
    let cell = ''
    for (let i = 0; i < line.length; i++) {
      const c = line[i]
      if (c === '"') {
        inQuotes = !inQuotes
      } else if ((c === ',' || c === '\t') && !inQuotes) {
        out.push(cell.trim())
        cell = ''
      } else {
        cell += c
      }
    }
    out.push(cell.trim())
    return out
  })
}

// Build task objects from rows; first row can be header
function rowsToTasks(rows) {
  if (rows.length === 0) return []
  const first = rows[0].map((c) => (c ?? '').toString().trim())
  const isHeader = /client|task|matter|due|file|index/i.test(first[0] + first[1] + first[2])
  const dataRows = isHeader ? rows.slice(1) : rows
  const headers = isHeader ? first : null
  const tasks = []
  for (const row of dataRows) {
    const cells = row.map((c) => (c ?? '').toString().trim())
    const client = headers
      ? (cells[colIndex(first, 'client', "client's name", 'client name')] ?? cells[0])
      : cells[0]
    const taskType = headers
      ? (cells[colIndex(first, 'task type', 'type')] ?? cells[1])
      : cells[1]
    const taskName = headers
      ? (cells[colIndex(first, 'task name', 'matter name', 'description', 'file #', 'index #')] ?? cells[2])
      : cells[2]
    const dueStr = headers
      ? (cells[colIndex(first, 'due date', 'due')] ?? cells[3])
      : cells[3]
    let due_date = null
    if (dueStr) {
      const d = new Date(dueStr)
      if (!Number.isNaN(d.getTime())) due_date = d.toISOString().slice(0, 10)
    }
    tasks.push({
      client_name: client || 'Unknown',
      task_type: taskType || 'General',
      task_name: taskName || '-',
      due_date: due_date || undefined,
    })
  }
  return tasks.filter((t) => t.client_name && t.client_name !== 'Unknown')
}

export default function TaskIntake() {
  const [tasks, setTasks] = useState([])
  const [aptTypes, setAptTypes] = useState([])
  const [client, setClient] = useState('')
  const [taskType, setTaskType] = useState('')
  const [taskName, setTaskName] = useState('')
  const [source, setSource] = useState('Manual')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [uploading, setUploading] = useState(false)

  const load = () => getTasks().then(setTasks).catch((e) => setError(e.message))

  useEffect(() => { load() }, [])
  useEffect(() => {
    getAPT().then((list) => setAptTypes(list.map((a) => a.task_type))).catch(() => {})
  }, [])

  const handleAdd = async (e) => {
    e.preventDefault()
    setError('')
    if (!client.trim() || !taskType.trim()) return
    try {
      await createTask({
        client_name: client.trim(),
        task_type: taskType.trim(),
        task_name: taskName.trim() || '-',
        source,
      })
      setClient(''); setTaskType(''); setTaskName('')
      setMessage('Task added.')
      load()
    } catch (e) {
      setError(e.message)
    }
  }

  const handleBulkPaste = async (e) => {
    e.preventDefault()
    const text = e.target.paste.value
    if (!text.trim()) return
    const lines = text.split(/\n/).map((l) => l.trim()).filter(Boolean)
    const items = lines.map((line) => {
      const [c = '', t = '', n = ''] = line.split(/[\t,]/).map((s) => s.trim())
      return { client_name: c || 'Unknown', task_type: t || 'General', task_name: n || '-' }
    })
    setError('')
    try {
      const res = await bulkCreateTasks(items, 'Cloudlex')
      setMessage(`Imported ${res.created} tasks.`)
      e.target.reset()
      load()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setError('')
    setMessage('')
    setUploading(true)
    try {
      let rows = []
      const name = (file.name || '').toLowerCase()
      if (name.endsWith('.csv')) {
        const text = await file.text()
        rows = parseCSV(text)
      } else if (name.endsWith('.xlsx') || name.endsWith('.xls')) {
        const ab = await file.arrayBuffer()
        const wb = XLSX.read(ab, { type: 'array', raw: true })
        const sheet = wb.Sheets[wb.SheetNames[0]]
        rows = XLSX.utils.sheet_to_json(sheet, { header: 1, defval: '' })
      } else {
        setError('Use .csv or .xlsx / .xls')
        setUploading(false)
        e.target.value = ''
        return
      }
      const items = rowsToTasks(rows)
      if (items.length === 0) {
        setError('No valid rows found. Ensure columns: Client, Task type, Task name (and optional Due date).')
        setUploading(false)
        e.target.value = ''
        return
      }
      const res = await bulkCreateTasks(items, 'Cloudlex')
      setMessage(`Uploaded ${file.name}: ${res.created} tasks imported.`)
      load()
    } catch (err) {
      setError(err.message || 'Upload failed')
    }
    setUploading(false)
    e.target.value = ''
  }

  const statusClass = (s) => (s && s.replace(/\s/g, '').toLowerCase()) || 'pending'

  return (
    <div className="page">
      <h2>Module 1 — Task Intake Engine</h2>
      <p className="desc">Cron email → parser → task DB. Client emails → parser → task DB. Manual add → form. Central Task Database.</p>
      {error && <p style={{ color: '#b91c1c' }}>{error}</p>}
      {message && <p style={{ color: '#047857' }}>{message}</p>}

      <form onSubmit={handleAdd} style={{ marginBottom: '1.5rem' }}>
        <h3>Add task manually</h3>
        <p className="muted" style={{ marginBottom: '0.5rem' }}>Use a task type from the list below so HR productivity (APT) is calculated correctly.</p>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', alignItems: 'flex-end' }}>
          <input placeholder="Client name" value={client} onChange={(e) => setClient(e.target.value)} />
          {aptTypes.length > 0 ? (
            <select value={taskType} onChange={(e) => setTaskType(e.target.value)} required>
              <option value="">— Task type —</option>
              {aptTypes.map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          ) : (
            <input placeholder="Task type (match APT in HR Dashboard)" value={taskType} onChange={(e) => setTaskType(e.target.value)} />
          )}
          <input placeholder="Task name / ID" value={taskName} onChange={(e) => setTaskName(e.target.value)} />
          <select value={source} onChange={(e) => setSource(e.target.value)}>
            <option value="Manual">Manual</option>
            <option value="Cloudlex">Cloudlex</option>
            <option value="Email">Email</option>
          </select>
          <button type="submit" className="primary">Add task</button>
        </div>
      </form>

      <form onSubmit={handleBulkPaste} style={{ marginBottom: '1.5rem' }}>
        <h3>Bulk paste (Client, Task type, Task name per line)</h3>
        <p className="muted" style={{ marginBottom: '0.5rem' }}>Use exact APT task types (e.g. Cloudlex Indexing, Hyperlinking) so HR productivity counts correctly.</p>
        <textarea name="paste" rows={5} style={{ width: '100%', marginBottom: '0.5rem' }} placeholder="Paste CSV or tab-separated lines..." />
        <button type="submit" className="primary">Import to task DB</button>
      </form>

      <div style={{ marginBottom: '1.5rem' }}>
        <h3>Upload CSV or XLSX</h3>
        <p className="desc" style={{ marginBottom: '0.5rem' }}>First row can be headers (e.g. Client&apos;s Name, Task Type, Task Name, Due Date). Supports Cloudlex-style column names.</p>
        <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.5rem' }}>
          <input type="file" accept=".csv,.xlsx,.xls" onChange={handleFileUpload} disabled={uploading} />
          {uploading ? 'Importing…' : 'Choose file'}
        </label>
      </div>

      <h3>All tasks ({tasks.length})</h3>
      <div style={{ overflowX: 'auto' }}>
        <table>
          <thead>
            <tr>
              <th>Client</th>
              <th>Task type</th>
              <th>Task name</th>
              <th>Source</th>
              <th>Status</th>
              <th>Added</th>
            </tr>
          </thead>
          <tbody>
            {tasks.slice(0, 100).map((t) => (
              <tr key={t.id}>
                <td>{t.client_name}</td>
                <td>{t.task_type}</td>
                <td>{t.task_name}</td>
                <td>{t.source}</td>
                <td><span className={`badge ${statusClass(t.status)}`}>{t.status}</span></td>
                <td>{t.created_at && new Date(t.created_at).toLocaleDateString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {tasks.length > 100 && <p>Showing first 100. Use Pipeline to filter and see more.</p>}
    </div>
  )
}
