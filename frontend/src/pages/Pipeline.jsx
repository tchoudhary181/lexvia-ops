import { useState, useEffect } from 'react'
import { getTasks, getAnalysts, getPipelineWorkload, updateTask } from '../api'

export default function Pipeline() {
  const [tasks, setTasks] = useState([])
  const [analysts, setAnalysts] = useState([])
  const [workload, setWorkload] = useState([])
  const [statusFilter, setStatusFilter] = useState('')
  const [assigning, setAssigning] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = (showLoading = true) => {
    if (showLoading) {
      setLoading(true)
      setError('')
    }
    Promise.all([
      getTasks({ status: statusFilter || undefined }).then(setTasks).catch((e) => setError(e.message)),
      getAnalysts().then(setAnalysts).catch(() => {}),
      getPipelineWorkload().then(setWorkload).catch(() => {}),
    ]).finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [statusFilter])

  const handleAssign = async (taskId, analystId) => {
    setAssigning(taskId)
    setError('')
    try {
      await updateTask(taskId, { assigned_to_id: analystId ? parseInt(analystId, 10) : null })
      load(false)
    } catch (e) {
      setError(e.message)
    }
    setAssigning(null)
  }

  const handleStatus = async (taskId, status) => {
    setAssigning(taskId)
    setError('')
    try {
      await updateTask(taskId, { status })
      load(false)
    } catch (e) {
      setError(e.message)
    }
    setAssigning(null)
  }

  const workloadMap = Object.fromEntries(workload.map((w) => [w.analyst_id, w.task_count]))
  const statusClass = (s) => (s && s.replace(/\s/g, '').toLowerCase()) || 'pending'

  if (loading) {
    return (
      <div className="page pipeline-loading">
        <div className="loading-screen">
          <div className="loading-spinner" />
          <p>Loading pipeline…</p>
        </div>
      </div>
    )
  }

  return (
    <div className="page">
      <h2>Module 2 — Pipeline / Allocation Dashboard</h2>
      <p className="desc">TL sees unassigned tasks, assigned tasks, status, deadlines, analyst workload. Assign with dropdown. No sheets.</p>
      {error && <p style={{ color: '#b91c1c' }}>{error}</p>}

      <div style={{ marginBottom: '1rem', display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
        <label>
          Filter by status
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} style={{ marginLeft: '0.5rem' }}>
            <option value="">All</option>
            <option value="Pending">Pending</option>
            <option value="Work in Progress">WIP</option>
            <option value="Delivered">Delivered</option>
            <option value="Non-Workable">Non-Workable</option>
            <option value="Not Delivered">Not Delivered</option>
          </select>
        </label>
      </div>

      <h3>Analyst workload (open tasks)</h3>
      <ul style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', listStyle: 'none', padding: 0 }}>
        {analysts.map((a) => (
          <li key={a.id}>
            {a.name} ({a.initials || '-'}): <strong>{workloadMap[a.id] ?? 0}</strong> tasks
          </li>
        ))}
      </ul>

      <h3>Tasks ({tasks.length})</h3>
      <div style={{ overflowX: 'auto' }}>
        <table>
          <thead>
            <tr>
              <th>Client</th>
              <th>Task type</th>
              <th>Task name</th>
              <th>Source</th>
              <th>Assigned to</th>
              <th>Status</th>
              <th>Delivery date</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {tasks.map((t) => (
              <tr key={t.id}>
                <td>{t.client_name}</td>
                <td>{t.task_type}</td>
                <td>{t.task_name}</td>
                <td>{t.source}</td>
                <td>
                  <select
                    value={t.assigned_to_id ?? ''}
                    onChange={(e) => handleAssign(t.id, e.target.value)}
                    disabled={assigning === t.id}
                  >
                    <option value="">— Unassigned —</option>
                    {analysts.map((a) => (
                      <option key={a.id} value={a.id}>{a.name} ({a.initials || a.id})</option>
                    ))}
                  </select>
                </td>
                <td><span className={`badge ${statusClass(t.status)}`}>{t.status}</span></td>
                <td>{t.delivery_date ? new Date(t.delivery_date).toLocaleDateString() : '—'}</td>
                <td>
                  <select
                    value={t.status}
                    onChange={(e) => handleStatus(t.id, e.target.value)}
                    disabled={assigning === t.id}
                    style={{ fontSize: '0.85rem' }}
                  >
                    <option value="Pending">Pending</option>
                    <option value="Work in Progress">WIP</option>
                    <option value="Delivered">Delivered</option>
                    <option value="Non-Workable">Non-Workable</option>
                    <option value="Not Delivered">Not Delivered</option>
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
