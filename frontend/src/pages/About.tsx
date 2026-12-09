import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import { AUTHOR } from '@/lib/constants'
import { useUi } from '@/store/auth'
import { Accordion, ErrorBox, Loading } from '@/components/ui'
import type { DataInfo } from '@/types'

export function About() {
  const dataMode = useUi((s) => s.dataMode)
  const info = useQuery({ queryKey: ['data-info'], queryFn: () => get<DataInfo>('/meta/data-info') })

  return (
    <div className="mx-auto max-w-4xl px-6 py-10">
      <h1 className="font-display text-3xl text-plum md:text-4xl">这个系统到底做了什么</h1>
      <p className="mt-3 leading-relaxed text-ink/80">
        这是一个课程设计作品：用五种方法给同一位旅行者推荐景点，并把推荐理由、用户画像和算法差异展示出来，方便比较“推荐系统”到底在哪些地方起作用。前端只是一个壳，核心逻辑都在后端的推荐引擎里。
      </p>

      <h2 className="mt-8 font-display text-2xl text-forest">推荐链路</h2>
      <ol className="mt-3 space-y-2 text-sm leading-relaxed">
        {[
          ['画像', '把你的评分、收藏和注册时选的类型合成一个 10 维偏好向量，并用标签概括（如“历史文化控”）。'],
          ['候选召回', '热门榜（所有人一样）、基于内容（类型相似 + 文本相似）、ItemCF（共访相似）、NCF（GMF + MLP 打分）。'],
          ['混合重排', '把 NCF 0.45、ItemCF 0.25、内容 0.10、类型匹配 0.15、热度 0.05 加权，再乘以 100 公里尺度 的距离衰减和季节因子。'],
          ['解释', '每条推荐给出主因（类型匹配 / 相似用户喜欢 / 文本相似 / 距离近）与分项得分；可选用大模型把理由写得更像人话，未配置时自动回退规则文本。'],
        ].map(([t, d]) => (
          <li key={t} className="card p-4">
            <span className="font-semibold text-forest">{t}：</span>
            {d}
          </li>
        ))}
      </ol>

      <h2 className="mt-8 font-display text-2xl text-forest">数据与边界</h2>
      {info.isLoading ? (
        <Loading />
      ) : info.error ? (
        <ErrorBox message={(info.error as Error).message} />
      ) : info.data ? (
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <div className="card p-4 text-sm">
            <div className="font-semibold">当前数据模式：{dataMode === 'mock' ? '演示样例库' : '真实数据'}</div>
            <div className="mt-1 text-ink/70">
              评分来源：{Object.entries(info.data.rating_sources).map(([k, v]) => `${k} ${v}`).join(' · ')}
            </div>
            <div className="mt-1 text-ink/70">
              真实占比 {Math.round(info.data.real_ratio * 100)}% · 模拟占比 {Math.round(info.data.simulated_ratio * 100)}%
            </div>
          </div>
          <div className="card p-4 text-sm">
            <div className="font-semibold">来源</div>
            <ul className="mt-1 list-disc space-y-1 pl-5 text-ink/70">
              {info.data.sources.map((s) => (
                <li key={s.name}>
                  {s.name}（{s.license}）：{s.use}
                </li>
              ))}
            </ul>
          </div>
          <div className="card p-4 text-sm sm:col-span-2">
            <div className="font-semibold">需要你知道的局限</div>
            <ul className="mt-1 list-disc space-y-1 pl-5 text-ink/70">
              {info.data.notes.map((n) => (
                <li key={n}>{n}</li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}

      <h2 className="mt-8 font-display text-2xl text-forest">常见问题</h2>
      <div className="mt-3">
        <Accordion
          items={[
            { title: '为什么同一个账号切换算法，列表完全不同？', body: '五种算法用的信号不同：热门榜只看整体热度；基于内容只看你的偏好向量；ItemCF 和 NCF 从其他用户的评分模式学习；混合重排把以上加起来并考虑距离。差异本身就是这个系统要展示的东西。' },
            { title: '新注册什么都没评过分，推荐准吗？', body: '这就是冷启动问题。系统用注册时选的类型和年龄段先做基于内容的推荐；一旦你打了 3–5 个分，画像向量就会被你的行为主导。' },
            { title: '演示数据是假的吗？', body: '演示模式下的景点、用户和评分是为展示系统行为而生成的样例库，评分来源分为真实、模拟与演示账号三类，接口会标注来源。接入真实数据集后切换到真实模式即可，不需要改代码。' },
            { title: '为什么 NCF 有时会提示“回退”？', body: 'NCF 需要先用评分数据训练并导出模型；模型缺失或与当前数据池不一致时，系统自动回退到基于内容，保证接口永远可用。' },
          ]}
        />
      </div>

      <p className="mt-10 text-sm text-ink/60">
        代码与作者：
        <a className="ml-1 font-semibold text-grape underline-offset-4 hover:underline" href={AUTHOR.github} target="_blank" rel="noreferrer">
          {AUTHOR.github}
        </a>
        ・
        <a className="font-semibold text-grape underline-offset-4 hover:underline" href={`mailto:${AUTHOR.email}`}>
          {AUTHOR.email}
        </a>
      </p>
    </div>
  )
}
