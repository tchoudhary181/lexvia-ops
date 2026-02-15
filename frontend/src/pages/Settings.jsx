import { useState, useEffect } from 'react'
import { getAnalysts, createAnalyst, getAPT, createOrUpdateAPT, deleteAPT, deleteAllAPT } from '../api'

export default function Settings() {
  const [analysts, setAnalysts] = useState([])
  const [initials, setInitials] = useState('')
  const [apt, setApt] = useState([])
  const [aptTaskType, setAptTaskType] = useState('')
  const [aptMinutes, setAptMinutes] = useState(15)
  const [error, setError] = useState('')

  const loadAnalysts = () => getAnalysts().then(setAnalysts).catch((e) => setError(e.message))
  const loadApt = () => getAPT().then(setApt).catch(() => {})

  useEffect(() => {
    loadAnalysts()
    loadApt()
  }, [])

  const handleAddAnalyst = (e) => {
    e.preventDefault()
    setError('')
    createAnalyst({ initials: initials.trim() || null })
      .then(() => {
        setInitials('')
        loadAnalysts()
      })
      .catch((e) => setError(e.message))
  }

  const handleAddApt = (e) => {
    e.preventDefault()
    const taskType = aptTaskType.trim()
    if (!taskType) return
    setError('')
    createOrUpdateAPT({ task_type: taskType, minutes: Math.max(0, parseInt(aptMinutes, 10) || 0) })
      .then(() => {
        setAptTaskType('')
        setAptMinutes(15)
        loadApt()
      })
      .catch((e) => setError(e.message))
  }

  const handleDeleteApt = (id) => {
    if (!confirm('Remove this task type from APT?')) return
    setError('')
    deleteAPT(id).then(loadApt).catch((e) => setError(e.message))
  }

  const handleClearAllApt = () => {
    if (!confirm('Remove ALL APT entries? This cannot be undone.')) return
    setError('')
    deleteAllAPT().then(loadApt).catch((e) => setError(e.message))
  }

  return (
    <div className="page">
      <h2>Settings — Manage analysts</h2>
      <p className="desc">Add analysts so they can be assigned in Pipeline and appear in Agent Console and HR Dashboard. Use <strong>Initials</strong> to match the Analyst column in uploads; you can enter multiple comma-separated initials (e.g. <code>MAS, MS</code>) so all count as the same person.</p>
      {error && <p style={{ color: '#b91c1c' }}>{error}</p>}

      <form onSubmit={handleAddAnalyst} style={{ marginBottom: '1.5rem', display: 'flex', gap: '0.75rem', flexWrap: 'wrap', alignItems: 'flex-end' }}>
        <label>
          Initials
          <input type="text" value={initials} onChange={(e) => setInitials(e.target.value)} placeholder="e.g. MAS" style={{ marginLeft: '0.5rem', width: '80px' }} />
        </label>
        <button type="submit" className="primary">Add analyst</button>
      </form>

      <h3>Analysts ({analysts.length})</h3>
      <table>
        <thead>
          <tr>
            <th>ID</th>
            {/* <th>Name</th> */}
            <th>Initials</th>
          </tr>
        </thead>
        <tbody>
          {analysts.map((a) => (
            <tr key={a.id}>
              <td>{a.id}</td>
              {/* <td>{a.name}</td> */}
              <td>{a.initials ?? '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {analysts.length === 0 && <p>No analysts yet. Add one above.</p>}

      <h3 style={{ marginTop: '2rem' }}>APT (Average Processing Time)</h3>
      <p className="desc">Add task types and minutes per task. These must match the <strong>Tab</strong> column in your production report. HR Dashboard uses this to compute productivity minutes.</p>
      <form onSubmit={handleAddApt} style={{ marginBottom: '1rem', display: 'flex', gap: '0.75rem', flexWrap: 'wrap', alignItems: 'flex-end' }}>
        <label>
          Task type
          <input type="text" value={aptTaskType} onChange={(e) => setAptTaskType(e.target.value)} placeholder="e.g. Medical Records" style={{ marginLeft: '0.5rem', width: '160px' }} />
        </label>
        <label>
          Minutes/task
          <input type="number" min={0} value={aptMinutes} onChange={(e) => setAptMinutes(e.target.value)} style={{ marginLeft: '0.5rem', width: '70px' }} />
        </label>
        <button type="submit" className="primary">Add or update APT</button>
      </form>
      {apt.length > 0 && (
        <p style={{ marginBottom: '0.5rem' }}>
          <button type="button" className="button" onClick={handleClearAllApt} style={{ color: '#b91c1c' }}>
            Clear all APT entries
          </button>
        </p>
      )}
      <table>
        <thead>
          <tr>
            <th>Task type</th>
            <th>Minutes</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {apt.map((a) => (
            <tr key={a.id}>
              <td>{a.task_type}</td>
              <td>{a.minutes}</td>
              <td>
                <button type="button" className="link" onClick={() => handleDeleteApt(a.id)} style={{ color: '#b91c1c', fontSize: '0.9rem' }}>
                  Remove
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {apt.length === 0 && <p className="muted">No APT entries yet. Add task types that match your report’s Tab column.</p>}
    </div>
  )
}
