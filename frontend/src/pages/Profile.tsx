import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import { CATEGORIES } from '@/lib/constants'
import { useAuth } from '@/store/auth'
import { ErrorBox, Loading, Radar, Stars } from '@/components/ui'
import type { HistoryItem, Profile } from '@/types'

type HistoryResponse = { ratings: HistoryItem[]; favorites: HistoryItem[] }

export function Profile() {
  const user = useAuth((s) => s.user)
  const profile = useQuery({ queryKey: ['me-profile'], queryFn: () => get<Profile>('/me/profile') })
  const history = useQuery({ queryKey: ['me-history'], queryFn: () => get<HistoryResponse>('/me/history') })

  if (profile.isLoading) return <div className="mx-auto max-w-5xl px-6 py-10"><Loading /></div>
  if (profile.error) return <div className="mx-auto max-w-5xl px-6 py-10"><ErrorBox message={(profile.error as Error).message} /></div>
  const p = profile.data!
  const counts = p.stats.category_counts
  const maxCount = Math.max(1, ...Object.values(counts))

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      <h1 className="font-display text-3xl text-plum md:text-4xl">{user?.is_seed ? `${p.seed_title}（${p.seed_role}）` : p.nickname} 的旅行画像</h1>
      <p className="mt-2 text-sm text-ink/70">由你的评分和收藏实时计算。每次打分都会让雷达图变形。</p>

      <div className="mt-6 grid gap-5 lg:grid-cols-[360px_1fr]">
        <div className="card p-5">
          <Radar values={p.preference_vector} labels={CATEGORIES} />
          <div className="mt-2 flex flex-wrap justify-center gap-1.5">
            {p.labels.map((l) => (
              <span key={l} className="rounded-full bg-mint px-3 py-1 text-xs font-semibold text-forest">
                {l}
              </span>
            ))}
          </div>
        </div>
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            {[
              ['评分', p.stats.rating_count],
              ['收藏', p.stats.favorite_count],
              ['平均打分', p.stats.avg_score == null ? '—' : p.stats.avg_score.toFixed(1)],
              ['覆盖类型', p.stats.distinct_categories],
            ].map(([k, v]) => (
              <div key={String(k)} className="card p-4">
                <div className="font-display text-2xl text-forest">{v}</div>
                <div className="text-xs text-ink/60">{k}</div>
              </div>
            ))}
          </div>
          <div className="card p-5">
            <h2 className="font-semibold">偏好向量（相对强度）</h2>
            <p className="mt-1 text-xs text-ink/50">以你最强的偏好为 100%，负值表示低于平均水平。</p>
            <div className="mt-3 space-y-2">
              {(() => {
                const vals = CATEGORIES.map((c) => p.preference_vector[c] ?? 0)
                const maxV = Math.max(...vals, 0.0001)
                const minV = Math.min(...vals, 0)
                const span = Math.max(0.0001, maxV - minV)
                return CATEGORIES.map((c) => {
                  const w = p.preference_vector[c] ?? 0
                  const pct = Math.max(0, Math.min(1, (w - minV) / span))
                  return (
                    <div key={c} className="flex items-center gap-2 text-sm">
                      <span className="w-24 text-ink/70">{c}</span>
                      <span className="h-3 flex-1 overflow-hidden rounded-full bg-ink/10">
                        <span className="block h-full rounded-full bg-terra" style={{ width: `${Math.round(pct * 100)}%` }} />
                      </span>
                      <span className="w-10 text-right tabular-nums text-ink/60">{Math.round(pct * 100)}%</span>
                    </div>
                  )
                })
              })()}
            </div>
          </div>
          <div className="card p-5">
            <h2 className="font-semibold">你打过分最多的类型</h2>
            <div className="mt-3 space-y-2">
              {Object.entries(counts)
                .sort((a, b) => b[1] - a[1])
                .slice(0, 5)
                .map(([c, n]) => (
                  <div key={c} className="flex items-center gap-2 text-sm">
                    <span className="w-24 text-ink/70">{c}</span>
                    <span className="h-3 flex-1 overflow-hidden rounded-full bg-ink/10">
                      <span className="block h-full rounded-full bg-forest" style={{ width: `${Math.round((n / maxCount) * 100)}%` }} />
                    </span>
                    <span className="w-8 text-right tabular-nums">{n}</span>
                  </div>
                ))}
            </div>
          </div>
        </div>
      </div>

      <div className="mt-8 grid gap-5 md:grid-cols-2">
        <div className="card p-5">
          <h2 className="font-semibold">最近的评分</h2>
          <ul className="mt-3 divide-y divide-ink/10">
            {(history.data?.ratings ?? []).slice(0, 8).map((r) => (
              <li key={r.attraction_id + r.created_at} className="flex items-center justify-between py-2 text-sm">
                <Link to={`/attractions/${r.attraction_id}`} className="font-medium hover:text-grape">
                  {r.name}
                </Link>
                <Stars value={r.score ?? 0} />
              </li>
            ))}
            {!history.data?.ratings.length && <li className="py-2 text-sm text-ink/60">还没有评分。</li>}
          </ul>
        </div>
        <div className="card p-5">
          <h2 className="font-semibold">收藏</h2>
          <ul className="mt-3 flex flex-wrap gap-2">
            {(history.data?.favorites ?? []).map((f) => (
              <li key={f.attraction_id}>
                <Link to={`/attractions/${f.attraction_id}`} className="rounded-full bg-lavender-light/60 px-3 py-1 text-sm text-plum hover:bg-mint">
                  {f.name}
                </Link>
              </li>
            ))}
            {!history.data?.favorites.length && <li className="text-sm text-ink/60">还没有收藏。</li>}
          </ul>
        </div>
      </div>
    </div>
  )
}
