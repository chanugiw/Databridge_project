import { useState, useEffect } from 'react'
import api from '../api'

const DB_TYPES = ['postgresql', 'mysql', 'sqlite']

function StatusDot({ status }) {
  const c = { connected: 'var(--success)', failed: 'var(--danger)', testing: 'var(--warning)', unknown: 'var(--text3)' }
  return <span style={{ display: 'inline-block', width: 8, height: 8, borderRadius: '50%', background: c[status] || 'var(--text3)', marginRight: 6 }} />
}

function Modal({ title, onClose, children }) {
  return (
    <div style={{ position: 'fixed', inset: 0, background: '#00000080', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 100 }}>
      <div style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius2)', width: '100%', maxWidth: 500, maxHeight: '90vh', overflow: 'auto' }}>
        <div style={{ padding: '18px 24px', borderBottom: '1px solid var(--border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h2 style={{ fontSize: 16, fontWeight: 500 }}>{title}</h2>
          <button onClick={onClose} style={{ background: 'none', color: 'var(--text2)', fontSize: 20, lineHeight: 1, cursor: 'pointer' }}>×</button>
        </div>
        <div style={{ padding: 24 }}>{children}</div>
      </div>
    </div>
  )
}

const emptyForm = { name: '', description: '', db_type: 'postgresql', host: '', port: '', database_name: '', username: '', password: '', sqlite_path: '' }

export default function Connections() {
  const [conns, setConns] = useState([])
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [form, setForm] = useState(emptyForm)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [testing, setTesting] = useState({})

  const load = () => api.get('/connections/').then(r => setConns(r.data)).finally(() => setLoading(false))
  useEffect(() => { load() }, [])

  function F(field, label, type='text', ph='') {
    if (field === 'db_type') return (
      <div key={field} style={{ marginBottom: 14 }}>
        <label style={labelStyle}>{label}</label>
        <select value={form[field]} onChange={e => setForm(f => ({...f, [field]: e.target.value}))} style={inputStyle}>
          {DB_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
        </select>
      </div>
    )
    return (
      <div key={field} style={{ marginBottom: 14 }}>
        <label style={labelStyle}>{label}</label>
        <input type={type} value={form[field]} onChange={e => setForm(f => ({...f, [field]: e.target.value}))} style={inputStyle} placeholder={ph} />
      </div>
    )
  }

  async function save() {
    setSaving(true); setError('')
    try {
      const body = { ...form, port: form.port ? parseInt(form.port) : null }
      await api.post('/connections/', body)
      setShowModal(false); setForm(emptyForm); load()
    } catch (e) { setError(e.response?.data?.detail || 'Failed') }
    finally { setSaving(false) }
  }

  async function testConn(id) {
    setTesting(t => ({...t, [id]: true}))
    try { await api.post(`/connections/${id}/test`) } catch {}
    setTesting(t => ({...t, [id]: false}))
    load()
  }

  async function deleteConn(id) {
    if (!confirm('Delete this connection?')) return
    await api.delete(`/connections/${id}`)
    load()
  }

  if (loading) return <div style={{ padding: 40, color: 'var(--text2)' }}>Loading…</div>

  return (
    <div style={{ padding: '32px 40px', maxWidth: 1100 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 28 }}>
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 600, marginBottom: 4 }}>Connections</h1>
          <p style={{ color: 'var(--text2)', fontSize: 14 }}>Manage your database connections</p>
        </div>
        <button onClick={() => setShowModal(true)} style={primaryBtn}>+ New Connection</button>
      </div>

      {conns.length === 0 ? (
        <div style={{ textAlign: 'center', padding: 60, color: 'var(--text3)' }}>
          <div style={{ fontSize: 40, marginBottom: 12 }}>⬡</div>
          <p>No connections yet. Add your first database.</p>
        </div>
      ) : (
        <div style={{ display: 'grid', gap: 12 }}>
          {conns.map(c => (
            <div key={c.id} style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius2)', padding: '18px 24px', display: 'flex', alignItems: 'center', gap: 20 }}>
              <div style={{ flex: 1 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                  <span style={{ fontWeight: 500, fontSize: 15 }}>{c.name}</span>
                  <span style={{ fontSize: 11, background: 'var(--bg3)', color: 'var(--text2)', padding: '2px 8px', borderRadius: 20, fontFamily: 'DM Mono' }}>{c.db_type}</span>
                </div>
                <div style={{ fontSize: 13, color: 'var(--text2)' }}>
                  <StatusDot status={c.status} />
                  {c.status}
                  {c.host && <span style={{ marginLeft: 12, fontFamily: 'DM Mono', fontSize: 12, color: 'var(--text3)' }}>{c.host}:{c.port}/{c.database_name}</span>}
                  {c.last_tested_at && <span style={{ marginLeft: 12, fontSize: 12, color: 'var(--text3)' }}>Tested {new Date(c.last_tested_at).toLocaleDateString()}</span>}
                </div>
                {c.last_error && <div style={{ marginTop: 4, fontSize: 12, color: 'var(--danger)' }}>{c.last_error}</div>}
              </div>
              <div style={{ display: 'flex', gap: 8 }}>
                <button onClick={() => testConn(c.id)} disabled={testing[c.id]} style={ghostBtn}>
                  {testing[c.id] ? 'Testing…' : 'Test'}
                </button>
                <button onClick={() => deleteConn(c.id)} style={{ ...ghostBtn, color: 'var(--danger)', borderColor: '#ff5b5b30' }}>Delete</button>
              </div>
            </div>
          ))}
        </div>
      )}

      {showModal && (
        <Modal title="New Connection" onClose={() => { setShowModal(false); setForm(emptyForm); setError('') }}>
          {F('name', 'Name', 'text', 'My PostgreSQL DB')}
          {F('db_type', 'Database Type')}
          {form.db_type !== 'sqlite' && <>
            {F('host', 'Host', 'text', 'localhost')}
            {F('port', 'Port', 'number', form.db_type === 'postgresql' ? '5432' : '3306')}
            {F('username', 'Username', 'text', 'postgres')}
            {F('password', 'Password', 'password', '')}
          </>}
          {F('database_name', 'Database Name', 'text', 'mydb')}
          {form.db_type === 'sqlite' && F('sqlite_path', 'SQLite File Path', 'text', '/path/to/file.db')}
          {F('description', 'Description (optional)', 'text', '')}
          {error && <div style={{ background: '#ff5b5b18', border: '1px solid #ff5b5b40', borderRadius: 'var(--radius)', padding: '10px 14px', marginBottom: 12, fontSize: 13, color: 'var(--danger)' }}>{error}</div>}
          <button onClick={save} disabled={saving} style={{ ...primaryBtn, width: '100%' }}>{saving ? 'Saving…' : 'Create Connection'}</button>
        </Modal>
      )}
    </div>
  )
}

const labelStyle = { display: 'block', fontSize: 13, color: 'var(--text2)', marginBottom: 6 }
const inputStyle = { width: '100%', padding: '9px 12px', background: 'var(--bg3)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', fontSize: 14 }
const primaryBtn = { padding: '9px 18px', background: 'var(--accent)', border: 'none', borderRadius: 'var(--radius)', color: '#fff', fontSize: 13, fontWeight: 500, fontFamily: 'DM Sans', cursor: 'pointer' }
const ghostBtn = { padding: '7px 14px', background: 'transparent', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text2)', fontSize: 13, fontFamily: 'DM Sans', cursor: 'pointer' }
