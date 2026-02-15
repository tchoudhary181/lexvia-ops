import { BrowserRouter, Routes, Route, NavLink } from 'react-router-dom'
import TaskIntake from './pages/TaskIntake'
import Pipeline from './pages/Pipeline'
import AgentConsole from './pages/AgentConsole'
import Reports from './pages/Reports'
import HRDashboard from './pages/HRDashboard'
import Settings from './pages/Settings'

export default function App() {
  return (
    <BrowserRouter>
      <div className="app">
        <nav className="nav">
          <NavLink to="/" end className={({ isActive }) => (isActive ? 'active' : '')}>1. Task Intake</NavLink>
          <NavLink to="/pipeline" className={({ isActive }) => (isActive ? 'active' : '')}>2. Pipeline</NavLink>
          <NavLink to="/agent" className={({ isActive }) => (isActive ? 'active' : '')}>3. Agent Console</NavLink>
          <NavLink to="/reports" className={({ isActive }) => (isActive ? 'active' : '')}>4. Reports</NavLink>
          <NavLink to="/hr" className={({ isActive }) => (isActive ? 'active' : '')}>5. HR Dashboard</NavLink>
          <NavLink to="/settings" className={({ isActive }) => (isActive ? 'active' : '')}>Settings</NavLink>
        </nav>
        <Routes>
          <Route path="/" element={<TaskIntake />} />
          <Route path="/pipeline" element={<Pipeline />} />
          <Route path="/agent" element={<AgentConsole />} />
          <Route path="/reports" element={<Reports />} />
          <Route path="/hr" element={<HRDashboard />} />
          <Route path="/settings" element={<Settings />} />
        </Routes>
      </div>
    </BrowserRouter>
  )
}
