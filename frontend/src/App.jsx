import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Login from './pages/Login.jsx'
import Register from './pages/Register.jsx'
import Layout from './components/Layout.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Connections from './pages/Connections.jsx'
import Discovery from './pages/Discovery.jsx'
import Transfers from './pages/Transfers.jsx'
import Monitoring from './pages/Monitoring.jsx'

function PrivateRoute({ children }) {
  return localStorage.getItem('token') ? children : <Navigate to="/login" />
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/" element={<PrivateRoute><Layout /></PrivateRoute>}>
          <Route index element={<Dashboard />} />
          <Route path="connections" element={<Connections />} />
          <Route path="discovery" element={<Discovery />} />
          <Route path="transfers" element={<Transfers />} />
          <Route path="monitoring" element={<Monitoring />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
