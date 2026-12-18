import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { get } from '@/lib/api'
import { useAuth } from '@/store/auth'
import { ErrorBox, Loading, Pill, Tabs } from '@/components/ui'
import type { CompareResponse, MetricsResponse } from '@/types'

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

export function Compare() {
  const user = useAuth((s) => s.user)
  const [dataset, setDataset] = useState<DatasetKey>('tourism')
  const cmp = useQuery({ queryKey: ['compare', user?.id], queryFn: () => get<CompareResponse>(`/lab/compare?k=8`) })
  const metrics = useQuery({
    queryKey: ['metrics', dataset],
    queryFn: () => get<MetricsResponse>(dataset === 'tourism' ? '/lab/metrics' : `/lab/metrics?dataset=${dataset}`),
  })

  const popularIds = new Set(cmp.data?.columns.find((c) => c.algorithm === 'popular')?.items.map((i) => i.attraction_id) ?? [])

  return (
    <div className="mx-auto max-w-7xl px-6 py-8">
      <h1 className="font-display text-3xl text-plum md:text-4xl">同一个你，五种算法</h1>
      <p className="mt-2 max-w-3xl text-sm text-ink/70">
        当前身份：<span className="font-semibold text-forest">{cmp.data?.user.nickname}</span>（{cmp.data?.user.labels.join('、') || '新用户'}）。五种算法各自取前 8 个，绿标表示“只有这种算法推出来”的景点，也就是热门榜里没有的个性化部分。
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
            <Tabs tabs={[...DATASET_TABS]} value={dataset} onChange={setDataset} />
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

      {cmp.isLoading ? (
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
      )}

      <div className="mt-8 grid gap-4 md:grid-cols-3">
        {[
          ['热门榜', '所有人看到的是同一份榜单，新用户也能用，但毫无个性化。'],
          ['基于内容', '根据你打过高分的景点类型与文本找相似，冷启动即可用，理由最清楚。'],
          ['ItemCF 与 NCF', '从“喜欢你喜欢的景点的人还喜欢什么”中学习，需要足够多的评分；NCF 训练不足时会回退。'],
        ].map(([t, d]) => (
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
