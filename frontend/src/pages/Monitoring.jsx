import { useState, useEffect } from 'react'
import api from '../api'

function StatusDot({ status }) {
  const c = { connected: 'var(--success)', failed: 'var(--danger)', testing: 'var(--warning)', unknown: 'var(--text3)' }
  return <span style={{ display: 'inline-block', width: 8, height: 8, borderRadius: '50%', background: c[status] || 'var(--text3)', marginRight: 6 }} />
}

function Badge({ status }) {
  const colors = { completed: ['#2dd4a018','#2dd4a0'], failed: ['#ff5b5b18','#ff5b5b'], running: ['#4f7cff18','#4f7cff'], pending: ['#f5a62318','#f5a623'], cancelled: ['#8892a818','#8892a8'] }
  const [bg, fg] = colors[status] || ['#8892a818','#8892a8']
  return <span style={{ background: bg, color: fg, padding: '2px 10px', borderRadius: 20, fontSize: 11, fontWeight: 500 }}>{status}</span>
}

export default function Monitoring() {
  const [health, setHealth] = useState([])
  const [recent, setRecent] = useState([])
  const [loading, setLoading] = useState(true)

  const load = () => Promise.all([
    api.get('/monitoring/connection-health'),
    api.get('/monitoring/recent-transfers?limit=20')
  ]).then(([h, r]) => {
    setHealth(h.data)
    setRecent(r.data)
  }).finally(() => setLoading(false))

  useEffect(() => { load() }, [])

  if (loading) return <div style={{ padding: 40, color: 'var(--text2)' }}>Loading…</div>

  return (
    <div style={{ padding: '32px 40px', maxWidth: 1100 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 28 }}>
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 600, marginBottom: 4 }}>Monitoring</h1>
          <p style={{ color: 'var(--text2)', fontSize: 14 }}>Connection health and transfer activity</p>
        </div>
        <button onClick={load} style={ghostBtn}>↻ Refresh</button>
      </div>

      {/* Connection Health */}
      <h2 style={{ fontSize: 15, fontWeight: 500, marginBottom: 12 }}>Connection Health</h2>
      {health.length === 0 ? (
        <div style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius2)', padding: 24, color: 'var(--text3)', fontSize: 13, marginBottom: 28 }}>No connections configured</div>
      ) : (
        <div style={{ display: 'grid', gap: 10, marginBottom: 28 }}>
          {health.map(c => (
            <div key={c.id} style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius2)', padding: '14px 20px', display: 'flex', alignItems: 'center', gap: 16 }}>
              <StatusDot status={c.status} />
              <div style={{ flex: 1 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <span style={{ fontWeight: 500, fontSize: 14 }}>{c.name}</span>
                  <span style={{ fontSize: 11, background: 'var(--bg3)', color: 'var(--text2)', padding: '2px 8px', borderRadius: 20, fontFamily: 'DM Mono' }}>{c.db_type}</span>
                </div>
                {c.last_error && <div style={{ fontSize: 12, color: 'var(--danger)', marginTop: 2 }}>{c.last_error}</div>}
              </div>
              <div style={{ fontSize: 12, color: 'var(--text3)' }}>
                {c.last_tested_at ? `Last tested ${new Date(c.last_tested_at).toLocaleString()}` : 'Never tested'}
              </div>
              <div style={{ fontSize: 13, fontWeight: 500, color: c.status === 'connected' ? 'var(--success)' : c.status === 'failed' ? 'var(--danger)' : 'var(--text3)' }}>
                {c.status}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Recent Transfers */}
      <h2 style={{ fontSize: 15, fontWeight: 500, marginBottom: 12 }}>Transfer Activity</h2>
      {recent.length === 0 ? (
        <div style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius2)', padding: 24, color: 'var(--text3)', fontSize: 13 }}>No transfer activity</div>
      ) : (
        <div style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius2)', overflow: 'hidden' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                {['Source', 'Destination', 'Tables', 'Status', 'Rows', 'Started', 'Completed'].map(h => (
                  <th key={h} style={{ padding: '10px 16px', textAlign: 'left', fontSize: 11, color: 'var(--text3)', fontWeight: 500, textTransform: 'uppercase' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {recent.map(j => (
                <tr key={j.id} style={{ borderBottom: '1px solid var(--border)' }}>
                  <td style={{ padding: '11px 16px', fontSize: 13 }}>{j.source}</td>
                  <td style={{ padding: '11px 16px', fontSize: 13 }}>{j.destination}</td>
                  <td style={{ padding: '11px 16px', fontSize: 12, fontFamily: 'DM Mono', color: 'var(--text2)' }}>{j.source_table} → {j.destination_table}</td>
                  <td style={{ padding: '11px 16px' }}><Badge status={j.status} /></td>
                  <td style={{ padding: '11px 16px', fontSize: 13 }}>{j.rows_transferred}</td>
                  <td style={{ padding: '11px 16px', fontSize: 12, color: 'var(--text3)' }}>{j.started_at ? new Date(j.started_at).toLocaleString() : '—'}</td>
                  <td style={{ padding: '11px 16px', fontSize: 12, color: 'var(--text3)' }}>{j.completed_at ? new Date(j.completed_at).toLocaleString() : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

const ghostBtn = { padding: '8px 16px', background: 'transparent', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text2)', fontSize: 13, fontFamily: 'DM Sans', cursor: 'pointer' }
