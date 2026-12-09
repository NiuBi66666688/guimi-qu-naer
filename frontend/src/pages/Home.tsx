import { useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { get, post } from '@/lib/api'
import { track } from '@/lib/track'
import { useAuth } from '@/store/auth'
import { Accordion, Button, CategoryVisual, ErrorBox, Loading, Reveal, StickerNumber, TicketTag } from '@/components/ui'
import { CATEGORIES, CATEGORY_EMOJI } from '@/lib/constants'
import type { Attraction, CityInfo, HomeStats, SeedAccount, User } from '@/types'

type ListResponse = { total: number; page: number; size: number; items: Attraction[] }
type InspireTab = 'hot' | 'rating' | 'type' | 'season'

/* 首屏拼贴：真实数据集里带图的景点（去哪儿图片，无防盗链） */
const HERO_PHOTOS = [
  { name: '九寨沟风景区', category: '自然风光', city: '阿坝', url: 'https://img1.qunarzz.com/travel/d4/1611/17/a44565d15f4977b5.jpg_480x360x95_35048e9b.jpg' },
  { name: '秦始皇帝陵博物院', category: '博物馆与展馆', city: '西安', url: 'https://img1.qunarzz.com/travel/d9/1610/ae/a638ae1167b652b5.jpg_480x360x95_08f778ec.jpg' },
  { name: '丽江古城', category: '古镇古村', city: '丽江', url: 'https://tr-osdcp.qunarzz.com/tr-osd-tr-space/img/04cae8d4a8f30246fd9e6a8d34135485.jpg_480x360x95_cee2b10f.jpg' },
]

const STEPS = [
  { n: '01', t: '画像', d: '你的评分、收藏、年龄段和常住城市，汇成一个十维偏好向量。', f: 'pref = 0.6·显式偏好 + 0.4·历史评分' },
  { n: '02', t: '召回', d: '从 6,761 个景点里先取候选：同类型、相似用户喜欢过、文本描述相近的。', f: '候选 ≈ 类型偏好 ∪ ItemCF 邻居 ∪ TF-IDF 近邻' },
  { n: '03', t: '打分', d: '七路信号各自归一化后加权，权重是用留一法在真实评分上比较出来的。', f: '0.10·NCF + 0.20·ItemCF + 0.20·内容 + 0.20·类型 + 0.20·热度 + 0.10·季节' },
  { n: '04', t: '重排', d: '乘上距离因子，再限制同一类型扎堆；列表里每一条都能追溯到分数。', f: '距离因子 = 0.5 + 0.5·e^(−d / 100 km)' },
  { n: '05', t: '解释', d: '每条推荐附一句理由和七项打分：是“你喜欢这个类型”，还是“和你相似的人也喜欢”。', f: 'reason_source ∈ {类型, 文本, 协同, 热门, 季节}' },
  { n: '06', t: '反馈', d: '你打的每一分都写回画像，下一次推荐立刻不同——不是写死的演示。', f: 'pref ← pref + α·(评分 − 均值)' },
]

const FAQ = [
  { title: '数据从哪里来？', body: '景点来自去哪儿公开数据集（349 座城市、33,174 条，去重后每城保留信息最完整的前 20 条，共 6,761 条），坐标用维基百科 POI 补齐；评分由 1,200 位带口味标签的模拟用户生成，报告里会如实标明哪些是真实数据、哪些是模拟。' },
  { title: '推荐为什么会变？', body: '切换算法、换城市、打开定位、给景点打分，都会改变输入：算法决定用哪路信号，城市和定位决定距离因子，评分直接改写偏好向量。' },
  { title: '五种算法该怎么选？', body: '冷启动（新用户、评分很少）用基于内容；有一定评分后用 ItemCF 或混合重排；NCF 需要更多评分才能发挥作用。对比页可以把同一身份下五种算法并排看，并附离线指标。' },
  { title: '不用登录能用吗？', body: '景点库、数据说明和算法介绍无需登录；推荐、画像和对比需要身份，可以直接用九个演示账号之一进入。' },
  { title: '位置信息怎么用？', body: '只用来算直线距离：距离因子随距离衰减，100 公里处衰减到一半。位置只保存在本次会话，不会上传。' },
  { title: '和普通旅游网站的区别？', body: '旅游网站给你“热门榜”，人人相同；这里给每个人的列表都不一样，并且说得出每一条为什么出现在你面前。' },
]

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

  const scale = stats.data
    ? [`${stats.data.attractions.toLocaleString()} 个景点`, `${stats.data.cities} 座城市`, `${stats.data.users.toLocaleString()} 位旅行者`, `${stats.data.ratings.toLocaleString()} 条评分`, '10 种景点类型', '5 种推荐算法']
    : []

  return (
    <>
      {/* 2 首屏：奶白底 + 左文右图（Flyward 拼贴 / Banff 照片） */}
      <section className="relative overflow-hidden">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-6 pb-14 pt-8 md:grid-cols-[1.05fr_1fr] md:pb-20 md:pt-12">
          <div>
            <Reveal>
              <span className="text-xs font-semibold uppercase tracking-[0.18em] text-terra">智慧旅游推荐系统 · 课程设计 2026</span>
            </Reveal>
            <Reveal delay={0.05}>
              <h1 className="mt-5 font-display text-5xl leading-[1.08] text-plum md:text-6xl lg:text-7xl">
                闺蜜，
                <br />
                您去哪啊？
              </h1>
            </Reveal>
            <Reveal delay={0.1}>
              <p className="mt-6 max-w-xl text-lg leading-relaxed text-ink/75">告诉我你喜欢什么、现在在哪。我把偏好、历史评分和距离一起算，给你一份“去了不后悔”的景点清单，并且说清楚每一条的理由。</p>
            </Reveal>
            <Reveal delay={0.15}>
              <div className="mt-8 flex flex-wrap gap-3">
                <a href="#personas" className="btn btn-grape">
                  以演示身份体验 ↓
                </a>
                <Link to="/register" className="btn btn-cream">
                  注册新账号，从零开始
                </Link>
              </div>
            </Reveal>
            <Reveal delay={0.2}>
              <div className="mt-6 flex flex-wrap gap-2 text-sm text-plum/75">
                {['冷启动也能推', '五种算法可切换', '推荐理由可解释', '画像实时更新'].map((t) => (
                  <span key={t} className="rounded-full border border-plum/20 px-3 py-1">
                    {t}
                  </span>
                ))}
              </div>
            </Reveal>
          </div>
          <Reveal delay={0.1} className="relative hidden md:block">
            <div className="grid grid-cols-[1.1fr_1fr] grid-rows-2 gap-4">
              <div className="relative col-span-1 row-span-2">
                <div className="absolute -left-3 -top-3 h-full w-full rounded-xl bg-terra/15" />
                <HeroPhoto p={HERO_PHOTOS[0]} className="relative h-full min-h-[460px]" />
              </div>
              <HeroPhoto p={HERO_PHOTOS[1]} className="h-[222px]" />
              <HeroPhoto p={HERO_PHOTOS[2]} className="h-[222px]" />
            </div>
            <span className="absolute -top-3 left-6 rounded-full bg-paper px-4 py-1.5 text-xs font-semibold text-plum ring-1 ring-plum/10">照片来自数据集 · 去哪儿</span>
          </Reveal>
        </div>
      </section>

      {/* 跑马灯：数据规模 */}
      <div className="overflow-hidden border-y border-plum/10 bg-paper py-3 text-sm text-plum/70">
        <div className="marquee flex w-max gap-10 whitespace-nowrap">
          {[...scale, ...scale].map((s, i) => (
            <span key={i} className="flex items-center gap-10">
              {s}
              <span className="text-terra">•</span>
            </span>
          ))}
        </div>
      </div>

      {/* 3 宣言 + 数字卡 */}
      <section className="bg-cream py-16 md:py-20">
        <div className="mx-auto max-w-6xl px-6">
          <Reveal>
            <h2 className="max-w-3xl font-display text-3xl leading-snug text-plum md:text-4xl">
              热门榜人人相同。
              <br />
              这里把<span className="text-terra">偏好、历史评分、距离</span>一起算。
            </h2>
            <p className="mt-4 max-w-2xl text-ink/70">同一个景点，对不同的人分数不同；同一个人，换了城市顺序也会变。下面是现在库里的规模。</p>
          </Reveal>
          <div className="mt-8 grid grid-cols-2 gap-4 md:grid-cols-4">
            {stats.isLoading ? (
              <Loading />
            ) : stats.error || !stats.data ? (
              <ErrorBox message={(stats.error as Error)?.message || '统计暂时不可用'} />
            ) : (
              <>
                <StickerNumber value={stats.data.attractions} label="个景点，来自 349 座城市" />
                <StickerNumber value={stats.data.cities} label="座城市，覆盖全国" />
                <StickerNumber value={stats.data.users} label="位旅行者（含模拟用户）" />
                <StickerNumber value={stats.data.ratings} label="条评分，用于训练与评估" />
              </>
            )}
          </div>
        </div>
      </section>

      {/* 4 Get Inspired：标签页 + 横向卡片 */}
      <section className="bg-paper py-16 md:py-20">
        <div className="mx-auto max-w-6xl px-6">
          <Reveal>
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-terra">Get Inspired</span>
            <h2 className="mt-2 font-display text-3xl text-plum md:text-4xl">先随便看看，再决定去哪</h2>
          </Reveal>
          <InspireCarousel />
        </div>
      </section>

      {/* 5 旅行人格卡（Banff 深色故事带） */}
      <section id="personas" className="contour relative py-16 text-cream md:py-20">
        <div className="mx-auto max-w-6xl px-6">
          <Reveal>
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-cream/70">旅行人格</span>
            <h2 className="mt-2 font-display text-3xl md:text-4xl">挑一个“闺蜜”，看她会被推荐什么</h2>
            <p className="mt-3 max-w-2xl text-cream/75">九个演示账号各自有浏览、评分和收藏历史。登录后推荐页可以切换算法，对比页能看到同一身份下五种算法的差别。</p>
          </Reveal>
          {seeds.error ? (
            <ErrorBox message={(seeds.error as Error).message} />
          ) : (
            <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {(seeds.data ?? []).map((s, i) => (
                <Reveal key={s.username} delay={i * 0.03}>
                  <button type="button" onClick={() => void demoLogin(s.username)} className="group flex w-full flex-col rounded-xl bg-paper p-5 text-left text-plum transition-transform hover:-translate-y-1">
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-lg font-bold">{s.title}</span>
                      <span className="text-xs text-ink/55">{s.city ?? '未定位'}</span>
                    </div>
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {s.labels.map((l) => (
                        <span key={l} className="rounded-full bg-terra-soft px-2.5 py-0.5 text-xs font-medium text-terra-deep">
                          {l}
                        </span>
                      ))}
                    </div>
                    <div className="mt-4 flex items-center justify-between text-sm">
                      <span className="text-ink/60">已有 {s.rating_count} 条评分</span>
                      <span className="font-semibold text-terra group-hover:underline">用这个身份进入 →</span>
                    </div>
                  </button>
                </Reveal>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* 7 推荐是怎么算出来的（White Desert 六步） */}
      <section className="bg-cream py-16 md:py-20">
        <div className="mx-auto max-w-6xl px-6">
          <Reveal>
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-terra">How it works</span>
            <h2 className="mt-2 font-display text-3xl text-plum md:text-4xl">一条推荐，要过六道关</h2>
            <p className="mt-3 max-w-2xl text-ink/70">这是系统的核心。每个演示身份的推荐都经过下面这六步，没有一条是写死的。</p>
          </Reveal>
          <div className="mt-8 grid gap-4 md:grid-cols-3">
            {STEPS.map((s, i) => (
              <Reveal key={s.n} delay={i * 0.05}>
                <div className="card h-full p-5">
                  <div className="flex items-baseline gap-3 border-b border-plum/10 pb-3">
                    <span className="font-serif text-3xl text-terra">{s.n}</span>
                    <span className="font-display text-lg text-plum">{s.t}</span>
                  </div>
                  <p className="mt-3 text-sm leading-relaxed text-ink/75">{s.d}</p>
                  <p className="mt-4 rounded-lg bg-plum-soft/70 px-3 py-2 font-mono text-xs text-plum/80">{s.f}</p>
                </div>
              </Reveal>
            ))}
          </div>
          <Reveal delay={0.1}>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/lab/compare" className="btn btn-mint">
                去对比五种算法 →
              </Link>
              <Link to="/about" className="btn btn-cream">
                看数据与评估口径
              </Link>
            </div>
          </Reveal>
        </div>
      </section>

      {/* 12 全幅 CTA */}
      <section className="contour relative overflow-hidden py-16 text-center text-cream md:py-20">
        <div className="mx-auto max-w-3xl px-6">
          <div className="font-serif text-sm uppercase tracking-[0.3em] text-cream/60">Bestie, where to?</div>
          <h2 className="mt-3 font-display text-3xl md:text-5xl">注册即用，无需安装。</h2>
          <p className="mt-4 text-cream/75">三步建立画像，马上拿到第一份推荐；之后每一次评分都会让它更准。</p>
          <div className="mt-8 flex justify-center gap-3">
            <Button variant="mint" onClick={() => document.getElementById('personas')?.scrollIntoView({ behavior: 'smooth' })}>
              用演示账号登录
            </Button>
            <Link to="/register" className="btn btn-cream">
              注册新账号
            </Link>
          </div>
        </div>
      </section>

      {/* 14 常见问题 */}
      <section className="bg-cream py-16 md:py-20">
        <div className="mx-auto grid max-w-6xl gap-8 px-6 md:grid-cols-[1fr_1.6fr]">
          <Reveal>
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-terra">FAQ</span>
            <h2 className="mt-2 font-display text-3xl text-plum md:text-4xl">评审最常问的几个问题</h2>
            <p className="mt-3 text-sm text-ink/70">更多细节在“关于”页，数据口径与评估结果都在那里。</p>
          </Reveal>
          <Reveal delay={0.05}>
            <Accordion items={FAQ} />
          </Reveal>
        </div>
      </section>

      <BestieBubble />
    </>
  )
}

function HeroPhoto({ p, className = '' }: { p: (typeof HERO_PHOTOS)[number]; className?: string }) {
  return (
    <div className={`relative overflow-hidden rounded-xl ${className}`}>
      <CategoryVisual category={p.category} name={p.name} imageUrl={p.url} showName={false} className="h-full w-full rounded-xl" />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/60 to-transparent px-3 pb-2 pt-8 text-xs font-semibold text-white">
        {p.name}
        <span className="ml-2 font-normal text-white/75">{p.city}</span>
      </div>
    </div>
  )
}

function InspireCarousel() {
  const [tab, setTab] = useState<InspireTab>('hot')
  const [category, setCategory] = useState('自然风光')
  const track = useRef<HTMLDivElement>(null)
  const sort = tab === 'rating' ? 'rating' : 'popularity'
  const params = new URLSearchParams({ page: '1', size: '24', sort })
  if (tab === 'type') params.set('category', category)
  const list = useQuery({ queryKey: ['inspire', params.toString()], queryFn: () => get<ListResponse>(`/attractions?${params.toString()}`) })
  const month = new Date().getMonth() + 1
  const items = (list.data?.items ?? []).filter((a) => (tab === 'season' ? (a.suggested_seasons?.length ? a.suggested_seasons.includes(month) : false) : true)).slice(0, 12)
  const shown = tab === 'season' && !items.length ? (list.data?.items ?? []).slice(0, 12) : items
  const scroll = (dir: number) => track.current?.scrollBy({ left: dir * 344, behavior: 'smooth' })

  return (
    <div className="mt-6">
      <div className="flex flex-wrap items-center gap-6 border-b border-plum/10">
        {(
          [
            { key: 'hot', label: '按热度' },
            { key: 'rating', label: '按评分' },
            { key: 'type', label: '按类型' },
            { key: 'season', label: '本季适游' },
          ] as { key: InspireTab; label: string }[]
        ).map((t) => (
          <button key={t.key} type="button" onClick={() => setTab(t.key)} className={`tab-underline ${tab === t.key ? 'tab-underline-active' : ''}`}>
            {t.label}
          </button>
        ))}
        <div className="ml-auto hidden gap-2 pb-2 sm:flex">
          <button type="button" aria-label="上一页" onClick={() => scroll(-1)} className="flex h-8 w-8 items-center justify-center rounded-full border border-plum/20 text-plum hover:bg-plum hover:text-cream">
            ←
          </button>
          <button type="button" aria-label="下一页" onClick={() => scroll(1)} className="flex h-8 w-8 items-center justify-center rounded-full border border-plum/20 text-plum hover:bg-plum hover:text-cream">
            →
          </button>
        </div>
      </div>
      {tab === 'type' && (
        <div className="mt-4 flex flex-wrap gap-2">
          {CATEGORIES.map((c) => (
            <button key={c} type="button" onClick={() => setCategory(c)} className={`pill ${category === c ? 'pill-active' : ''}`}>
              {CATEGORY_EMOJI[c]} {c}
            </button>
          ))}
        </div>
      )}
      <div className="mt-6">
        {list.isLoading ? (
          <Loading />
        ) : list.error ? (
          <ErrorBox message={(list.error as Error).message} />
        ) : (
          <div ref={track} className="track -mx-6 flex gap-4 overflow-x-auto px-6 pb-2">
            {shown.map((a) => (
              <Link key={a.attraction_id} to={`/attractions/${a.attraction_id}`} className="group w-[260px] shrink-0 md:w-[300px]">
                <CategoryVisual category={a.category} name={a.name} imageUrl={a.image_url} showName={false} zoomOnHover className="h-[200px] w-full rounded-xl" />
                <div className="mt-3 flex items-center gap-2 text-xs text-ink/60">
                  <span className="rounded-full bg-terra-soft px-2 py-0.5 font-semibold text-terra-deep">{a.category}</span>
                  <span>{a.city ?? '—'}</span>
                </div>
                <h3 className="mt-1.5 truncate text-lg font-bold text-plum transition-colors group-hover:text-terra">{a.name}</h3>
                <div className="mt-1 text-sm text-ink/70">
                  ★ {a.avg_rating.toFixed(1)} · {a.rating_count.toLocaleString()} 条评分
                  <TicketTag price={a.ticket_price} />
                  {a.suggested_duration && <span> · {a.suggested_duration}</span>}
                </div>
              </Link>
            ))}
          </div>
        )}
        <p className="mt-3 text-xs text-ink/55">评分、门票、建议时长与照片来自去哪儿数据集；“热度”按模拟用户的评分数排序。</p>
      </div>
    </div>
  )
}

/* 右下角“问闺蜜”：冷启动问答入口，通向三步画像 */
function BestieBubble() {
  const [open, setOpen] = useState(false)
  const navigate = useNavigate()
  const user = useAuth((s) => s.user)
  const [category, setCategory] = useState<string | null>(null)
  const [cityId, setCityId] = useState<number | null>(null)
  const cities = useQuery({ queryKey: ['cities'], queryFn: () => get<CityInfo[]>('/cities'), enabled: open })

  function go() {
    localStorage.setItem('guimi_quick', JSON.stringify({ category, city_id: cityId }))
    navigate(user ? '/onboarding' : '/register')
  }

  return (
    <div className="fixed bottom-5 right-5 z-40 flex flex-col items-end gap-3">
      {open && (
        <div className="w-[300px] rounded-xl bg-paper p-5 text-plum shadow-xl shadow-plum/20 ring-1 ring-plum/10">
          <div className="text-xs font-semibold uppercase tracking-[0.18em] text-terra">问闺蜜</div>
          <h3 className="mt-1 text-lg font-bold">先告诉我三件事，我就能开推</h3>
          <div className="mt-4 text-sm font-semibold">喜欢哪类？</div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {CATEGORIES.slice(0, 6).map((c) => (
              <button key={c} type="button" onClick={() => setCategory(category === c ? null : c)} className={`rounded-full px-3 py-1 text-xs ring-1 transition-colors ${category === c ? 'bg-plum text-cream ring-plum' : 'ring-plum/20 hover:bg-plum/5'}`}>
                {CATEGORY_EMOJI[c]} {c}
              </button>
            ))}
          </div>
          <div className="mt-4 text-sm font-semibold">在哪座城市？</div>
          <select className="mt-2 w-full rounded-lg border border-plum/20 bg-white px-3 py-2 text-sm outline-none focus:border-plum" value={cityId ?? ''} onChange={(e) => setCityId(e.target.value ? Number(e.target.value) : null)}>
            <option value="">稍后再定位</option>
            {(cities.data ?? []).map((c) => (
              <option key={c.city_id} value={c.city_id}>
                {c.name}
              </option>
            ))}
          </select>
          <button type="button" onClick={go} className="btn btn-mint mt-5 w-full py-2.5 text-sm">
            {user ? '去建立画像，拿推荐 →' : '注册并建立画像 →'}
          </button>
          <p className="mt-2 text-center text-xs text-ink/55">已有账号？直接用演示身份进入。</p>
        </div>
      )}
      <button type="button" onClick={() => setOpen(!open)} className="btn btn-mint px-5 py-2.5 text-sm shadow-lg shadow-terra/30">
        {open ? '收起 ×' : '💬 问闺蜜'}
      </button>
    </div>
  )
}
