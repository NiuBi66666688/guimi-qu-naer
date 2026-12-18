import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { get } from '@/lib/api'
import { useAuth } from '@/store/auth'
import { ErrorBox, Loading, Pill, Tabs } from '@/components/ui'
import type { CompareResponse, MetricsResponse, MovieCompareResponse } from '@/types'

const METHOD_LABEL: Record<string, string> = { popular: '热门榜', content: '基于内容', itemcf: 'ItemCF', ncf: 'NCF', hybrid: '混合重排', 'hybrid+loc': '混合 + 距离' }

const DATASET_TABS = [
  { key: 'tourism', label: '智慧旅游数据集' },
  { key: 'movielens', label: 'MovieLens 100K' },
] as const
type DatasetKey = (typeof DATASET_TABS)[number]['key']

const METRIC_LABEL: Record<string, string> = { mrr: 'MRR', 'precision@10': 'precision@10', 'recall@10': 'recall@10', 'f1@10': 'f1@10' }
const metricHeader = (k: string) =>
  k.startsWith('hit@')
    ? `hit@${k.slice(4)}（留出的条目进前 ${k.slice(4)}）`
    : k.startsWith('coverage@')
      ? `coverage@${k.slice(9)}（被推荐过的条目占比）`
      : (METRIC_LABEL[k] ?? k)

const MAX_GENRE_PICKS = 5

const INFO_CARDS: Record<DatasetKey, [string, string][]> = {
  tourism: [
    ['热门榜', '所有人看到的是同一份榜单，新用户也能用，但毫无个性化。'],
    ['基于内容', '根据你打过高分的景点类型与文本找相似，冷启动即可用，理由最清楚。'],
    ['ItemCF 与 NCF', '从“喜欢你喜欢的景点的人还喜欢什么”中学习，需要足够多的评分；NCF 训练不足时会回退。'],
  ],
  movielens: [
    ['热门榜', '所有人看到的是同一份榜单，新用户也能用，但毫无个性化。'],
    ['基于内容', '根据分身打过高分的电影题材（19 个题材标记）找相似的片子，冷启动即可用，理由最清楚。'],
    ['ItemCF 与 NCF', '从“看过与你相同电影的人还喜欢什么”中学习，需要足够多的评分；NCF 在稀疏评分上表现一般时会回退。'],
  ],
}

function MoviePanel({
  data,
  loading,
  error,
  selectedGenres,
  isCustom,
  onToggle,
  onReset,
}: {
  data?: MovieCompareResponse
  loading: boolean
  error: Error | null
  selectedGenres: string[]
  isCustom: boolean
  onToggle: (key: string) => void
  onReset: () => void
}) {
  if (loading) return <Loading label="正在 MovieLens 100K 里找你的观影分身，并让五种算法各算一遍…" />
  if (error) return <ErrorBox message={error.message} />
  if (!data) return null

  const tw = data.twin
  const popularIds = new Set(data.columns.find((c) => c.algorithm === 'popular')?.items.map((i) => i.movie_id) ?? [])

  return (
    <>
      <div className="mt-6 rounded-3xl bg-cream p-5 shadow-sm">
        <div className="text-xs text-ink/50">你的观影分身 · 从 943 位 MovieLens 观众中按题材口味匹配</div>
        <div className="mt-1 font-display text-xl text-forest">
          MovieLens 观众 #{tw.ml_user_id}
          <span className="ml-2 text-sm font-normal text-ink/60">
            {tw.age} 岁 · {tw.gender} · {tw.occupation} · 评过 {tw.n_ratings} 部
          </span>
        </div>
        <p className="mt-1.5 text-sm text-ink/70">
          你的旅行画像映射到电影题材：<span className="font-medium text-forest">{data.mapped_genres.join(' / ')}</span>
          ；分身的口味：<span className="font-medium text-forest">{tw.top_genres.join(' / ')}</span>
          {tw.shared_genres.length > 0 && <>；共同点：{tw.shared_genres.join('、')}</>}
          ；口味匹配度 <span className="font-semibold text-forest">{Math.round(tw.match * 100)}%</span>。
        </p>
        <div className="mt-4 border-t border-ink/10 pt-3">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="mr-1 text-xs text-ink/60">微调口味：</span>
            {data.genre_options.map((g) => (
              <Pill key={g.key} active={selectedGenres.includes(g.key)} onClick={() => onToggle(g.key)}>
                {g.label}
              </Pill>
            ))}
            {isCustom && (
              <button type="button" onClick={onReset} className="ml-1 text-xs text-forest underline underline-offset-2">
                恢复画像默认
              </button>
            )}
          </div>
          <p className="mt-2 text-xs text-ink/50">
            点选题材（最多 {MAX_GENRE_PICKS} 个）会重新匹配最像的 MovieLens 观众，并重算下面五列；不选时按你的旅行画像自动映射。
          </p>
        </div>
      </div>

      <div className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-5">
        {data.columns.map((col) => (
          <div key={col.algorithm} className="card flex flex-col p-4">
            <div className="font-display text-lg text-forest">{col.label}</div>
            <div className="mt-1 text-xs text-ink/50">{col.items.length} 部</div>
            <ol className="mt-3 flex-1 space-y-2">
              {col.items.map((it, idx) => (
                <li key={it.movie_id} className="rounded-2xl bg-mint/30 p-3">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold">
                      {idx + 1}. {it.title}
                    </span>
                  </div>
                  {!popularIds.has(it.movie_id) && col.algorithm !== 'popular' && (
                    <div className="mt-1">
                      <Pill active>个性化</Pill>
                    </div>
                  )}
                  <div className="mt-1 text-xs text-ink/60">
                    {it.year ?? '—'} · {it.genres.join(' / ')}
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs text-forest">
                    均分 {it.avg_rating.toFixed(1)} · {it.rating_count} 人评
                  </p>
                </li>
              ))}
            </ol>
            {col.fallback_note && <p className="mt-2 text-xs text-ink/50">{col.fallback_note}</p>}
          </div>
        ))}
      </div>
    </>
  )
}

export function Compare() {
  const user = useAuth((s) => s.user)
  const [dataset, setDataset] = useState<DatasetKey>('tourism')
  const [genrePick, setGenrePick] = useState<string[] | null>(null)

  const cmp = useQuery({ queryKey: ['compare', user?.id], queryFn: () => get<CompareResponse>(`/lab/compare?k=8`) })
  const movieGenres = genrePick && genrePick.length ? genrePick.join(',') : ''
  const movieCmp = useQuery({
    queryKey: ['compare-movie', user?.id, movieGenres],
    queryFn: () => get<MovieCompareResponse>(`/lab/compare?dataset=movielens&k=8${movieGenres ? `&genres=${encodeURIComponent(movieGenres)}` : ''}`),
    enabled: dataset === 'movielens',
  })
  const metrics = useQuery({
    queryKey: ['metrics', dataset],
    queryFn: () => get<MetricsResponse>(dataset === 'tourism' ? '/lab/metrics' : `/lab/metrics?dataset=${dataset}`),
  })

  const popularIds = new Set(cmp.data?.columns.find((c) => c.algorithm === 'popular')?.items.map((i) => i.attraction_id) ?? [])

  const selectedGenres = genrePick ?? movieCmp.data?.default_genres ?? []
  const toggleGenre = (key: string) => {
    let next: string[]
    if (selectedGenres.includes(key)) next = selectedGenres.filter((g) => g !== key)
    else if (selectedGenres.length >= MAX_GENRE_PICKS) return
    else next = [...selectedGenres, key]
    setGenrePick(next.length ? next : [])
  }

  return (
    <div className="mx-auto max-w-7xl px-6 py-8">
      <h1 className="font-display text-3xl text-plum md:text-4xl">同一个你，五种算法</h1>
      <p className="mt-2 max-w-3xl text-sm text-ink/70">
        当前身份：<span className="font-semibold text-forest">{cmp.data?.user.nickname}</span>（{cmp.data?.user.labels.join('、') || '新用户'}）。
        {dataset === 'tourism'
          ? '五种算法各自取前 8 个，绿标表示“只有这种算法推出来”的景点，也就是热门榜里没有的个性化部分。'
          : '系统把你的旅行画像翻译成电影题材口味，在 MovieLens 100K 的 943 位观众里找到和你最像的一位“观影分身”，五种算法各自为他取前 8 部电影；绿标表示“只有这种算法推出来”的电影。'}
      </p>

      {metrics.data?.available && metrics.data.methods && (
        <div className="mt-5 overflow-x-auto rounded-3xl bg-cream p-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-semibold">
              离线评估（留一法，{metrics.data.methods.length} 种方法）
              <span className="ml-2 text-xs font-normal text-ink/60">
                {metrics.data.dataset_label}
                {metrics.data.n_users != null && ` · ${metrics.data.n_users} 用户 / ${metrics.data.n_items} 条目 / ${metrics.data.n_ratings} 条评分`}
              </span>
            </h2>
            <Tabs
              tabs={[...DATASET_TABS]}
              value={dataset}
              onChange={(k) => {
                setDataset(k)
                setGenrePick(null)
              }}
            />
          </div>
          <table className="mt-2 w-full text-sm">
            <thead>
              <tr className="text-left text-ink/60">
                <th className="py-1 pr-4">方法</th>
                {Object.keys(metrics.data.metrics?.[metrics.data.methods[0]] ?? {}).map((k) => (
                  <th key={k} className="py-1 pr-4">
                    {metricHeader(k)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {metrics.data.methods.map((m) => (
                <tr key={m} className="border-t border-ink/10">
                  <td className="py-1.5 pr-4 font-medium">{METHOD_LABEL[m] ?? m}</td>
                  {Object.entries(metrics.data.metrics?.[m] ?? {}).map(([k, v]) => (
                    <td key={k} className="py-1.5 pr-4 tabular-nums">
                      {typeof v === 'number' ? v.toFixed(4) : String(v)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-xs text-ink/60">
            NCF 评分预测：RMSE {metrics.data.ncf_rmse?.toFixed(4)} · MAE {metrics.data.ncf_mae?.toFixed(4)}。precision / recall / F1 为 top-10 排序指标；留一法每人只有 1 条留出相关项，recall@10 与 hit@10 数值相同。
            {dataset === 'movielens' && ' 电影数据集没有季节与地理位置特征，内容特征取 19 个题材标记，混合重排由内容 + 热度 + ItemCF + NCF 组成。'}
          </p>
        </div>
      )}

      {dataset === 'tourism' ? (
        cmp.isLoading ? (
          <Loading label="正在让五种算法各自算一遍…" />
        ) : cmp.error ? (
          <ErrorBox message={(cmp.error as Error).message} />
        ) : (
          <div className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-5">
            {cmp.data?.columns.map((col) => (
              <div key={col.algorithm} className="card flex flex-col p-4">
                <div className="font-display text-lg text-forest">{col.label}</div>
                <div className="mt-1 text-xs text-ink/50">{col.items.length} 条</div>
                <ol className="mt-3 flex-1 space-y-2">
                  {col.items.map((it, idx) => (
                    <li key={it.attraction_id} className="rounded-2xl bg-mint/30 p-3">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold">
                          {idx + 1}. {it.name}
                        </span>
                      </div>
                      {!popularIds.has(it.attraction_id) && col.algorithm !== 'popular' && (
                        <div className="mt-1">
                          <Pill active>个性化</Pill>
                        </div>
                      )}
                      <div className="mt-1 text-xs text-ink/60">
                        {it.category} · {it.city}
                        {it.distance_km != null && ` · ${it.distance_km} 公里`}
                      </div>
                      <p className="mt-1 line-clamp-2 text-xs text-forest">{it.reason}</p>
                    </li>
                  ))}
                </ol>
              </div>
            ))}
          </div>
        )
      ) : (
        <MoviePanel
          data={movieCmp.data}
          loading={movieCmp.isLoading}
          error={movieCmp.error as Error | null}
          selectedGenres={selectedGenres}
          isCustom={genrePick !== null}
          onToggle={toggleGenre}
          onReset={() => setGenrePick(null)}
        />
      )}

      <div className="mt-8 grid gap-4 md:grid-cols-3">
        {INFO_CARDS[dataset].map(([t, d]) => (
          <div key={t} className="card p-5">
            <div className="font-semibold">{t}</div>
            <p className="mt-1 text-sm text-ink/70">{d}</p>
          </div>
        ))}
      </div>
      {!metrics.data?.available && <p className="mt-4 text-xs text-ink/50">离线评估结果尚未生成：在 backend 目录运行 ml/evaluate.py（旅游数据集）或 ml/evaluate_movielens.py（MovieLens 100K）后会在 experiments/ 下产出并显示在这里。</p>}
    </div>
  )
}