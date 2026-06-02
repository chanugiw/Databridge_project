import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import api from '../api'

export default function Register() {
  const navigate = useNavigate()
  const [form, setForm] = useState({ email: '', username: '', password: '' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    setError(''); setLoading(true)
    try {
      await api.post('/auth/register', form)
      const r = await api.post('/auth/login', { email: form.email, password: form.password })
      localStorage.setItem('token', r.data.access_token)
      localStorage.setItem('refresh_token', r.data.refresh_token)
      navigate('/')
    } catch (err) {
      setError(err.response?.data?.detail || 'Registration failed')
    } finally { setLoading(false) }
  }

  const input = (field, type, ph) => (
    <div style={{ marginBottom: 14 }}>
      <label style={{ display: 'block', fontSize: 13, color: 'var(--text2)', marginBottom: 6 }}>{field.charAt(0).toUpperCase() + field.slice(1)}</label>
      <input type={type} value={form[field]} onChange={e => setForm(f => ({...f, [field]: e.target.value}))}
        required style={inputStyle} placeholder={ph} />
    </div>
  )

  return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--bg)', padding: 20 }}>
      <div style={{ width: '100%', maxWidth: 380 }}>
        <div style={{ textAlign: 'center', marginBottom: 32 }}>
          <div style={{ width: 48, height: 48, background: 'var(--accent)', borderRadius: 12, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 24, fontWeight: 700, color: '#fff', margin: '0 auto 16px' }}>D</div>
          <h1 style={{ fontSize: 22, fontWeight: 600, marginBottom: 4 }}>Create account</h1>
          <p style={{ color: 'var(--text2)', fontSize: 14 }}>Get started with DataBridge</p>
        </div>

        <form onSubmit={handleSubmit}>
          {input('email', 'email', 'you@example.com')}
          {input('username', 'text', 'your_username')}
          {input('password', 'password', '••••••••')}

          {error && <div style={{ background: '#ff5b5b18', border: '1px solid #ff5b5b40', borderRadius: 'var(--radius)', padding: '10px 14px', marginBottom: 16, fontSize: 13, color: 'var(--danger)' }}>{error}</div>}

          <button type="submit" disabled={loading} style={btnStyle}>
            {loading ? 'Creating account…' : 'Create account'}
          </button>
        </form>

        <p style={{ textAlign: 'center', marginTop: 20, fontSize: 13, color: 'var(--text2)' }}>
          Have an account? <Link to="/login" style={{ color: 'var(--accent)' }}>Sign in</Link>
        </p>
      </div>
    </div>
  )
}

const inputStyle = { width: '100%', padding: '10px 14px', background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', fontSize: 14 }
const btnStyle = { width: '100%', padding: '11px', background: 'var(--accent)', borderRadius: 'var(--radius)', color: '#fff', fontSize: 14, fontWeight: 500, fontFamily: 'DM Sans', cursor: 'pointer', border: 'none' }
