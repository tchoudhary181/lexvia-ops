import { useState, useEffect } from 'react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'
import {
  getHRProductivity,
  getAnalysts,
  uploadDynamicReport,
  getProduction,
  getWeeklyDistribution,
} from '../api'

export default function HRDashboard() {
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7))
  const [minutesPerDay, setMinutesPerDay] = useState(480)
  const [workingDays, setWorkingDays] = useState(22)
  const [data, setData] = useState([])
  const [analysts, setAnalysts] = useState([])
  const [weeklyData, setWeeklyData] = useState(null)
  const [detailAnalystId, setDetailAnalystId] = useState(null)
  const [detailTasks, setDetailTasks] = useState([])
  const [error, setError] = useState('')
  const [uploadMessage, setUploadMessage] = useState('')
  const [uploadRecordsCount, setUploadRecordsCount] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [uploadResult, setUploadResult] = useState(null)
  const [updateHRDashboard, setUpdateHRDashboard] = useState(true)

  useEffect(() => {
    getAnalysts().then(setAnalysts).catch(() => {})
  }, [])

  const loadProductivity = () => {
    setError('')
    getHRProductivity(month, minutesPerDay, workingDays)
      .then((res) => {
        setData(Array.isArray(res) ? res : (res.result || []))
      })
      .catch((e) => setError(e.message))
  }

  const loadWeeklyAndCharts = () => {
    getWeeklyDistribution(month).then(setWeeklyData).catch(() => setWeeklyData(null))
  }

  useEffect(() => {
    loadProductivity()
    loadWeeklyAndCharts()
  }, [month, minutesPerDay, workingDays])

  const openDetail = (analystId) => {
    setDetailAnalystId(analystId)
    setDetailTasks([])
    if (analystId != null) {
      getProduction(month, analystId).then(setDetailTasks).catch(() => setDetailTasks([]))
    }
  }

  const handleUpload = async (e) => {
    const fileList = e.target.files
    if (!fileList?.length) return
    const files = Array.from(fileList)
    setError('')
    setUploadMessage('')
    setUploadResult(null)
    setUploading(true)
    try {
      const options = updateHRDashboard ? { month, minutesPerDay, workingDays } : { minutesPerDay, workingDays }
      const res = await uploadDynamicReport(files, options)
      setUploadMessage(res.message || '')
      setUploadRecordsCount(res.records_count ?? null)
      setUploadResult({
        aggregated_csv: res.aggregated_csv,
        analyst_summary_csv: res.analyst_summary_csv,
        pivot_csv: res.pivot_csv,
      })
      if ((res.records_count ?? 0) > 0 && res.productivity_result?.length > 0) {
        setData(res.productivity_result)
        if (res.weekly_distribution) setWeeklyData(res.weekly_distribution)
      }
      if (res.imported > 0) {
        loadProductivity()
        loadWeeklyAndCharts()
      }
    } catch (err) {
      setError(err.message)
    }
    setUploading(false)
    e.target.value = ''
  }

  const downloadCsv = (content, filename) => {
    if (!content) return
    const blob = new Blob([content], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
    URL.revokeObjectURL(url)
  }

  const analystMap = Object.fromEntries(analysts.map((a) => [a.id, a.name || a.initials || `ID ${a.id}`]))
  const pctClass = (pct) => (pct < 80 ? '#b91c1c' : pct >= 100 ? '#047857' : '#64748b')

  return (
    <div className="page">
      <h2>Module 5 — HR Productivity Engine</h2>
      <p className="desc">Analyst productivity and utilization %. Zero counting.</p>
      {error && <p style={{ color: '#b91c1c' }}>{error}</p>}

      <div style={{ marginBottom: '1rem', display: 'flex', gap: '1rem', flexWrap: 'wrap', alignItems: 'center' }}>
        <label>
          Month
          <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} style={{ marginLeft: '0.5rem' }} />
        </label>
        <label>
          Minutes/day
          <input type="number" value={minutesPerDay} onChange={(e) => setMinutesPerDay(Number(e.target.value))} style={{ marginLeft: '0.5rem', width: '80px' }} />
        </label>
        <label>
          Working days/month
          <input type="number" value={workingDays} onChange={(e) => setWorkingDays(Number(e.target.value))} style={{ marginLeft: '0.5rem', width: '80px' }} />
        </label>
      </div>

      <div className="muted" style={{ marginBottom: '1rem', padding: '1rem', background: '#f0fdf4', borderRadius: 8, border: '1px solid #bbf7d0' }}>
        <h4 style={{ margin: '0 0 0.5rem 0' }}>Upload Production Report</h4>
        <p style={{ margin: '0 0 0.5rem 0', fontSize: '0.9rem' }}>
          Upload one or more Excel files from any firm. We auto-detect analyst, task, and date columns in every sheet and generate aggregated CSVs. Check the box below to also update the Analyst productivity table and weekly distribution for the selected month.
        </p>
        <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.5rem', marginRight: '1rem' }}>
          <input type="checkbox" checked={updateHRDashboard} onChange={(e) => setUpdateHRDashboard(e.target.checked)} />
          Update HR Dashboard for selected month ({month})
        </label>
        <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.5rem', marginRight: '1rem' }}>
          <input type="file" accept=".xlsx,.xls" multiple onChange={handleUpload} disabled={uploading} />
          {uploading ? 'Processing…' : 'Choose one or more Excel files'}
        </label>
        {uploadMessage && (
          <p
            style={{
              margin: '0.5rem 0 0 0',
              color: (uploadRecordsCount ?? 0) > 0 ? '#047857' : '#b45309',
              fontWeight: 500,
            }}
          >
            {uploadMessage}
          </p>
        )}
        {uploadResult && (uploadRecordsCount ?? 0) > 0 && (
          <div style={{ marginTop: '0.75rem', display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
            <button type="button" className="button" onClick={() => downloadCsv(uploadResult.aggregated_csv, 'aggregated_dashboard.csv')}>
              Download aggregated (Analyst × Task × Count)
            </button>
            <button type="button" className="button" onClick={() => downloadCsv(uploadResult.analyst_summary_csv, 'analyst_summary.csv')}>
              Download analyst summary
            </button>
            {uploadResult.pivot_csv && (
              <button type="button" className="button" onClick={() => downloadCsv(uploadResult.pivot_csv, 'pivot_dashboard.csv')}>
                Download pivot
              </button>
            )}
          </div>
        )}
      </div>

      <h3>Analyst productivity</h3>
      <p>Utilization % = (Total minutes produced / Minutes available) × 100. Red &lt; 80%, green ≥ 100%. Click <strong>View detail</strong> to see which tasks each analyst worked on.</p>
      <table>
        <thead>
          <tr>
            <th>Analyst</th>
            <th>Total volume</th>
            <th>Total minutes produced</th>
            <th>Minutes available</th>
            <th>Utilization %</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {data.map((r) => (
            <tr key={r.analyst_id ?? r.analyst_name ?? r.total_volume}>
              <td>{analystMap[r.analyst_id] ?? r.analyst_name ?? `ID ${r.analyst_id}`}</td>
              <td>{r.total_volume}</td>
              <td>{r.total_minutes}</td>
              <td>{r.minutes_available}</td>
              <td style={{ color: pctClass(r.utilization_pct), fontWeight: 600 }}>{r.utilization_pct}%</td>
              <td>
                {r.analyst_id != null ? (
                  <button type="button" className="link" onClick={() => openDetail(r.analyst_id)} style={{ fontSize: '0.9rem' }}>
                    View detail
                  </button>
                ) : (
                  <span className="muted">—</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {data.length === 0 && <p className="muted">No production data for this month. Upload a Production Report above and check &quot;Update HR Dashboard for selected month&quot; to generate Analyst productivity and weekly distribution.</p>}

      {detailAnalystId != null && (
        <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.4)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 100 }} onClick={() => setDetailAnalystId(null)}>
          <div style={{ background: '#fff', borderRadius: 12, maxWidth: '90vw', maxHeight: '85vh', overflow: 'auto', padding: '1.5rem', boxShadow: '0 20px 50px rgba(0,0,0,0.2)' }} onClick={(e) => e.stopPropagation()}>
            <h4 style={{ margin: '0 0 1rem 0' }}>Tasks — {analystMap[detailAnalystId] ?? `ID ${detailAnalystId}`} ({month})</h4>
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Client</th>
                  <th>Task type</th>
                  <th>Volume</th>
                </tr>
              </thead>
              <tbody>
                {detailTasks.map((t) => (
                  <tr key={t.id}>
                    <td>{typeof t.entry_date === 'string' ? t.entry_date.slice(0, 10) : t.entry_date}</td>
                    <td>{t.client_name || '—'}</td>
                    <td>{t.task_type}</td>
                    <td>{t.volume}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {detailTasks.length === 0 && <p className="muted">Loading… or no tasks for this analyst in this month.</p>}
            <button type="button" style={{ marginTop: '1rem' }} onClick={() => setDetailAnalystId(null)}>Close</button>
          </div>
        </div>
      )}

      {weeklyData && weeklyData.weeks?.length > 0 && data.length > 0 && (
        <>
          <h3 style={{ marginTop: '2rem' }}>Weekly distribution — {weeklyData.month || month}</h3>
          <p className="muted">Volume by week: Week 1 (days 1–7), Week 2 (8–15), Week 3 (16–23), Week 4 (24–31).</p>
          <div style={{ overflowX: 'auto', marginBottom: '1rem' }}>
            <table>
              <thead>
                <tr>
                  <th>Analyst</th>
                  {weeklyData.week_labels?.map((l, i) => (
                    <th key={i}>{l}</th>
                  ))}
                  <th>Total</th>
                </tr>
              </thead>
              <tbody>
                {data.map((r) => {
                  const key = r.analyst_id ?? r.analyst_name
                  const weeks = weeklyData.by_analyst_weeks?.[String(key)] || weeklyData.by_analyst_weeks?.[r.analyst_id] || [0, 0, 0, 0]
                  const total = Array.isArray(weeks) ? weeks.reduce((a, b) => a + b, 0) : 0
                  return (
                    <tr key={key ?? r.total_volume}>
                      <td>{analystMap[r.analyst_id] ?? r.analyst_name ?? '—'}</td>
                      {(Array.isArray(weeks) ? weeks : [0, 0, 0, 0]).map((v, i) => (
                        <td key={i}>{v}</td>
                      ))}
                      <td><strong>{total}</strong></td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </>
      )}

      {weeklyData?.weeks?.length > 0 && (
        <>
          <h3 style={{ marginTop: '2rem' }}>Charts</h3>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '2rem', marginBottom: '2rem' }}>
            <div style={{ width: '100%', maxWidth: 520, height: 280 }}>
              <h4 style={{ margin: '0 0 0.5rem 0', fontSize: '1rem' }}>Week-wise distribution</h4>
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={weeklyData.weeks.map((w) => ({ name: w.label, volume: w.total }))} margin={{ top: 8, right: 8, left: 8, bottom: 8 }}>
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis />
                  <Tooltip />
                  <Bar dataKey="volume" fill="#3b82f6" name="Tasks" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
