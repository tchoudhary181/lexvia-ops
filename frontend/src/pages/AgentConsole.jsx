import { useState, useEffect } from 'react'
import { getTasks, updateTask, getAnalysts } from '../api'

export default function AgentConsole() {
  const [analystId, setAnalystId] = useState('')
  const [analysts, setAnalysts] = useState([])
  const [tasks, setTasks] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    getAnalysts().then(setAnalysts).catch(() => {})
  }, [])

  useEffect(() => {
    if (!analystId) {
      setTasks([])
      return
    }
    getTasks({ assigned_to_id: parseInt(analystId, 10) }).then(setTasks).catch((e) => setError(e.message))
  }, [analystId])

  const setStatus = async (taskId, status) => {
    setError('')
    try {
      await updateTask(taskId, { status })
      setTasks((prev) => prev.map((t) => (t.id === taskId ? { ...t, status } : t)))
    } catch (e) {
      setError(e.message)
    }
  }

  const statusClass = (s) => (s && s.replace(/\s/g, '').toLowerCase()) || 'pending'
  const myTasks = tasks.filter((t) => t.status !== 'Delivered' && t.status !== 'Non-Workable')
  const delivered = tasks.filter((t) => t.status === 'Delivered')

  return (
    <div className="page">
      <h2>Module 3 — Agent Work Console</h2>
      <p className="desc">My tasks. Status: ✓ Delivered, ⏳ WIP, ❌ Non-workable. Updates sync instantly.</p>
      {error && <p style={{ color: '#b91c1c' }}>{error}</p>}

      <label style={{ marginBottom: '1rem', display: 'block' }}>
        I am:
        <select
          value={analystId}
          onChange={(e) => setAnalystId(e.target.value)}
          style={{ marginLeft: '0.5rem', minWidth: '200px' }}
        >
          <option value="">— Select analyst —</option>
          {analysts.map((a) => (
            <option key={a.id} value={a.id}>{a.name} ({a.initials || a.id})</option>
          ))}
        </select>
      </label>

      {!analystId && <p>Select your name to see your tasks.</p>}

      {analystId && (
        <>
          <h3>My open tasks ({myTasks.length})</h3>
          <p>Click a status to update.</p>
          <div style={{ overflowX: 'auto' }}>
            <table>
              <thead>
                <tr>
                  <th>Client</th>
                  <th>Task type</th>
                  <th>Task name</th>
                  <th>Status</th>
                  <th>Set status</th>
                </tr>
              </thead>
              <tbody>
                {myTasks.map((t) => (
                  <tr key={t.id}>
                    <td>{t.client_name}</td>
                    <td>{t.task_type}</td>
                    <td>{t.task_name}</td>
                    <td><span className={`badge ${statusClass(t.status)}`}>{t.status}</span></td>
                    <td>
                      <button type="button" className="primary" style={{ marginRight: '0.25rem' }} onClick={() => setStatus(t.id, 'Work in Progress')}>⏳ WIP</button>
                      <button type="button" style={{ marginRight: '0.25rem', background: '#d1fae5' }} onClick={() => setStatus(t.id, 'Delivered')}>✓ Delivered</button>
                      <button type="button" style={{ background: '#fef3c7' }} onClick={() => setStatus(t.id, 'Non-Workable')}>❌ Non-workable</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {myTasks.length === 0 && <p>No open tasks.</p>}

          <h3>Delivered ({delivered.length})</h3>
          <div style={{ overflowX: 'auto' }}>
            <table>
              <thead>
                <tr>
                  <th>Client</th>
                  <th>Task type</th>
                  <th>Task name</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {delivered.slice(0, 50).map((t) => (
                  <tr key={t.id}>
                    <td>{t.client_name}</td>
                    <td>{t.task_type}</td>
                    <td>{t.task_name}</td>
                    <td><span className="badge delivered">Delivered</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}
