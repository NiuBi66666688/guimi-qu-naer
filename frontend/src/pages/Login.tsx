import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { get, post } from '@/lib/api'
import { useAuth } from '@/store/auth'
import { ErrorBox } from '@/components/ui'
import type { SeedAccount, User } from '@/types'

export function Login() {
  const navigate = useNavigate()
  const location = useLocation()
  const setAuth = useAuth((s) => s.setAuth)
  const [account, setAccount] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const seeds = useQuery({ queryKey: ['seeds'], queryFn: () => get<SeedAccount[]>('/auth/seeds') })
  const from = (location.state as { from?: string } | null)?.from || '/recommend'

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const r = await post<{ access_token: string; user: User }>('/auth/login', { account, password })
      setAuth(r.access_token, r.user)
      navigate(from, { replace: true })
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function demo(username: string) {
    setBusy(true)
    try {
      const r = await post<{ access_token: string; user: User }>('/auth/demo-login', { username })
      setAuth(r.access_token, r.user)
      navigate(from, { replace: true })
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto grid max-w-5xl gap-8 px-6 py-10 md:grid-cols-2">
      <div className="card p-8">
        <h1 className="font-display text-3xl text-forest">登录</h1>
        <p className="mt-2 text-sm text-ink/70">演示账号统一密码 demo1234。</p>
        <form onSubmit={submit} className="mt-6 space-y-4">
          <label className="block text-sm font-semibold">
            用户名或邮箱
            <input className="mt-1 w-full rounded-2xl border-2 border-forest/20 bg-white px-4 py-3 outline-none focus:border-forest" value={account} onChange={(e) => setAccount(e.target.value)} required />
          </label>
          <label className="block text-sm font-semibold">
            密码
            <input type="password" className="mt-1 w-full rounded-2xl border-2 border-forest/20 bg-white px-4 py-3 outline-none focus:border-forest" value={password} onChange={(e) => setPassword(e.target.value)} required />
          </label>
          {error && <ErrorBox message={error} />}
          <button type="submit" disabled={busy} className="btn btn-mint w-full">
            {busy ? '登录中…' : '登录'}
          </button>
        </form>
        <p className="mt-4 text-sm text-ink/70">
          还没有账号？<Link to="/register" className="font-semibold text-grape underline-offset-4 hover:underline">注册</Link>
        </p>
      </div>
      <div>
        <h2 className="font-display text-xl text-plum">或一键以演示身份进入</h2>
        {seeds.error ? (
          <ErrorBox message={(seeds.error as Error).message} />
        ) : (
          <div className="mt-4 grid gap-2 sm:grid-cols-2">
            {(seeds.data ?? []).map((s) => (
              <button key={s.username} type="button" onClick={() => void demo(s.username)} className="card flex items-center justify-between px-4 py-3 text-left shadow-sm hover:bg-mint/40">
                <span className="font-semibold">{s.title}</span>
                <span className="text-xs text-ink/50">{s.city ?? ''}</span>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
