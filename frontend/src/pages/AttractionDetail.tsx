import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { get, post } from '@/lib/api'
import { track } from '@/lib/track'
import { useAuth } from '@/store/auth'
import { CategoryVisual, ErrorBox, Loading, Stars, TicketTag } from '@/components/ui'
import type { Attraction, HistoryItem } from '@/types'

type Review = { id: number; score: number; content: string; created_at: string; source: string }
type ReviewSummary = { total: number; buckets: Record<string, number>; keywords: string[]; samples: string[] }
type HistoryResponse = { ratings: HistoryItem[]; favorites: HistoryItem[] }

export function AttractionDetail() {
  const { id } = useParams()
  const attractionId = Number(id)
  const token = useAuth((s) => s.token)
  const qc = useQueryClient()
  const [myScore, setMyScore] = useState(0)
  const [note, setNote] = useState('')
  const a = useQuery({ queryKey: ['attraction', attractionId], queryFn: () => get<Attraction>(`/attractions/${attractionId}`) })
  const similar = useQuery({ queryKey: ['similar', attractionId], queryFn: () => get<Attraction[]>(`/attractions/${attractionId}/similar`) })
  const reviews = useQuery({ queryKey: ['reviews', attractionId], queryFn: () => get<Review[]>(`/attractions/${attractionId}/reviews`) })
  const summary = useQuery({ queryKey: ['review-summary', attractionId], queryFn: () => get<ReviewSummary>(`/attractions/${attractionId}/reviews/summary`) })
  const favIds = useQuery({ queryKey: ['fav-ids'], queryFn: () => get<number[]>('/favorites/ids'), enabled: !!token })
  const history = useQuery({ queryKey: ['me-history'], queryFn: () => get<HistoryResponse>('/me/history'), enabled: !!token })
  useEffect(() => {
    const mine = history.data?.ratings.find((r) => r.attraction_id === attractionId)
    if (mine?.score != null) setMyScore(mine.score)
  }, [history.data, attractionId])
  useEffect(() => {
    if (a.data) track('view_detail', { attraction_id: attractionId })
  }, [a.data, attractionId])

  async function rate(score: number) {
    setMyScore(score)
    setNote('')
    try {
      await post('/ratings', { attraction_id: attractionId, score })
      setNote(`已记录 ${score} 分，你的画像已更新`)
      await qc.invalidateQueries({ queryKey: ['me-profile'] })
      await qc.invalidateQueries({ queryKey: ['me-history'] })
      await qc.invalidateQueries({ queryKey: ['rec'] })
      await qc.invalidateQueries({ queryKey: ['attraction', attractionId] })
      track('rate', { attraction_id: attractionId })
    } catch (err) {
      setNote((err as Error).message)
    }
  }

  async function toggleFav() {
    await post('/favorites', { attraction_id: attractionId })
    await qc.invalidateQueries({ queryKey: ['fav-ids'] })
  }

  if (a.isLoading) return <div className="mx-auto max-w-5xl px-6 py-10"><Loading /></div>
  if (a.error) return <div className="mx-auto max-w-5xl px-6 py-10"><ErrorBox message={(a.error as Error).message} /></div>
  const d = a.data!

  return (
    <div className="mx-auto max-w-5xl px-6 py-8">
      <Link to="/attractions" className="text-sm font-semibold text-plum underline-offset-4 hover:underline">← 返回景点库</Link>
      <div className="mt-4 grid gap-6 md:grid-cols-[1fr_320px]">
        <div className="card p-6">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-mint px-2.5 py-0.5 text-xs font-semibold text-forest">{d.category}</span>
            <span className="text-sm text-ink/60">{d.city} · {d.address}</span>
          </div>
          <h1 className="mt-3 font-display text-3xl text-forest md:text-4xl">{d.name}</h1>
          <div className="mt-2 flex items-center gap-2 text-sm text-ink/70">
            <Stars value={d.avg_rating} />
            <span>{d.avg_rating.toFixed(1)}</span>
            <span>· {d.rating_count.toLocaleString()} 条评分</span>
            <TicketTag price={d.ticket_price} />
          </div>
          <p className="mt-4 leading-relaxed text-ink/80">{d.description}</p>
          <div className="mt-4 flex flex-wrap gap-1.5">
            {d.tags.map((t) => (
              <span key={t} className="rounded-full bg-lavender-light/60 px-2.5 py-0.5 text-xs text-plum">
                #{t}
              </span>
            ))}
          </div>
          <dl className="mt-5 grid grid-cols-2 gap-3 text-sm sm:grid-cols-3">
            {[
              ['开放时间', d.open_hours ?? '—'],
              ['建议游玩', d.suggested_duration ?? '—'],
              ['适游季节', d.suggested_seasons?.length ? d.suggested_seasons.map((m) => `${m} 月`).join(' / ') : '四季'],
            ].map(([k, v]) => (
              <div key={k} className="rounded-2xl bg-mint/40 px-3 py-2">
                <dt className="text-xs text-ink/60">{k}</dt>
                <dd className="font-semibold">{v}</dd>
              </div>
            ))}
          </dl>
        </div>
        <div className="space-y-4">
          <CategoryVisual category={d.category} name={d.name} imageUrl={d.image_url} className="h-72 w-full md:h-96" />
          <div className="card p-5">
            {token ? (
              <>
                <div className="font-semibold">我去过，打个分</div>
                <div className="mt-2 flex items-center gap-2">
                  <Stars value={myScore} onChange={(v) => void rate(v)} size="text-3xl" />
                  {myScore > 0 && <span className="text-sm text-forest">{myScore} 分</span>}
                </div>
                <button type="button" className="btn btn-cream mt-4 w-full !py-2" onClick={() => void toggleFav()}>
                  {favIds.data?.includes(attractionId) ? '★ 已收藏（点击取消）' : '☆ 收藏'}
                </button>
              </>
            ) : (
              <p className="text-sm text-ink/70">
                <Link to="/login" className="font-semibold text-grape underline-offset-4 hover:underline">登录</Link> 后可以评分、收藏，并实时看到画像变化。
              </p>
            )}
            {note && <p className="mt-3 text-sm text-forest">{note}</p>}
          </div>
        </div>
      </div>

      <section className="mt-10">
        <h2 className="font-display text-2xl text-plum">评分概览</h2>
        {summary.data && (
          <div className="mt-3 flex flex-wrap items-center gap-3">
            {Object.entries(summary.data.buckets).map(([k, v]) => (
              <span key={k} className="rounded-full bg-cream px-3 py-1 text-sm">
                {k} 星 · {v}
              </span>
            ))}
            {summary.data.keywords.map((k) => (
              <span key={k} className="rounded-full bg-lavender-light/60 px-3 py-1 text-sm text-plum">
                #{k}
              </span>
            ))}
          </div>
        )}
        <div className="mt-4 grid gap-3 md:grid-cols-3">
          {(reviews.data ?? []).slice(0, 6).map((r) => (
            <div key={r.id} className="card p-4">
              <Stars value={r.score} />
              <p className="mt-2 text-sm leading-relaxed text-ink/80">{r.content}</p>
              <p className="mt-2 text-xs text-ink/50">{r.source === 'simulated' ? '模拟用户' : r.source === 'demo' ? '演示账号' : '真实用户'} · {r.created_at.slice(0, 10)}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="mt-10">
        <h2 className="font-display text-2xl text-plum">喜欢这个的人，也可能喜欢</h2>
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          {(similar.data ?? []).slice(0, 6).map((s) => (
            <Link key={s.attraction_id} to={`/attractions/${s.attraction_id}`} className="card flex items-center gap-3 p-3 shadow-sm hover:bg-mint/30">
              <CategoryVisual category={s.category} name={s.name} imageUrl={s.image_url} showName={false} className="h-16 w-16 shrink-0" />
              <div>
                <div className="font-semibold">{s.name}</div>
                <div className="text-xs text-ink/60">{s.category} · {s.city}</div>
              </div>
            </Link>
          ))}
        </div>
      </section>
    </div>
  )
}
