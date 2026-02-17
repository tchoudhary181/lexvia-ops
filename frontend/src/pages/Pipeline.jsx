import { useState, useEffect } from 'react'
import { getTasks, getAnalysts, getPipelineWorkload, updateTask } from '../api'

export default function Pipeline() {
  const [tasks, setTasks] = useState([])
  const [analysts, setAnalysts] = useState([])
  const [workload, setWorkload] = useState([])
  const [statusFilter, setStatusFilter] = useState('')
  const [sourceFilter, setSourceFilter] = useState('')
  const [selectedTaskIds, setSelectedTaskIds] = useState(new Set())
  const [bulkAnalystId, setBulkAnalystId] = useState('')
  const [assigning, setAssigning] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = (showLoading = true) => {
    if (showLoading) {
      setLoading(true)
      setError('')
    }
    Promise.all([
      getTasks({
        status: statusFilter || undefined,
        source: sourceFilter || undefined,
      }).then(setTasks).catch((e) => setError(e.message)),
      getAnalysts().then(setAnalysts).catch(() => {}),
      getPipelineWorkload().then(setWorkload).catch(() => {}),
    ]).finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [statusFilter, sourceFilter])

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

  const handleSourceChange = async (taskId, source) => {
    setAssigning(taskId)
    setError('')
    try {
      await updateTask(taskId, { source })
      setTasks((prev) => prev.map((t) => (t.id === taskId ? { ...t, source } : t)))
    } catch (e) {
      setError(e.message)
    }
    setAssigning(null)
  }

  const toggleTaskSelection = (taskId) => {
    setSelectedTaskIds((prev) => {
      const next = new Set(prev)
      if (next.has(taskId)) next.delete(taskId)
      else next.add(taskId)
      return next
    })
  }

  const toggleSelectAll = () => {
    if (selectedTaskIds.size === tasks.length) {
      setSelectedTaskIds(new Set())
    } else {
      setSelectedTaskIds(new Set(tasks.map((t) => t.id)))
    }
  }

  const handleBulkAssign = async () => {
    const analystId = bulkAnalystId ? parseInt(bulkAnalystId, 10) : null
    const ids = Array.from(selectedTaskIds)
    if (ids.length === 0) return
    setError('')
    const idSet = new Set(ids)
    setTasks((prev) =>
      prev.map((t) => (idSet.has(t.id) ? { ...t, assigned_to_id: analystId } : t))
    )
    setSelectedTaskIds(new Set())
    setAssigning(null)
    try {
      await Promise.all(ids.map((taskId) => updateTask(taskId, { assigned_to_id: analystId })))
      load(false)
    } catch (e) {
      setError(e.message)
      load(false)
    }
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
            <option value="Assigned">Assigned</option>
            <option value="In Progress">In Progress</option>
            <option value="Delivered">Delivered</option>
            <option value="Non-Workable">Non-Workable</option>
            <option value="Reassigned">Reassigned</option>
            <option value="Not Delivered">Not Delivered</option>
          </select>
        </label>
        <label>
          Filter by source
          <select value={sourceFilter} onChange={(e) => setSourceFilter(e.target.value)} style={{ marginLeft: '0.5rem' }}>
            <option value="">All</option>
            <option value="Manual">Manual</option>
            <option value="Cloudlex">Cloudlex</option>
            <option value="Cron">Cron</option>
            <option value="CSV">CSV</option>
            <option value="Email">Email</option>
            <option value="Support">Support</option>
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

      {selectedTaskIds.size > 0 && (
        <div style={{ marginBottom: '1rem', padding: '0.75rem 1rem', background: '#eff6ff', borderRadius: 8, display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
          <span><strong>{selectedTaskIds.size}</strong> task(s) selected</span>
          <select
            value={bulkAnalystId}
            onChange={(e) => setBulkAnalystId(e.target.value)}
            disabled={assigning === 'bulk'}
            style={{ minWidth: 180 }}
          >
            <option value="">— Select analyst —</option>
            {analysts.map((a) => (
              <option key={a.id} value={a.id}>{a.name} ({a.initials || a.id})</option>
            ))}
          </select>
          <button
            type="button"
            className="primary"
            onClick={handleBulkAssign}
            disabled={assigning === 'bulk' || !bulkAnalystId}
          >
            {assigning === 'bulk' ? 'Assigning…' : 'Assign selected to analyst'}
          </button>
          <button type="button" className="button" onClick={() => setSelectedTaskIds(new Set())}>
            Clear selection
          </button>
        </div>
      )}

      <h3>Tasks ({tasks.length})</h3>
      <div style={{ overflowX: 'auto' }}>
        <table>
          <thead>
            <tr>
              <th style={{ width: 44 }}>
                <input
                  type="checkbox"
                  checked={tasks.length > 0 && selectedTaskIds.size === tasks.length}
                  onChange={toggleSelectAll}
                  title="Select all"
                />
              </th>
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
                <td>
                  <input
                    type="checkbox"
                    checked={selectedTaskIds.has(t.id)}
                    onChange={() => toggleTaskSelection(t.id)}
                    disabled={assigning === t.id}
                  />
                </td>
                <td>{t.client_name}</td>
                <td>{t.task_type}</td>
                <td>{t.task_name}</td>
                <td>
                  <select
                    value={t.source ?? 'Manual'}
                    onChange={(e) => handleSourceChange(t.id, e.target.value)}
                    disabled={assigning === t.id}
                    style={{ fontSize: '0.85rem', minWidth: 100 }}
                    title="Task source"
                  >
                    <option value="Manual">Manual</option>
                    <option value="Cloudlex">Cloudlex</option>
                    <option value="Cron">Cron</option>
                    <option value="CSV">CSV</option>
                    <option value="Email">Email</option>
                    <option value="Support">Support</option>
                  </select>
                </td>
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
                    <option value="Assigned">Assigned</option>
                    <option value="In Progress">In Progress</option>
                    <option value="Delivered">Delivered</option>
                    <option value="Non-Workable">Non-Workable</option>
                    <option value="Reassigned">Reassigned</option>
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
