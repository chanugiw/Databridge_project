import { useState, useEffect } from 'react'
import api from '../api'

function Badge({ status }) {
  const colors = { completed: ['#2dd4a018','#2dd4a0'], failed: ['#ff5b5b18','#ff5b5b'], running: ['#4f7cff18','#4f7cff'], pending: ['#f5a62318','#f5a623'], cancelled: ['#8892a818','#8892a8'] }
  const [bg, fg] = colors[status] || ['#8892a818','#8892a8']
  return <span style={{ background: bg, color: fg, padding: '2px 10px', borderRadius: 20, fontSize: 11, fontWeight: 500 }}>{status}</span>
}

function Modal({ title, onClose, children }) {
  return (
    <div style={{ position: 'fixed', inset: 0, background: '#00000080', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 100 }}>
      <div style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius2)', width: '100%', maxWidth: 520, maxHeight: '90vh', overflow: 'auto' }}>
        <div style={{ padding: '18px 24px', borderBottom: '1px solid var(--border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h2 style={{ fontSize: 16, fontWeight: 500 }}>{title}</h2>
          <button onClick={onClose} style={{ background: 'none', color: 'var(--text2)', fontSize: 20, cursor: 'pointer' }}>×</button>
        </div>
        <div style={{ padding: 24 }}>{children}</div>
      </div>
    </div>
  )
}

const emptyForm = { source_connection_id: '', destination_connection_id: '', source_table: '', destination_table: '', source_schema: '', destination_schema: '', create_table_if_missing: true, truncate_destination: false }

export default function Transfers() {
  const [jobs, setJobs] = useState([])
  const [conns, setConns] = useState([])
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [form, setForm] = useState(emptyForm)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [selLogs, setSelLogs] = useState(null)
  const [logs, setLogs] = useState([])

  const load = () => api.get('/transfers/').then(r => setJobs(r.data)).finally(() => setLoading(false))
  useEffect(() => {
    Promise.all([api.get('/connections/'), load()]).then(([r]) => setConns(r.data))
  }, [])

 async function create() {
  setSaving(true)
  setError('')

  try {
    const body = {
      ...form,
      source_connection_id: parseInt(form.source_connection_id),
      destination_connection_id: parseInt(form.destination_connection_id),
      source_schema: form.source_schema || null,
      destination_schema: form.destination_schema || null,
    }

    await api.post('/transfers/', body)

    setShowModal(false)
    setForm(emptyForm)
    load()

  } catch (e) {

    console.log('Transfer Error:', e.response?.data)

    const detail = e.response?.data?.detail

    if (typeof detail === 'string') {
      setError(detail)
    } else if (Array.isArray(detail)) {
      setError(detail.map(item => item.msg || JSON.stringify(item)).join(', '))
    } else if (detail && typeof detail === 'object') {
      setError(JSON.stringify(detail))
    } else {
      setError('Transfer failed')
    }

  } finally {
    setSaving(false)
  }
}

  async function viewLogs(job) {
    setSelLogs(job)
    const r = await api.get(`/transfers/${job.id}/logs`)
    setLogs(r.data)
  }

  async function cancel(id) {
    await api.post(`/transfers/${id}/cancel`); load()
  }

  if (loading) return <div style={{ padding: 40, color: 'var(--text2)' }}>Loading…</div>

  const F = (field, label, type = 'text', ph = '') => (
    <div key={field} style={{ marginBottom: 14 }}>
      <label style={labelStyle}>{label}</label>
      <input type={type} value={form[field]} onChange={e => setForm(f => ({...f, [field]: e.target.value}))} style={inputStyle} placeholder={ph} />
    </div>
  )

  const Sel = (field, label) => (
    <div key={field} style={{ marginBottom: 14 }}>
      <label style={labelStyle}>{label}</label>
      <select value={form[field]} onChange={e => setForm(f => ({...f, [field]: e.target.value}))} style={inputStyle}>
        <option value="">Select connection…</option>
        {conns.map(c => <option key={c.id} value={c.id}>{c.name} ({c.db_type})</option>)}
      </select>
    </div>
  )

  return (
    <div style={{ padding: '32px 40px', maxWidth: 1100 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 28 }}>
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 600, marginBottom: 4 }}>Transfers</h1>
          <p style={{ color: 'var(--text2)', fontSize: 14 }}>Move data between your connections</p>
        </div>
        <button onClick={() => setShowModal(true)} style={primaryBtn}>+ New Transfer</button>
      </div>

      {jobs.length === 0 ? (
        <div style={{ textAlign: 'center', padding: 60, color: 'var(--text3)' }}>
          <div style={{ fontSize: 40, marginBottom: 12 }}>⇄</div>
          <p>No transfers yet. Create one to move data.</p>
        </div>
      ) : (
        <div style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius2)', overflow: 'hidden' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                {['ID', 'Source → Destination', 'Table', 'Status', 'Rows', 'Created', 'Actions'].map(h => (
                  <th key={h} style={{ padding: '10px 16px', textAlign: 'left', fontSize: 11, color: 'var(--text3)', fontWeight: 500, textTransform: 'uppercase' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {jobs.map(j => (
                <tr key={j.id} style={{ borderBottom: '1px solid var(--border)' }}>
                  <td style={{ padding: '12px 16px', fontSize: 12, color: 'var(--text3)' }}>#{j.id}</td>
                  <td style={{ padding: '12px 16px', fontSize: 13 }}>conn {j.source_connection_id} → conn {j.destination_connection_id}</td>
                  <td style={{ padding: '12px 16px', fontSize: 12, fontFamily: 'DM Mono', color: 'var(--text2)' }}>{j.source_table} → {j.destination_table}</td>
                  <td style={{ padding: '12px 16px' }}><Badge status={j.status} /></td>
                  <td style={{ padding: '12px 16px', fontSize: 13 }}>{j.rows_transferred}</td>
                  <td style={{ padding: '12px 16px', fontSize: 12, color: 'var(--text3)' }}>{new Date(j.created_at).toLocaleDateString()}</td>
                  <td style={{ padding: '12px 16px' }}>
                    <div style={{ display: 'flex', gap: 6 }}>
                      <button onClick={() => viewLogs(j)} style={ghostBtn}>Logs</button>
                      {['pending','running'].includes(j.status) && (
                        <button onClick={() => cancel(j.id)} style={{ ...ghostBtn, color: 'var(--danger)', borderColor: '#ff5b5b30' }}>Cancel</button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showModal && (
        <Modal title="New Transfer" onClose={() => { setShowModal(false); setForm(emptyForm); setError('') }}>
          {Sel('source_connection_id', 'Source Connection')}
          {Sel('destination_connection_id', 'Destination Connection')}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            {F('source_table', 'Source Table', 'text', 'users')}
            {F('destination_table', 'Destination Table', 'text', 'users_copy')}
            {F('source_schema', 'Source Schema (optional)', 'text', 'public')}
            {F('destination_schema', 'Destination Schema (optional)', 'text', 'public')}
          </div>
          <div style={{ display: 'flex', gap: 20, marginBottom: 16 }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, color: 'var(--text2)', cursor: 'pointer' }}>
              <input type="checkbox" checked={form.create_table_if_missing} onChange={e => setForm(f => ({...f, create_table_if_missing: e.target.checked}))} />
              Create table if missing
            </label>
            <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, color: 'var(--text2)', cursor: 'pointer' }}>
              <input type="checkbox" checked={form.truncate_destination} onChange={e => setForm(f => ({...f, truncate_destination: e.target.checked}))} />
              Truncate destination first
            </label>
          </div>
          {error && <div style={{ background: '#ff5b5b18', border: '1px solid #ff5b5b40', borderRadius: 'var(--radius)', padding: '10px 14px', marginBottom: 12, fontSize: 13, color: 'var(--danger)' }}>{error}</div>}
          <button onClick={create} disabled={saving} style={{ ...primaryBtn, width: '100%' }}>{saving ? 'Starting…' : 'Start Transfer'}</button>
        </Modal>
      )}

      {selLogs && (
        <Modal title={`Logs — Transfer #${selLogs.id}`} onClose={() => { setSelLogs(null); setLogs([]) }}>
          <div style={{ maxHeight: 400, overflow: 'auto' }}>
            {logs.length === 0 ? <div style={{ color: 'var(--text3)', fontSize: 13 }}>No logs yet</div> : logs.map(l => (
              <div key={l.id} style={{ fontFamily: 'DM Mono', fontSize: 12, padding: '4px 0', borderBottom: '1px solid var(--border)', color: l.level === 'ERROR' ? 'var(--danger)' : l.level === 'WARNING' ? 'var(--warning)' : 'var(--text2)' }}>
                <span style={{ color: 'var(--text3)', marginRight: 8 }}>[{l.level}]</span>{l.message}
              </div>
            ))}
          </div>
        </Modal>
      )}
    </div>
  )
}

const labelStyle = { display: 'block', fontSize: 13, color: 'var(--text2)', marginBottom: 6 }
const inputStyle = { width: '100%', padding: '9px 12px', background: 'var(--bg3)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', fontSize: 14 }
const primaryBtn = { padding: '9px 18px', background: 'var(--accent)', border: 'none', borderRadius: 'var(--radius)', color: '#fff', fontSize: 13, fontWeight: 500, fontFamily: 'DM Sans', cursor: 'pointer' }
const ghostBtn = { padding: '6px 12px', background: 'transparent', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text2)', fontSize: 12, fontFamily: 'DM Sans', cursor: 'pointer' }
