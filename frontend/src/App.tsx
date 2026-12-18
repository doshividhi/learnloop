import { BrowserRouter, Navigate, NavLink, Route, Routes } from 'react-router-dom'
import { signOut } from 'firebase/auth'
import { auth } from './firebase'
import { AuthProvider } from './AuthContext'
import { useAuth } from './useAuth'
import Login from './pages/Login'
import Home from './pages/Home'
import Tutor from './pages/Tutor'
import Notes from './pages/Notes'
import QuizPage from './pages/Quiz'
import ProgressPage from './pages/Progress'

// The nav follows the learning loop, in order.
const STEPS = [
  { to: '/notes', label: 'Notes' },
  { to: '/tutor', label: 'Tutor' },
  { to: '/quiz', label: 'Quiz' },
  { to: '/progress', label: 'Progress' },
]

function Shell() {
  const { user, loading } = useAuth()

  if (loading) return <div className="center muted">Loading…</div>
  if (!user) return <Login />

  return (
    <div className="layout">
      <header className="topbar">
        <NavLink to="/" className="brand">
          <span className="logo">◎</span> LearnLoop
        </NavLink>
        <nav>
          <NavLink to="/" end>
            Home
          </NavLink>
          {STEPS.map((s, i) => (
            <NavLink key={s.to} to={s.to}>
              <span className="nav-num">{i + 1}</span>
              {s.label}
            </NavLink>
          ))}
        </nav>
        <div className="user">
          <span className="muted small">{user.displayName ?? user.email}</span>
          <button className="ghost" onClick={() => signOut(auth)}>
            Sign out
          </button>
        </div>
      </header>
      <main className="content">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/notes" element={<Notes />} />
          <Route path="/tutor" element={<Tutor />} />
          <Route path="/quiz" element={<QuizPage />} />
          <Route path="/progress" element={<ProgressPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Shell />
      </BrowserRouter>
    </AuthProvider>
  )
}
