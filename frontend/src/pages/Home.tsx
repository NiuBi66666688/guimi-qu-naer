import { Link, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { get, post } from '@/lib/api'
import { track } from '@/lib/track'
import { useAuth } from '@/store/auth'
import { Button, ErrorBox, Loading, Reveal, StickerNumber } from '@/components/ui'
import type { HomeStats, SeedAccount, User } from '@/types'

export function Home() {
  const navigate = useNavigate()
  const setAuth = useAuth((s) => s.setAuth)
  const stats = useQuery({ queryKey: ['home-stats'], queryFn: () => get<HomeStats>('/home/stats') })
  const seeds = useQuery({ queryKey: ['seeds'], queryFn: () => get<SeedAccount[]>('/auth/seeds') })

  async function demoLogin(username: string) {
    const r = await post<{ access_token: string; user: User }>('/auth/demo-login', { username })
    setAuth(r.access_token, r.user)
    track('demo_login', { experiment_group: username })
    navigate('/recommend')
  }

  return (
    <>
      {/* 首屏 */}
      <section className="relative overflow-hidden bg-lavender pb-16 pt-10 md:pb-24 md:pt-16">
        <div className="mx-auto max-w-6xl px-6">
          <Reveal>
            <span className="rounded-full bg-cream px-4 py-1.5 text-sm font-semibold text-plum">智慧旅游推荐系统・课程设计 2026</span>
          </Reveal>
          <Reveal delay={0.05}>
            <h1 className="mt-6 font-display text-5xl leading-[1.05] text-plum md:text-7xl lg:text-8xl">
              闺蜜，
              <br />
              您去哪啊？
            </h1>
          </Reveal>
          <Reveal delay={0.1}>
            <p className="mt-6 max-w-2xl text-lg text-ink/80">
              告诉我你喜欢什么、现在在哪，我用 基于内容、ItemCF 和 NCF 三种思路给你排一份“去了不后悔”的景点清单，并且说清楚每一条推荐的理由。
            </p>
          </Reveal>
          <Reveal delay={0.15}>
            <div className="mt-8 flex flex-wrap gap-3">
              <a href="#seeds" className="btn btn-grape">
                以演示身份体验 ↓
              </a>
              <Link to="/register" className="btn btn-cream">
                注册新账号，从零开始
              </Link>
              <Link to="/about" className="btn border-2 border-forest/30 bg-transparent text-forest">
                系统做了什么？
              </Link>
            </div>
          </Reveal>
          <Reveal delay={0.2}>
            <div className="mt-8 flex flex-wrap gap-2 text-sm text-plum/80">
              {['冷启动也能推', '五种算法可切换', '推荐理由可解释', '实时更新画像'].map((t) => (
                <span key={t} className="rounded-full border border-plum/30 px-3 py-1">
                  {t}
                </span>
              ))}
            </div>
          </Reveal>
        </div>
      </section>

      {/* 数字卡 */}
      <section className="bg-cream py-14">
        <div className="mx-auto grid max-w-6xl grid-cols-2 gap-4 px-6 md:grid-cols-4">
          {stats.isLoading ? (
            <Loading />
          ) : stats.error || !stats.data ? (
            <ErrorBox message={(stats.error as Error)?.message || '统计暂时不可用'} />
          ) : (
            <>
              <StickerNumber value={stats.data.attractions} label="个景点" />
              <StickerNumber value={stats.data.cities} label="座城市" suffix=" 城" />
              <StickerNumber value={stats.data.users} label="位旅行者（含模拟）" />
              <StickerNumber value={stats.data.ratings} label="条评分" />
            </>
          )}
        </div>
      </section>

      {/* 演示身份 */}
      <section id="seeds" className="bg-lavender-light/50 py-16">
        <div className="mx-auto max-w-6xl px-6">
          <Reveal>
            <h2 className="font-display text-3xl text-plum md:text-4xl">挑一个“闺蜜”，直接看她会被推荐什么</h2>
            <p className="mt-3 text-ink/75">九个演示账号各自有真实的浏览、评分和收藏历史。登录后右上角能看到身份，推荐页可以切换算法，对比页能看到同一身份下五种算法的差别。</p>
          </Reveal>
          {seeds.error ? (
            <ErrorBox message={(seeds.error as Error).message} />
          ) : (
            <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {(seeds.data ?? []).map((s, i) => (
                <Reveal key={s.username} delay={i * 0.03}>
                  <button type="button" onClick={() => void demoLogin(s.username)} className="card group flex w-full flex-col p-5 text-left shadow-sm transition-transform hover:-translate-y-1 hover:shadow-md">
                    <div className="flex items-center justify-between">
                      <span className="font-display text-lg text-forest">{s.title}</span>
                      <span className="text-xs text-ink/50">{s.city ?? '未定位'}</span>
                    </div>
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {s.labels.map((l) => (
                        <span key={l} className="rounded-full bg-mint/70 px-2.5 py-0.5 text-xs font-medium text-forest">
                          {l}
                        </span>
                      ))}
                    </div>
                    <div className="mt-4 flex items-center justify-between text-sm">
                      <span className="text-ink/60">已有 {s.rating_count} 条评分</span>
                      <span className="rounded-full bg-grape px-3 py-1 font-semibold text-white group-hover:bg-plum">用这个身份进入 →</span>
                    </div>
                  </button>
                </Reveal>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* 三个能力入口 */}
      <section className="bg-cream py-16">
        <div className="mx-auto max-w-6xl px-6">
          <Reveal>
            <h2 className="font-display text-3xl text-forest md:text-4xl">系统想让你看见的三件事</h2>
          </Reveal>
          <div className="mt-8 grid gap-5 md:grid-cols-3">
            {[
              { to: '/recommend', n: '01', t: '推荐会随你变', d: '切换五种算法、换城市、开定位，列表和理由都会变；点“为什么推荐”能看到每一项打分。' },
              { to: '/me', n: '02', t: '画像是怎么长出来的', d: '你的每一次评分都会改写偏好向量；雷达图、标签和统计实时更新，不是写死的。' },
              { to: '/lab/compare', n: '03', t: '算法到底差在哪', d: '同一身份、同一位置，五种算法并排比较，并给出离线指标与冷启动结果。' },
            ].map((c, i) => (
              <Reveal key={c.to} delay={i * 0.08}>
                <Link to={c.to} className="card block h-full p-6 shadow-sm transition-transform hover:-translate-y-1 hover:shadow-md">
                  <div className="sticker font-display text-3xl text-grape">{c.n}</div>
                  <h3 className="mt-4 text-xl font-bold">{c.t}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-ink/70">{c.d}</p>
                </Link>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      <section className="bg-lavender py-14 text-center">
        <div className="mx-auto max-w-3xl px-6">
          <h2 className="font-display text-3xl text-plum md:text-5xl">先选个闺蜜，再去对比算法。</h2>
          <div className="mt-6 flex justify-center gap-3">
            <a href="#seeds" className="btn btn-cream">
              回到演示身份
            </a>
            <Button variant="grape" onClick={() => document.getElementById('seeds')?.scrollIntoView({ behavior: 'smooth' })}>
              挑一个身份开始
            </Button>
          </div>
        </div>
      </section>
    </>
  )
}
