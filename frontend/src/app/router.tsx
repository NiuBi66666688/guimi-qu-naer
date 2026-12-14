import { useEffect } from 'react'
import { Navigate, Outlet, RouterProvider, createBrowserRouter, useLocation } from 'react-router-dom'
import type { ReactNode } from 'react'
import Lenis from 'lenis'
import { useAuth } from '@/store/auth'
import { Footer, PillNav } from '@/components/ui'
import { Landing } from '@/pages/Landing'
import { SystemOverview } from '@/pages/Home'
import { Login } from '@/pages/Login'
import { Register } from '@/pages/Register'
import { Onboarding } from '@/pages/Onboarding'
import { Recommend } from '@/pages/Recommend'
import { Attractions } from '@/pages/Attractions'
import { AttractionDetail } from '@/pages/AttractionDetail'
import { Profile } from '@/pages/Profile'
import { Compare } from '@/pages/Compare'
import { About } from '@/pages/About'

/** Lenis 平滑滚动（Flyward 同款）；系统偏好“减少动态效果”时不启用 */
function SmoothScroll() {
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const lenis = new Lenis({ lerp: 0.09 })
    let raf = 0
    const loop = (t: number) => {
      lenis.raf(t)
      raf = requestAnimationFrame(loop)
    }
    raf = requestAnimationFrame(loop)
    const onClick = (e: MouseEvent) => {
      const a = (e.target as HTMLElement | null)?.closest?.('a[href^="#"]') as HTMLAnchorElement | null
      const id = a?.getAttribute('href')?.slice(1)
      if (!id) return
      const el = document.getElementById(id)
      if (!el) return
      e.preventDefault()
      lenis.scrollTo(el, { offset: -56 })
    }
    document.addEventListener('click', onClick)
    return () => {
      cancelAnimationFrame(raf)
      document.removeEventListener('click', onClick)
      lenis.destroy()
    }
  }, [])
  return null
}

function Layout() {
  const { pathname } = useLocation()
  const landing = pathname === '/'
  return (
    <div className="flex min-h-screen flex-col">
      <SmoothScroll />
      <PillNav />
      <main className={`flex-1 ${landing ? '' : 'pt-14'}`}>
        <Outlet />
      </main>
      {!landing && <Footer />}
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
      { path: '/', element: <Landing /> },
      { path: '/system', element: <SystemOverview /> },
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
