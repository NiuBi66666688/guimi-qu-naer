import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import { CATEGORIES, CATEGORY_EMOJI } from '@/lib/constants'
import { CategoryVisual, ErrorBox, Loading, Pill, Stars } from '@/components/ui'
import type { Attraction, CityInfo } from '@/types'

type ListResponse = { total: number; page: number; size: number; items: Attraction[] }

export function Attractions() {
  const [q, setQ] = useState('')
  const [category, setCategory] = useState('')
  const [cityId, setCityId] = useState<number | null>(null)
  const [sort, setSort] = useState<'popularity' | 'rating'>('popularity')
  const [page, setPage] = useState(1)
  const cities = useQuery({ queryKey: ['cities'], queryFn: () => get<CityInfo[]>('/cities') })
  const params = new URLSearchParams({ page: String(page), size: '12', sort })
  if (q) params.set('q', q)
  if (category) params.set('category', category)
  if (cityId != null) params.set('city_id', String(cityId))
  const list = useQuery({ queryKey: ['attractions', params.toString()], queryFn: () => get<ListResponse>(`/attractions?${params.toString()}`) })
  const pages = list.data ? Math.max(1, Math.ceil(list.data.total / list.data.size)) : 1

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      <h1 className="font-display text-3xl text-plum md:text-4xl">景点库</h1>
      <p className="mt-2 text-sm text-ink/70">给景点打分会直接改变你的画像和推荐结果。详情页可以评分、收藏、看相似景点。</p>
      <div className="mt-5 flex flex-wrap items-center gap-2">
        <input className="w-full max-w-xs rounded-full border-2 border-forest/30 bg-white px-4 py-2 outline-none focus:border-forest" placeholder="搜索景点名或标签" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} />
        <select className="rounded-full border-2 border-forest/30 bg-white px-4 py-2 text-sm outline-none focus:border-forest" value={cityId ?? ''} onChange={(e) => { setCityId(e.target.value ? Number(e.target.value) : null); setPage(1) }}>
          <option value="">全部城市</option>
          {(cities.data ?? []).map((c) => (
            <option key={c.city_id} value={c.city_id}>
              {c.name}
            </option>
          ))}
        </select>
        <select className="rounded-full border-2 border-forest/30 bg-white px-4 py-2 text-sm outline-none focus:border-forest" value={sort} onChange={(e) => setSort(e.target.value as 'popularity' | 'rating')}>
          <option value="popularity">按热度</option>
          <option value="rating">按评分</option>
        </select>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <Pill active={category === ''} onClick={() => { setCategory(''); setPage(1) }}>
          全部
        </Pill>
        {CATEGORIES.map((c) => (
          <Pill key={c} active={category === c} onClick={() => { setCategory(c); setPage(1) }}>
            {CATEGORY_EMOJI[c]} {c}
          </Pill>
        ))}
      </div>

      <div className="mt-6">
        {list.isLoading ? (
          <Loading />
        ) : list.error ? (
          <ErrorBox message={(list.error as Error).message} />
        ) : (
          <>
            <p className="mb-3 text-sm text-ink/60">共 {list.data?.total} 个景点</p>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {list.data?.items.map((a) => (
                <Link key={a.attraction_id} to={`/attractions/${a.attraction_id}`} className="card group overflow-hidden shadow-sm transition-transform hover:-translate-y-1">
                  <CategoryVisual category={a.category} name={a.name} imageUrl={a.image_url} showName={false} zoomOnHover className="h-44 w-full rounded-t-2xl" />
                  <div className="p-4">
                    <div className="flex items-center justify-between gap-2 text-xs text-ink/60">
                      <span className="rounded-full bg-mint px-2 py-0.5 font-semibold text-forest">{a.category}</span>
                      <span>{a.city}</span>
                    </div>
                    <h3 className="mt-2 text-lg font-bold group-hover:text-grape">{a.name}</h3>
                    <div className="mt-1 flex items-center gap-2 text-sm">
                      <Stars value={a.avg_rating} />
                      <span className="text-ink/60">{a.avg_rating.toFixed(1)}</span>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
            <div className="mt-6 flex items-center justify-center gap-3">
              <button type="button" className="btn btn-cream !py-2" disabled={page <= 1} onClick={() => setPage(page - 1)}>
                上一页
              </button>
              <span className="text-sm text-ink/70">
                第 {page} / {pages} 页
              </span>
              <button type="button" className="btn btn-cream !py-2" disabled={page >= pages} onClick={() => setPage(page + 1)}>
                下一页
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
