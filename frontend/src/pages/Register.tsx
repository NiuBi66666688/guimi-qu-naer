import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { post } from '@/lib/api'
import { useAuth } from '@/store/auth'
import { ErrorBox } from '@/components/ui'
import type { User } from '@/types'

export function Register() {
  const navigate = useNavigate()
  const setAuth = useAuth((s) => s.setAuth)
  const [form, setForm] = useState({ username: '', email: '', password: '', nickname: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const r = await post<{ access_token: string; user: User }>('/auth/register', form)
      setAuth(r.access_token, r.user)
      navigate('/onboarding', { replace: true })
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-md px-6 py-10">
      <div className="card p-8">
        <h1 className="font-display text-3xl text-forest">注册</h1>
        <p className="mt-2 text-sm text-ink/70">注册后会问你三个问题，用来做冷启动推荐。</p>
        <form onSubmit={submit} className="mt-6 space-y-4">
          {(
            [
              ['username', '用户名（3–32 字符）', 'text'],
              ['email', '邮箱', 'email'],
              ['password', '密码（至少 8 位）', 'password'],
              ['nickname', '昵称（可不填）', 'text'],
            ] as const
          ).map(([key, label, type]) => (
            <label key={key} className="block text-sm font-semibold">
              {label}
              <input type={type} className="mt-1 w-full rounded-2xl border-2 border-forest/20 bg-white px-4 py-3 outline-none focus:border-forest" value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} required={key !== 'nickname'} />
            </label>
          ))}
          {error && <ErrorBox message={error} />}
          <button type="submit" disabled={busy} className="btn btn-grape w-full">
            {busy ? '注册中…' : '注册并开始'}
          </button>
        </form>
        <p className="mt-4 text-sm text-ink/70">
          已有账号？<Link to="/login" className="font-semibold text-grape underline-offset-4 hover:underline">登录</Link>
        </p>
      </div>
    </div>
  )
}
