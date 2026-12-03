import { lazy, Suspense } from "react"
import { createRoot } from "react-dom/client"
import {
  BrowserRouter,
  Link,
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router-dom"
import { QueryClientProvider } from "@tanstack/react-query"
import { BookOpen, LogOut, Users } from "lucide-react"
import { cache, roles, setToken, useData, useToken, type User } from "./data"
import Login from "./Login"
import Admin from "./Admin"
import { ClassPage, Courses } from "./Courses"
import { TaskPage } from "./TaskPage"
import { Analysis } from "./Analysis"
import { Brand, Footer, ServiceIndicator, Wait } from "./ui"
import "@fontsource-variable/inter/wght.css"
import "@fontsource/ibm-plex-mono/latin-400.css"
import "./style.css"

const Diff = lazy(() => import("./Diff"))
function Workspace() {
  const me = useData<User>("/auth/me")
  const location = useLocation(),
    navigate = useNavigate()
  if (!me.data || me.error)
    return (
      <main className="workspace">
        <Brand />
        <Wait error={me.error} retry={me.refetch} />
        <button onClick={() => setToken(null)}>Kembali ke login</button>
      </main>
    )
  const user = me.data,
    admin = user.role === "ADMIN"
  return (
    <div className="shell">
      <header className="topbar">
        <div className="top-inner">
          <Link aria-label="Beranda CodeGuardMu" to="/">
            <Brand />
          </Link>
          <Link className="home-link" to="/">
            {admin ? <Users size={16} /> : <BookOpen size={16} />}{" "}
            {admin ? "Pengguna" : "Kelas saya"}
          </Link>
          <div className="profile">
            <span className="avatar">
              {user.full_name.trim().slice(0, 1).toUpperCase()}
            </span>
            <div>
              <b>{user.full_name}</b>
              <small>{roles[user.role]}</small>
            </div>
            <button
              className="icon"
              aria-label="Keluar"
              title="Keluar"
              onClick={() => {
                setToken(null)
                navigate("/", { replace: true })
              }}
            >
              <LogOut size={17} />
            </button>
          </div>
        </div>
      </header>
      <main className="workspace" key={location.pathname}>
        <Suspense fallback={<Wait />}>
          <Routes>
            <Route
              path="/"
              element={admin ? <Admin me={user} /> : <Courses user={user} />}
            />
            {!admin && (
              <>
                <Route path="/kelas/:id" element={<ClassPage user={user} />} />
                <Route path="/tugas/:id" element={<TaskPage user={user} />} />
                <Route path="/analisis/:id" element={<Analysis />} />
                <Route
                  path="/analisis/:id/pasangan/:pairId"
                  element={<Diff />}
                />
              </>
            )}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </main>
      <div className="shell-bottom">
        <Footer />
        <ServiceIndicator />
      </div>
    </div>
  )
}
function App() {
  return useToken() ? <Workspace /> : <Login />
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={cache}>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </QueryClientProvider>,
)
