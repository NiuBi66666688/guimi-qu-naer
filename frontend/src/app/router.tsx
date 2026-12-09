import { Navigate, Outlet, RouterProvider, createBrowserRouter, useLocation } from 'react-router-dom'
import type { ReactNode } from 'react'
import { useAuth } from '@/store/auth'
import { Footer, PillNav } from '@/components/ui'
import { Home } from '@/pages/Home'
import { Login } from '@/pages/Login'
import { Register } from '@/pages/Register'
import { Onboarding } from '@/pages/Onboarding'
import { Recommend } from '@/pages/Recommend'
import { Attractions } from '@/pages/Attractions'
import { AttractionDetail } from '@/pages/AttractionDetail'
import { Profile } from '@/pages/Profile'
import { Compare } from '@/pages/Compare'
import { About } from '@/pages/About'

function Layout() {
  return (
    <div className="flex min-h-screen flex-col">
      <PillNav />
      <main className="flex-1 pt-20">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}

function RequireAuth({ children }: { children: ReactNode }) {
  const token = useAuth((s) => s.token)
  const location = useLocation()
  if (!token) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return <>{children}</>
}

const router = createBrowserRouter([
  {
    path: '/',
    element: <Layout />,
    children: [
      { path: '/', element: <Home /> },
      { path: '/login', element: <Login /> },
      { path: '/register', element: <Register /> },
      { path: '/onboarding', element: <RequireAuth><Onboarding /></RequireAuth> },
      { path: '/recommend', element: <RequireAuth><Recommend /></RequireAuth> },
      { path: '/attractions', element: <Attractions /> },
      { path: '/attractions/:id', element: <AttractionDetail /> },
      { path: '/me', element: <RequireAuth><Profile /></RequireAuth> },
      { path: '/lab/compare', element: <RequireAuth><Compare /></RequireAuth> },
      { path: '/about', element: <About /> },
      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
])

export function App() {
  return <RouterProvider router={router} />
}

export { router }
