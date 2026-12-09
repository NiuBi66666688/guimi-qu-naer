import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { get, post } from '@/lib/api'
import { track } from '@/lib/track'
import { ALGORITHMS } from '@/lib/constants'
import { useAuth } from '@/store/auth'
import { AttractionCard, ErrorBox, Loading, Tabs } from '@/components/ui'
import type { CityInfo, RecommendationResponse } from '@/types'

type AlgoKey = (typeof ALGORITHMS)[number]['key']

export function Recommend() {
  const navigate = useNavigate()
  const user = useAuth((s) => s.user)
  const qc = useQueryClient()
  const [algo, setAlgo] = useState<AlgoKey>('hybrid')
  const [lat, setLat] = useState<number | null>(null)
  const [lng, setLng] = useState<number | null>(null)
  const [cityId, setCityId] = useState<number | null>(user?.city_id ?? null)
  const [locNote, setLocNote] = useState('')
  const [explain, setExplain] = useState<'rule' | 'llm'>('rule')
  const cities = useQuery({ queryKey: ['cities'], queryFn: () => get<CityInfo[]>('/cities') })
  const favIds = useQuery({ queryKey: ['fav-ids'], queryFn: () => get<number[]>('/favorites/ids') })

  const params = new URLSearchParams({ algorithm: algo, k: '12', explain })
  if (lat != null && lng != null) {
    params.set('lat', String(lat))
    params.set('lng', String(lng))
  } else if (cityId != null) {
    params.set('city_id', String(cityId))
  }
  const rec = useQuery({
    queryKey: ['rec', params.toString(), user?.id],
    queryFn: () => get<RecommendationResponse>(`/recommendations?${params.toString()}`),
  })

  function locate() {
    setLocNote('正在定位…')
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        setLat(pos.coords.latitude)
        setLng(pos.coords.longitude)
        setLocNote(`已使用当前位置（精度约 ${Math.round(pos.coords.accuracy)} 米）`)
        try {
          await post('/users/me/location', { lat: pos.coords.latitude, lng: pos.coords.longitude })
        } catch {
          /* 保存失败不影响本次推荐 */
        }
        track('locate', { algorithm: algo })
      },
      () => setLocNote('定位失败，可以改选城市'),
      { timeout: 8000 },
    )
  }

  async function toggleFav(id: number) {
    await post('/favorites', { attraction_id: id })
    track('favorite', { attraction_id: id, algorithm: algo })
    await qc.invalidateQueries({ queryKey: ['fav-ids'] })
    await qc.invalidateQueries({ queryKey: ['me-history'] })
  }

  const hint = ALGORITHMS.find((a) => a.key === algo)?.hint

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl text-plum md:text-4xl">给 {user?.is_seed ? user.seed_role : user?.nickname} 的推荐</h1>
          <p className="mt-2 text-sm text-ink/70">{hint}。切换算法、换位置，列表和“为什么推荐”都会变。</p>
        </div>
        <Tabs tabs={ALGORITHMS.map((a) => ({ key: a.key, label: a.label }))} value={algo} onChange={setAlgo} />
      </div>

      <div className="mt-6 flex flex-wrap items-center gap-2 rounded-3xl bg-cream p-4 shadow-sm">
        <button type="button" className="btn btn-mint !py-2" onClick={() => void locate()}>
          📍 使用我的位置
        </button>
        <select className="rounded-full border-2 border-forest/30 bg-white px-4 py-2 text-sm outline-none focus:border-forest" value={cityId ?? ''} onChange={(e) => { setCityId(e.target.value ? Number(e.target.value) : null); setLat(null); setLng(null) }}>
          <option value="">不限定城市</option>
          {(cities.data ?? []).map((c) => (
            <option key={c.city_id} value={c.city_id}>
              {c.name}
            </option>
          ))}
        </select>
        <label className="ml-auto flex items-center gap-2 text-sm text-ink/70">
          推荐理由
          <select className="rounded-full border-2 border-forest/30 bg-white px-3 py-1.5 text-sm outline-none focus:border-forest" value={explain} onChange={(e) => setExplain(e.target.value as 'rule' | 'llm')}>
            <option value="rule">规则生成</option>
            <option value="llm">大模型润色（未配置时自动回退）</option>
          </select>
        </label>
      </div>
      {locNote && <p className="mt-2 text-sm text-forest">{locNote}</p>}

      <div className="mt-6">
        {rec.isLoading ? (
          <Loading label="正在计算推荐…" />
        ) : rec.error ? (
          <ErrorBox message={(rec.error as Error).message} />
        ) : (
          <>
            {rec.data?.fallback_note && <div className="mb-3 rounded-2xl bg-amber-100 px-4 py-2 text-sm text-amber-800">{rec.data.fallback_note}</div>}
            {rec.data?.items.length === 0 && <div className="card p-8 text-center text-ink/70">还没有足够的信息。去景点库给几个景点打分，或者换一种算法。</div>}
            <div className="grid gap-4 lg:grid-cols-2">
              {rec.data?.items.map((item) => (
                <AttractionCard
                  key={item.attraction_id}
                  item={item}
                  algorithm={rec.data?.algorithm_label}
                  favorited={favIds.data?.includes(item.attraction_id)}
                  onFavorite={() => void toggleFav(item.attraction_id)}
                />
              ))}
            </div>
            <p className="mt-6 text-xs text-ink/50">
              距离为直线距离，按 100 公里衰减计入排序；演示库中部分评分来自模拟用户，接口会标注来源，详见「关于」页。
            </p>
          </>
        )}
      </div>

      <div className="mt-10 rounded-3xl bg-lavender p-6">
        <h2 className="font-display text-xl text-plum">觉得推得不准？</h2>
        <p className="mt-2 text-sm text-ink/75">给几个景点打分，画像和推荐会立刻变化；也可以到对比页看同一身份下五种算法的差别。</p>
        <div className="mt-4 flex gap-3">
          <button type="button" className="btn btn-cream !py-2" onClick={() => navigate('/attractions')}>
            去景点库打分
          </button>
          <button type="button" className="btn btn-grape !py-2" onClick={() => navigate('/lab/compare')}>
            看算法对比
          </button>
        </div>
      </div>
    </div>
  )
}
