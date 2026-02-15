import { useState } from 'react'
import { getDailyStatusReport, getMonthlyProductionReport, getMonthlyProductionExportUrl } from '../api'

export default function Reports() {
  const [reportType, setReportType] = useState('daily')
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10))
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7))
  const [clientName, setClientName] = useState('')
  const [dailyData, setDailyData] = useState([])
  const [monthlyData, setMonthlyData] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [hasRun, setHasRun] = useState(false)

  const runReport = () => {
    setError('')
    setLoading(true)
    setHasRun(true)
    if (reportType === 'daily') {
      getDailyStatusReport(date, clientName || undefined)
        .then(setDailyData)
        .catch((e) => setError(e.message))
        .finally(() => setLoading(false))
    } else {
      getMonthlyProductionReport(month, clientName || undefined)
        .then(setMonthlyData)
        .catch((e) => setError(e.message))
        .finally(() => setLoading(false))
    }
  }

  const exportMonthly = () => {
    window.open(getMonthlyProductionExportUrl(month), '_blank')
  }

  return (
    <div className="page">
      <h2>Module 4 — Auto Reporting Engine</h2>
      <p className="desc">Daily Status Report: client → task count → delivery status. Monthly Production Report: client → analyst → task totals. Export Excel.</p>
      {error && <p style={{ color: '#b91c1c' }}>{error}</p>}

      <div style={{ marginBottom: '1rem', display: 'flex', gap: '1rem', flexWrap: 'wrap', alignItems: 'center' }}>
        <label>
          Report type
          <select value={reportType} onChange={(e) => setReportType(e.target.value)} style={{ marginLeft: '0.5rem' }}>
            <option value="daily">Daily status</option>
            <option value="monthly">Monthly production</option>
          </select>
        </label>
        {reportType === 'daily' && (
          <label>
            Date
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)} style={{ marginLeft: '0.5rem' }} />
          </label>
        )}
        {reportType === 'monthly' && (
          <label>
            Month
            <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} style={{ marginLeft: '0.5rem' }} />
          </label>
        )}
        <label>
          Client (optional)
          <input type="text" value={clientName} onChange={(e) => setClientName(e.target.value)} placeholder="Filter by client" style={{ marginLeft: '0.5rem', width: '180px' }} />
        </label>
        <button type="button" className="primary" onClick={runReport} disabled={loading}>
          {loading ? 'Loading…' : 'Run report'}
        </button>
        {reportType === 'monthly' && (
          <button type="button" className="primary" onClick={exportMonthly}>Export to Excel</button>
        )}
      </div>

      {reportType === 'daily' && (
        <>
          <h3>Daily status — {date}</h3>
          {!hasRun && <p className="muted">Select date and optional client, then click Run report.</p>}
          {hasRun && dailyData.length === 0 && !loading && <p className="muted">No data for this date. Daily report shows tasks by delivery date; add delivery dates on Pipeline or Agent Console.</p>}
          <table>
            <thead>
              <tr>
                <th>Client</th>
                <th>Status</th>
                <th>Count</th>
              </tr>
            </thead>
            <tbody>
              {dailyData.map((r, i) => (
                <tr key={i}>
                  <td>{r.client_name}</td>
                  <td>{r.status}</td>
                  <td>{r.count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      {reportType === 'monthly' && (
        <>
          <h3>Monthly production — {month}</h3>
          {!hasRun && <p className="muted">Select month and optional client, then click Run report.</p>}
          {hasRun && monthlyData.length === 0 && !loading && <p className="muted">No data for this month. Monthly report shows delivered tasks; mark tasks as Delivered and set delivery date in Pipeline or Agent Console.</p>}
          <table>
            <thead>
              <tr>
                <th>Client</th>
                <th>Analyst ID</th>
                <th>Task type</th>
                <th>Count</th>
              </tr>
            </thead>
            <tbody>
              {monthlyData.map((r, i) => (
                <tr key={i}>
                  <td>{r.client_name}</td>
                  <td>{r.analyst_id}</td>
                  <td>{r.task_type}</td>
                  <td>{r.count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </div>
  )
}
