import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { get, post, put } from '@/lib/api'
import { CATEGORIES, CATEGORY_EMOJI } from '@/lib/constants'
import { useAuth } from '@/store/auth'
import { ErrorBox, Pill } from '@/components/ui'
import type { CityInfo, User } from '@/types'

const AGE_BANDS = ['under_18', '18_24', '25_34', '35_44', '45_59', '60_plus']
const AGE_LABEL: Record<string, string> = { under_18: '18 岁以下', '18_24': '18–24', '25_34': '25–34', '35_44': '35–44', '45_59': '45–59', '60_plus': '60 岁以上' }
const GENDERS = ['', 'female', 'male', 'other']

export function Onboarding() {
  const navigate = useNavigate()
  const { setUser } = useAuth()
  const [step, setStep] = useState(0)
  const [cats, setCats] = useState<string[]>([])
  const [cityId, setCityId] = useState<number | null>(null)
  const [ageBand, setAgeBand] = useState('18_24')
  const [gender, setGender] = useState('')
  const [locNote, setLocNote] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const cities = useQuery({ queryKey: ['cities'], queryFn: () => get<CityInfo[]>('/cities') })

  function toggleCat(c: string) {
    setCats((prev) => (prev.includes(c) ? prev.filter((x) => x !== c) : [...prev, c]))
  }

  async function useMyLocation() {
    setLocNote('正在定位…')
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        try {
          await post('/users/me/location', { lat: pos.coords.latitude, lng: pos.coords.longitude })
          setLocNote(`已记录你的位置（精度约 ${Math.round(pos.coords.accuracy)} 米），推荐会按直线距离排序`)
        } catch (err) {
          setLocNote((err as Error).message)
        }
      },
      () => setLocNote('定位失败，可以直接选城市'),
      { timeout: 8000 },
    )
  }

  async function finish() {
    setBusy(true)
    setError('')
    try {
      await put('/users/me', { categories: cats, age_band: ageBand, gender: gender || null, city_id: cityId })
      if (cityId) await post('/users/me/location', { city_id: cityId })
      const me = await get<User>('/auth/me')
      setUser(me)
      navigate('/recommend', { replace: true })
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-3xl px-6 py-10">
      <div className="card p-8">
        <div className="flex items-center justify-between">
          <h1 className="font-display text-2xl text-forest">先认识一下你</h1>
          <span className="text-sm text-ink/60">第 {step + 1} / 3 步</span>
        </div>
        <div className="mt-3 h-2 overflow-hidden rounded-full bg-ink/10">
          <div className="h-full rounded-full bg-grape transition-all" style={{ width: `${((step + 1) / 3) * 100}%` }} />
        </div>

        {step === 0 && (
          <div className="mt-6">
            <h2 className="text-lg font-bold">你通常喜欢哪几类景点？（至少选 1 个，建议 2–4 个）</h2>
            <p className="mt-1 text-sm text-ink/70">这是冷启动推荐唯一的依据，之后你的评分会逐渐替代它。</p>
            <div className="mt-5 flex flex-wrap gap-2">
              {CATEGORIES.map((c) => (
                <Pill key={c} active={cats.includes(c)} onClick={() => toggleCat(c)}>
                  {CATEGORY_EMOJI[c]} {c}
                </Pill>
              ))}
            </div>
          </div>
        )}

        {step === 1 && (
          <div className="mt-6">
            <h2 className="text-lg font-bold">你现在大概在哪？</h2>
            <p className="mt-1 text-sm text-ink/70">混合重排会用直线距离把“就在附近”的结果排前；也可以跳过。</p>
            <div className="mt-5 flex flex-wrap items-center gap-2">
              <select className="rounded-2xl border-2 border-forest/20 bg-white px-4 py-2 outline-none focus:border-forest" value={cityId ?? ''} onChange={(e) => setCityId(e.target.value ? Number(e.target.value) : null)}>
                <option value="">不选城市</option>
                {(cities.data ?? []).map((c) => (
                  <option key={c.city_id} value={c.city_id}>
                    {c.name}
                  </option>
                ))}
              </select>
              <button type="button" className="btn btn-cream" onClick={() => void useMyLocation()}>
                📍 使用我的位置
              </button>
            </div>
            {locNote && <p className="mt-3 text-sm text-forest">{locNote}</p>}
          </div>
        )}

        {step === 2 && (
          <div className="mt-6">
            <h2 className="text-lg font-bold">年龄段与性别（性别可不填）</h2>
            <p className="mt-1 text-sm text-ink/70">仅用于统计与展示，不会影响推荐排序。</p>
            <div className="mt-5 flex flex-wrap gap-2">
              {AGE_BANDS.map((a) => (
                <Pill key={a} active={ageBand === a} onClick={() => setAgeBand(a)}>
                  {AGE_LABEL[a]}
                </Pill>
              ))}
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              {GENDERS.map((g) => (
                <Pill key={g} active={gender === g} onClick={() => setGender(g)}>
                  {g === '' ? '不填写' : g === 'female' ? '女' : g === 'male' ? '男' : '其他'}
                </Pill>
              ))}
            </div>
          </div>
        )}

        {error && <div className="mt-4">{<ErrorBox message={error} />}</div>}
        <div className="mt-8 flex justify-between">
          <button type="button" className="btn btn-cream" onClick={() => setStep(Math.max(0, step - 1))} disabled={step === 0}>
            上一步
          </button>
          {step < 2 ? (
            <button type="button" className="btn btn-mint" onClick={() => setStep(step + 1)} disabled={step === 0 && cats.length === 0}>
              下一步
            </button>
          ) : (
            <button type="button" className="btn btn-grape" onClick={() => void finish()} disabled={busy}>
              {busy ? '保存中…' : '完成，看推荐'}
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
