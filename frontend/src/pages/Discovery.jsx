import { useState, useEffect } from 'react'
import api from '../api'

export default function Discovery() {
  const [conns, setConns] = useState([])
  const [selConn, setSelConn] = useState('')
  const [tables, setTables] = useState([])
  const [selTable, setSelTable] = useState(null)
  const [details, setDetails] = useState(null)
  const [preview, setPreview] = useState(null)
  const [loading, setLoading] = useState({})
  const [schema, setSchema] = useState('')

  useEffect(() => { api.get('/connections/').then(r => setConns(r.data)) }, [])

  async function loadTables(connId) {
    setSelConn(connId); setTables([]); setSelTable(null); setDetails(null); setPreview(null)
    if (!connId) return
    setLoading(l => ({...l, tables: true}))
    try { const r = await api.get(`/discovery/${connId}/tables`); setTables(r.data) }
    catch {}
    finally { setLoading(l => ({...l, tables: false})) }
  }

  async function loadDetails(table) {
    setSelTable(table); setDetails(null); setPreview(null)
    setLoading(l => ({...l, details: true}))
    try {
      const [det, prev] = await Promise.all([
        api.get(`/discovery/${selConn}/tables/${table.table_name}/details`),
        api.get(`/discovery/${selConn}/tables/${table.table_name}/preview?limit=20`)
      ])
      setDetails(det.data); setPreview(prev.data)
    } catch {}
    finally { setLoading(l => ({...l, details: false})) }
  }

  return (
    <div style={{ padding: '32px 40px', maxWidth: 1200 }}>
      <div style={{ marginBottom: 28 }}>
        <h1 style={{ fontSize: 22, fontWeight: 600, marginBottom: 4 }}>Data Discovery</h1>
        <p style={{ color: 'var(--text2)', fontSize: 14 }}>Explore tables, schemas, and preview data</p>
      </div>

      {/* Connection selector */}
      <div style={{ display: 'flex', gap: 12, marginBottom: 24, alignItems: 'center' }}>
        <select value={selConn} onChange={e => loadTables(e.target.value)} style={selectStyle}>
          <option value="">Select a connection…</option>
          {conns.map(c => <option key={c.id} value={c.id}>{c.name} ({c.db_type})</option>)}
        </select>
      </div>

      {!selConn ? (
        <div style={{ textAlign: 'center', padding: 60, color: 'var(--text3)' }}>
          <div style={{ fontSize: 40, marginBottom: 12 }}>◎</div>
          <p>Select a connection to start exploring</p>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: '240px 1fr', gap: 20 }}>
          {/* Tables list */}
          <div style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius2)', overflow: 'hidden' }}>
            <div style={{ padding: '12px 16px', borderBottom: '1px solid var(--border)', fontSize: 12, color: 'var(--text3)', fontWeight: 500, textTransform: 'uppercase', letterSpacing: '0.06em' }}>
              Tables {loading.tables && '…'}
            </div>
            <div style={{ overflow: 'auto', maxHeight: 600 }}>
              {tables.map(t => (
                <div key={t.table_name} onClick={() => loadDetails(t)}
                  style={{ padding: '10px 16px', cursor: 'pointer', borderBottom: '1px solid var(--border)',
                    background: selTable?.table_name === t.table_name ? 'var(--bg3)' : 'transparent',
                    color: selTable?.table_name === t.table_name ? 'var(--text)' : 'var(--text2)', fontSize: 13
                  }}>
                  <div style={{ fontFamily: 'DM Mono', fontSize: 12 }}>{t.table_name}</div>
                  <div style={{ fontSize: 11, color: 'var(--text3)', marginTop: 2 }}>{t.table_type}</div>
                </div>
              ))}
              {!loading.tables && tables.length === 0 && <div style={{ padding: 20, color: 'var(--text3)', fontSize: 13 }}>No tables found</div>}
            </div>
          </div>

          {/* Details */}
          <div>
            {!selTable ? (
              <div style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius2)', padding: 40, textAlign: 'center', color: 'var(--text3)' }}>
                Select a table to inspect
              </div>
            ) : loading.details ? (
              <div style={{ padding: 40, color: 'var(--text2)' }}>Loading…</div>
            ) : details && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                {/* Columns */}
                <div style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius2)', overflow: 'hidden' }}>
                  <div style={{ padding: '12px 20px', borderBottom: '1px solid var(--border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span style={{ fontWeight: 500 }}>{details.table_name}</span>
                    <span style={{ fontSize: 12, color: 'var(--text3)' }}>{details.row_count?.toLocaleString()} rows · {details.columns.length} cols</span>
                  </div>
                  <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                    <thead>
                      <tr style={{ borderBottom: '1px solid var(--border)' }}>
                        {['Column', 'Type', 'Nullable', 'PK', 'Default'].map(h => (
                          <th key={h} style={{ padding: '8px 16px', textAlign: 'left', fontSize: 11, color: 'var(--text3)', fontWeight: 500 }}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {details.columns.map(col => (
                        <tr key={col.name} style={{ borderBottom: '1px solid var(--border)' }}>
                          <td style={{ padding: '9px 16px', fontFamily: 'DM Mono', fontSize: 12, fontWeight: col.primary_key ? 600 : 400 }}>{col.name}</td>
                          <td style={{ padding: '9px 16px', fontSize: 12, color: 'var(--text2)', fontFamily: 'DM Mono' }}>{col.type}</td>
                          <td style={{ padding: '9px 16px', fontSize: 12, color: 'var(--text3)' }}>{col.nullable ? 'yes' : 'no'}</td>
                          <td style={{ padding: '9px 16px', fontSize: 12 }}>{col.primary_key ? <span style={{ color: 'var(--accent)' }}>PK</span> : ''}</td>
                          <td style={{ padding: '9px 16px', fontSize: 12, color: 'var(--text3)', fontFamily: 'DM Mono' }}>{col.default || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {/* Preview */}
                {preview && preview.rows.length > 0 && (
                  <div style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius2)', overflow: 'hidden' }}>
                    <div style={{ padding: '12px 20px', borderBottom: '1px solid var(--border)' }}>
                      <span style={{ fontWeight: 500, fontSize: 14 }}>Preview</span>
                      <span style={{ fontSize: 12, color: 'var(--text3)', marginLeft: 8 }}>{preview.count} rows</span>
                    </div>
                    <div style={{ overflow: 'auto', maxHeight: 300 }}>
                      <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 600 }}>
                        <thead>
                          <tr style={{ borderBottom: '1px solid var(--border)', position: 'sticky', top: 0, background: 'var(--bg2)' }}>
                            {preview.columns.map(c => (
                              <th key={c} style={{ padding: '8px 14px', textAlign: 'left', fontSize: 11, color: 'var(--text3)', fontWeight: 500, whiteSpace: 'nowrap' }}>{c}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {preview.rows.map((row, i) => (
                            <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                              {preview.columns.map(c => (
                                <td key={c} style={{ padding: '8px 14px', fontSize: 12, color: 'var(--text2)', fontFamily: 'DM Mono', maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                  {row[c] ?? <span style={{ color: 'var(--text3)' }}>null</span>}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

const selectStyle = { padding: '9px 14px', background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', fontSize: 14, minWidth: 280 }
