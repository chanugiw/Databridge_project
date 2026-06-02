import { useState, useEffect } from 'react'
import api from '../api'

function StatCard({ label, value, sub, color }) {
  return (
    <div style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius2)', padding: '20px 24px' }}>
      <div style={{ fontSize: 12, color: 'var(--text3)', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 8 }}>{label}</div>
      <div style={{ fontSize: 32, fontWeight: 600, color: color || 'var(--text)', lineHeight: 1 }}>{value}</div>
      {sub && <div style={{ fontSize: 12, color: 'var(--text3)', marginTop: 8 }}>{sub}</div>}
    </div>
  )
}

function Badge({ status }) {
  const colors = { completed: ['#2dd4a018','#2dd4a0'], failed: ['#ff5b5b18','#ff5b5b'], running: ['#4f7cff18','#4f7cff'], pending: ['#f5a62318','#f5a623'], cancelled: ['#8892a818','#8892a8'] }
  const [bg, fg] = colors[status] || ['#8892a818','#8892a8']
  return <span style={{ background: bg, color: fg, padding: '2px 10px', borderRadius: 20, fontSize: 11, fontWeight: 500 }}>{status}</span>
}

export default function Dashboard() {
  const [overview, setOverview] = useState(null)
  const [recent, setRecent] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([
      api.get('/monitoring/overview'),
      api.get('/monitoring/recent-transfers?limit=5')
    ]).then(([o, r]) => {
      setOverview(o.data)
      setRecent(r.data)
    }).finally(() => setLoading(false))
  }, [])

  if (loading) return <div style={{ padding: 40, color: 'var(--text2)' }}>Loading…</div>

  return (
    <div style={{ padding: '32px 40px', maxWidth: 1200 }}>
      <div style={{ marginBottom: 28 }}>
        <h1 style={{ fontSize: 22, fontWeight: 600, marginBottom: 4 }}>Dashboard</h1>
        <p style={{ color: 'var(--text2)', fontSize: 14 }}>Overview of your DataBridge workspace</p>
      </div>

      {overview && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 16, marginBottom: 32 }}>
            <StatCard label="Total Connections" value={overview.connections.total} sub={`${overview.connections.connected} connected`} />
            <StatCard label="Connected" value={overview.connections.connected} color="var(--success)" />
            <StatCard label="Failed" value={overview.connections.failed} color={overview.connections.failed > 0 ? 'var(--danger)' : 'var(--text)'} />
            <StatCard label="Total Transfers" value={overview.transfers.total} sub={`${overview.transfers.running} running`} />
            <StatCard label="Rows Transferred" value={overview.transfers.total_rows_transferred.toLocaleString()} />
            <StatCard label="Failed Transfers" value={overview.transfers.failed} color={overview.transfers.failed > 0 ? 'var(--danger)' : 'var(--text)'} />
          </div>
        </>
      )}

      <div style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius2)', overflow: 'hidden' }}>
        <div style={{ padding: '16px 24px', borderBottom: '1px solid var(--border)' }}>
          <h2 style={{ fontSize: 15, fontWeight: 500 }}>Recent Transfers</h2>
        </div>
        {recent.length === 0 ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--text3)' }}>No transfers yet</div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                {['Source', 'Destination', 'Table', 'Status', 'Rows', 'Date'].map(h => (
                  <th key={h} style={{ padding: '10px 20px', textAlign: 'left', fontSize: 11, color: 'var(--text3)', fontWeight: 500, textTransform: 'uppercase', letterSpacing: '0.06em' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {recent.map(j => (
                <tr key={j.id} style={{ borderBottom: '1px solid var(--border)' }}>
                  <td style={{ padding: '12px 20px', fontSize: 13 }}>{j.source}</td>
                  <td style={{ padding: '12px 20px', fontSize: 13 }}>{j.destination}</td>
                  <td style={{ padding: '12px 20px', fontSize: 13, fontFamily: 'DM Mono', color: 'var(--text2)' }}>{j.source_table} → {j.destination_table}</td>
                  <td style={{ padding: '12px 20px' }}><Badge status={j.status} /></td>
                  <td style={{ padding: '12px 20px', fontSize: 13, color: 'var(--text2)' }}>{j.rows_transferred}</td>
                  <td style={{ padding: '12px 20px', fontSize: 12, color: 'var(--text3)' }}>{j.created_at ? new Date(j.created_at).toLocaleDateString() : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
