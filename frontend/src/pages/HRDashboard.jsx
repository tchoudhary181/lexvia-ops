import { useState, useEffect } from 'react'
import { uploadDynamicReport, uploadDynamicReportStream, getProduction } from '../api'

export default function HRDashboard() {
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7))
  const [minutesPerDay, setMinutesPerDay] = useState(480)
  const [workingDays, setWorkingDays] = useState(22)
  const [error, setError] = useState('')
  const [uploadMessage, setUploadMessage] = useState('')
  const [uploadRecordsCount, setUploadRecordsCount] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [uploadResult, setUploadResult] = useState(null)
  const [productionEntries, setProductionEntries] = useState([])
  const [ingestingRows, setIngestingRows] = useState([])
  const [ingestingTotal, setIngestingTotal] = useState(null)

  const loadProductionEntries = () => {
    getProduction(month).then(setProductionEntries).catch(() => setProductionEntries([]))
  }

  useEffect(() => {
    loadProductionEntries()
  }, [month])

  const handleUpload = async (e) => {
    const fileList = e.target.files
    if (!fileList?.length) return
    const files = Array.from(fileList)
    setError('')
    setUploadMessage('')
    setUploadResult(null)
    setIngestingRows([])
    setIngestingTotal(null)
    setUploading(true)
    try {
      const options = { month, minutesPerDay, workingDays }
      if (month) {
        await uploadDynamicReportStream(files, options, {
          onStart: (total) => {
            setIngestingTotal(total)
            setIngestingRows([])
          },
          onBatch: (rows) => {
            setIngestingRows((prev) => [...prev, ...rows])
          },
          onDone: (data) => {
            const imported = data.imported ?? 0
            const msg = data.message || data.diagnostic || `Imported ${imported} production entries.`
            setUploadMessage(msg)
            setUploadRecordsCount(data.imported ?? 0)
            setProductionEntries(data.stored_rows || [])
            setUploadResult({ stored_fields: [], stored_rows: data.stored_rows || [], imported: data.imported ?? 0 })
            setIngestingRows([])
            setIngestingTotal(null)
          },
          onError: (detail) => {
            setError(detail)
            setIngestingRows([])
            setIngestingTotal(null)
          },
        })
      } else {
        const res = await uploadDynamicReport(files, options)
        setUploadMessage(res.message || res.diagnostic || `Imported ${res.imported ?? 0} production entries.`)
        setUploadRecordsCount(res.records_count ?? null)
        setUploadResult({
          stored_fields: res.stored_fields,
          stored_rows: res.stored_rows,
          imported: res.imported,
        })
        if (Array.isArray(res.stored_rows)) {
          setProductionEntries(res.stored_rows)
        } else {
          loadProductionEntries()
        }
      }
    } catch (err) {
      setError(err.message)
      setIngestingRows([])
      setIngestingTotal(null)
    }
    setUploading(false)
    e.target.value = ''
  }

  return (
    <div className="page">
      <h2>Module 5 - HR Productivity Engine</h2>
      {/* <p className="desc">Analyst productivity and utilization %. Zero counting.</p> */}
      <p className="muted" style={{ marginTop: '-0.5rem', marginBottom: '0.5rem' }}>
        <a href="#production-entries-table" style={{ fontSize: '0.9rem' }}>Jump to Database table &amp; values</a>
      </p>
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
          Upload one or more Excel files from any firm. We auto-detect analyst, task, and date columns in every sheet. Rows are imported into the database for the selected month above.
        </p>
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

        {uploading && (ingestingRows.length > 0 || ingestingTotal != null) && (
          <div style={{ marginTop: '1rem', padding: '1rem', background: '#eff6ff', borderRadius: 8, border: '1px solid #93c5fd' }}>
            <h4 style={{ margin: '0 0 0.5rem 0', fontSize: '1rem' }}>
              Ingesting… {ingestingRows.length}{ingestingTotal != null ? ` / ${ingestingTotal}` : ''} rows
            </h4>
            <div style={{ overflowX: 'auto', maxHeight: 320, overflowY: 'auto' }}>
              <table style={{ fontSize: '0.85rem', width: '100%', minWidth: 620 }}>
                <thead>
                  <tr>
                    <th style={{ textAlign: 'left' }}>entry_date</th>
                    <th style={{ textAlign: 'left' }}>client_name</th>
                    <th style={{ textAlign: 'left' }}>task_type</th>
                    <th style={{ textAlign: 'left' }}>analyst_id</th>
                    <th style={{ textAlign: 'left' }}>volume</th>
                    <th style={{ textAlign: 'left' }}>extra_data</th>
                  </tr>
                </thead>
                <tbody>
                  {ingestingRows.map((row, idx) => (
                    <tr key={idx}>
                      <td>{typeof row.entry_date === 'string' ? row.entry_date.slice(0, 10) : row.entry_date ?? '—'}</td>
                      <td>{row.client_name ?? '—'}</td>
                      <td>{row.task_type ?? '—'}</td>
                      <td>{row.analyst_id ?? '—'}</td>
                      <td>{row.volume ?? '—'}</td>
                      <td style={{ maxWidth: 160, overflow: 'hidden', textOverflow: 'ellipsis' }}>
                        {row.extra_data && Object.keys(row.extra_data).length > 0
                          ? `{ ${Object.keys(row.extra_data).join(', ')} }`
                          : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      <section id="production-entries-table" style={{ marginBottom: '2rem', padding: '1.25rem', background: '#f8fafc', borderRadius: 8, border: '1px solid #e2e8f0', scrollMarginTop: '1rem' }}>
        <h3 style={{ margin: '0 0 0.5rem 0' }}>Database table: production_entries</h3>
        <p className="muted" style={{ margin: '0 0 1rem 0', fontSize: '0.9rem' }}>
          Uploaded report rows are stored in this table. All report columns except comment go into these fields or <code>extra_data</code>.
        </p>
        <table style={{ fontSize: '0.9rem', width: '100%', maxWidth: 600, marginBottom: '1.5rem' }}>
          <thead>
            <tr>
              <th style={{ textAlign: 'left' }}>Column</th>
              <th style={{ textAlign: 'left' }}>Type</th>
              <th style={{ textAlign: 'left' }}>Description</th>
            </tr>
          </thead>
          <tbody>
            <tr><td><code>id</code></td><td>integer</td><td className="muted">Primary key (auto)</td></tr>
            <tr><td><code>entry_date</code></td><td>date</td><td className="muted">Date from report or first day of month</td></tr>
            <tr><td><code>client_name</code></td><td>string</td><td className="muted">Firm/client name from report</td></tr>
            <tr><td><code>task_type</code></td><td>string</td><td className="muted">Task/activity type from report</td></tr>
            <tr><td><code>analyst_id</code></td><td>integer (nullable)</td><td className="muted">Resolved from analyst column when matched; NULL if unmatched</td></tr>
            <tr><td><code>volume</code></td><td>integer</td><td className="muted">Count/volume from report</td></tr>
            <tr><td><code>extra_data</code></td><td>JSON</td><td className="muted">All other report columns (except comment/comments/notes/remarks)</td></tr>
          </tbody>
        </table>

        <h4 style={{ margin: '0 0 0.5rem 0', fontSize: '1rem' }}>Values stored in DB ({month})</h4>
        <p className="muted" style={{ margin: '0 0 0.75rem 0', fontSize: '0.85rem' }}>
          Rows currently in production_entries for the selected month.
        </p>
        <div style={{ overflowX: 'auto', maxHeight: 360, overflowY: 'auto' }}>
          <table style={{ fontSize: '0.85rem', width: '100%', minWidth: 620 }}>
            <thead>
              <tr>
                <th style={{ textAlign: 'left' }}>id</th>
                <th style={{ textAlign: 'left' }}>entry_date</th>
                <th style={{ textAlign: 'left' }}>client_name</th>
                <th style={{ textAlign: 'left' }}>task_type</th>
                <th style={{ textAlign: 'left' }}>analyst_id</th>
                <th style={{ textAlign: 'left' }}>volume</th>
                <th style={{ textAlign: 'left' }}>extra_data</th>
              </tr>
            </thead>
            <tbody>
              {productionEntries.map((row) => (
                <tr key={row.id}>
                  <td>{row.id}</td>
                  <td>{typeof row.entry_date === 'string' ? row.entry_date.slice(0, 10) : row.entry_date ?? '—'}</td>
                  <td>{row.client_name ?? '—'}</td>
                  <td>{row.task_type ?? '—'}</td>
                  <td>{row.analyst_id ?? '—'}</td>
                  <td>{row.volume ?? '—'}</td>
                  <td style={{ maxWidth: 180, overflow: 'hidden', textOverflow: 'ellipsis' }} title={row.extra_data ? JSON.stringify(row.extra_data) : ''}>
                    {row.extra_data && Object.keys(row.extra_data).length > 0
                      ? `{ ${Object.keys(row.extra_data).join(', ')} }`
                      : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {productionEntries.length === 0 && (
          <p className="muted" style={{ margin: '0.5rem 0 0 0', fontSize: '0.9rem' }}>No rows for this month. Upload a Production Report to store data.</p>
        )}
      </section>
    </div>
  )
}
