import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { motion, useScroll, useTransform } from 'motion/react'
import { get, post } from '@/lib/api'
import { track } from '@/lib/track'
import { useAuth } from '@/store/auth'
import { AskBestie, CategoryVisual, ErrorBox, Loading } from '@/components/ui'
import { CATEGORIES } from '@/lib/constants'
import type { CityInfo, HomeStats, SeedAccount, User } from '@/types'

/* ------------------------------------------------------------------ 撕纸形状 */

function seeded(seed: number) {
  let s = seed
  return () => {
    s = (s * 16807) % 2147483647
    return (s - 1) / 2147483646
  }
}

/** 不规则的“撕纸岛”多边形，和同点数的矩形可以互相插值 */
export function tornBlob(seed = 7, n = 64, jitter = 0.13) {
  const r = seeded(seed)
  const pts: string[] = []
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2
    const rad = 0.5 * (1 - jitter * r())
    pts.push(`${(50 + Math.cos(a) * rad * 118).toFixed(2)}% ${(50 + Math.sin(a) * rad * 96).toFixed(2)}%`)
  }
  return `polygon(${pts.join(',')})`
}
function fullRect(n = 64) {
  const pts: string[] = []
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2
    const c = Math.cos(a)
    const s = Math.sin(a)
    const m = Math.max(Math.abs(c), Math.abs(s))
    pts.push(`${(50 + (c / m) * 50).toFixed(2)}% ${(50 + (s / m) * 50).toFixed(2)}%`)
  }
  return `polygon(${pts.join(',')})`
}

/** 横向撕边：上撕边（填充在下方） */
function tornTop(seed: number, w = 1440, h = 120, base = 44, amp = 26, step = 30) {
  const r = seeded(seed)
  let d = `M0 ${h} L0 ${(base + r() * amp).toFixed(1)}`
  for (let x = step; x <= w; x += step) {
    const spike = r() < 0.18 ? 2.2 : 1
    d += ` L${(x - r() * step * 0.6).toFixed(1)} ${(base + r() * amp * spike).toFixed(1)}`
  }
  return `${d} L${w} ${(base + r() * amp).toFixed(1)} L${w} ${h} Z`
}
/** 横向撕边：下撕边（填充在上方，撕口朝下） */
function tornBottom(seed: number, w = 1440, h = 120, base = 60, amp = 26, step = 30) {
  const r = seeded(seed)
  let d = `M0 0 L0 ${(base + r() * amp).toFixed(1)}`
  for (let x = step; x <= w; x += step) {
    const spike = r() < 0.18 ? 2.2 : 1
    d += ` L${(x - r() * step * 0.6).toFixed(1)} ${(base + r() * amp * spike).toFixed(1)}`
  }
  return `${d} L${w} ${(base + r() * amp).toFixed(1)} L${w} 0 Z`
}

/** 整段撕口上沿：直接裁切带照片的区块（撕口里透出照片本身） */
function tornClipTop(seed: number, depth = 5.5, step = 2.2) {
  const r = seeded(seed)
  const pts: string[] = []
  for (let x = 0; x <= 100; x += step) pts.push(`${x.toFixed(1)}% ${(depth * r()).toFixed(2)}%`)
  pts.push('100% 0%', '100% 100%', '0% 100%')
  return `polygon(${pts.join(',')})`
}

function TornTop({ color, seed, className = '' }: { color: string; seed: number; className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 1440 120" preserveAspectRatio="none" className={`pointer-events-none absolute left-0 top-0 w-full -translate-y-[99%] ${className}`} style={{ height: 'clamp(36px, 7vw, 110px)' }}>
      <path d={tornTop(seed)} fill={color} />
    </svg>
  )
}
function TornBottom({ color, seed, className = '' }: { color: string; seed: number; className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 1440 120" preserveAspectRatio="none" className={`pointer-events-none absolute left-0 bottom-0 w-full translate-y-[99%] ${className}`} style={{ height: 'clamp(36px, 7vw, 110px)' }}>
      <path d={tornBottom(seed)} fill={color} />
    </svg>
  )
}

/** 十字细线（Flyward 首屏的经纬线） */
function Crosshair() {
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0">
      {['25%', '50%', '75%'].map((x) => (
        <span key={x} className="absolute top-0 h-full w-px bg-plum/10" style={{ left: x }} />
      ))}
      {['32%', '68%'].map((y) => (
        <span key={y} className="absolute left-0 w-full border-t border-plum/10" style={{ top: y }} />
      ))}
      {[
        ['25%', '32%'],
        ['75%', '32%'],
        ['25%', '68%'],
        ['75%', '68%'],
      ].map(([x, y]) => (
        <span key={x + y} className="absolute h-3 w-3 -translate-x-1/2 -translate-y-1/2" style={{ left: x, top: y }}>
          <span className="absolute left-1/2 top-0 h-full w-px bg-plum/40" />
          <span className="absolute left-0 top-1/2 h-px w-full bg-plum/40" />
        </span>
      ))}
    </div>
  )
}

/* ------------------------------------------------------------------ 首屏 */

const HERO_BLOB = tornBlob(11)
const HERO_RECT = fullRect()

function Hero() {
  const ref = useRef<HTMLElement>(null)
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end start'] })
  const clip = useTransform(scrollYProgress, [0, 0.75], [HERO_BLOB, HERO_RECT])
  const scale = useTransform(scrollYProgress, [0, 1], [1, 1.12])
  const textY = useTransform(scrollYProgress, [0, 1], [0, -120])
  const textOpacity = useTransform(scrollYProgress, [0, 0.5], [1, 0])
  const cueOpacity = useTransform(scrollYProgress, [0, 0.2], [1, 0])

  return (
    <section ref={ref} data-idx="01" className="relative flex h-[100svh] min-h-[640px] flex-col items-center justify-center overflow-hidden bg-cream">
      <Crosshair />
      <motion.div style={{ clipPath: clip }} className="absolute inset-x-[7%] inset-y-[9%] md:inset-x-[6%] md:inset-y-[7%]">
        <motion.img src="/img/hero.jpg" alt="" style={{ scale }} className="h-full w-full object-cover" />
        <div className="absolute inset-0 bg-gradient-to-t from-plum/55 via-plum/15 to-transparent" />
      </motion.div>
      <motion.div style={{ y: textY, opacity: textOpacity }} className="relative z-10 mx-auto max-w-3xl px-6 text-center text-paper">
        <p className="text-xs font-semibold uppercase tracking-[0.3em] text-paper/80">智慧旅游推荐系统 · 课程设计 2026</p>
        <h1 className="mt-5 font-display text-4xl leading-tight drop-shadow-md md:text-6xl">在你身边的<br />每一个目的地</h1>
        <p className="mx-auto mt-6 max-w-xl text-base leading-relaxed text-paper/90 drop-shadow md:text-lg">
          告诉“闺蜜”你喜欢什么、现在在哪。偏好、历史评分和距离一起算，给你一份说得出理由的景点清单。
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <a href="#personas" className="btn bg-paper text-plum hover:bg-white">
            探索
          </a>
          <Link to="/system" className="btn bg-transparent text-paper ring-1 ring-paper/60 hover:bg-paper/10">
            系统做了什么？
          </Link>
        </div>
      </motion.div>
      <motion.div style={{ opacity: cueOpacity }} className="absolute bottom-8 left-1/2 z-10 -translate-x-1/2 text-xs tracking-[0.3em] text-plum/60">
        向下滚动 ↓
      </motion.div>
    </section>
  )
}

/* ------------------------------------------------------------------ 深色带：描边标题 + 城市点阵地图 */

function CityMap({ className = '', stroke = 'rgba(247,245,235,0.55)' }: { className?: string; stroke?: string }) {
  const cities = useQuery({ queryKey: ['cities'], queryFn: () => get<CityInfo[]>('/cities') })
  const pts = (cities.data ?? []).map((c) => ({
    x: ((c.lng - 73) / (135 - 73)) * 1000,
    y: ((54 - c.lat) / (54 - 18)) * 700,
    heat: c.tourism_heat,
  }))
  return (
    <svg viewBox="0 0 1000 700" className={className} aria-hidden>
      <g fill="none" stroke={stroke} strokeWidth="1.4">
        {pts.map((p, i) => (
          <circle key={i} cx={p.x} cy={p.y} r={1.6 + Math.min(3, p.heat * 3)} />
        ))}
      </g>
    </svg>
  )
}

function DarkBand() {
  const ref = useRef<HTMLElement>(null)
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start end', 'end start'] })
  const mapX = useTransform(scrollYProgress, [0, 1], [60, -40])
  const cardsY = useTransform(scrollYProgress, [0.3, 0.8], [40, 0])

  return (
    <section ref={ref} data-idx="02" className="relative bg-plum text-paper">
      <TornTop color="#43273b" seed={21} />
      <div className="relative mx-auto max-w-6xl overflow-hidden px-6 pb-10 pt-24 md:pt-32">
        <motion.div style={{ x: mapX }} className="pointer-events-none absolute -right-24 top-6 hidden w-[520px] opacity-70 md:block">
          <CityMap className="w-full" />
        </motion.div>
        <motion.h2 initial={{ opacity: 0, y: 30 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-80px' }} transition={{ duration: 0.8 }} className="relative font-display text-4xl leading-tight text-outline md:text-6xl">
          围绕你的偏好
          <br />
          排出来的清单
        </motion.h2>
        <motion.p initial={{ opacity: 0 }} whileInView={{ opacity: 1 }} viewport={{ once: true }} transition={{ delay: 0.3, duration: 0.8 }} className="relative mt-6 max-w-md text-sm leading-relaxed text-paper/75">
          349 座城市的 6,761 个景点在这里只是候选；每一个人的清单都不一样，因为打分用的是你自己的画像。
        </motion.p>
      </div>
      <motion.div style={{ y: cardsY }} className="relative grid gap-px bg-paper/10 md:grid-cols-2">
        {[
          { t: '第一次来', d: '三步问答建立画像，冷启动也有推荐，理由清楚。', tag: '新用户', to: '/register', img: 'https://img1.qunarzz.com/travel/d9/1610/ae/a638ae1167b652b5.jpg_480x360x95_08f778ec.jpg', name: '秦始皇帝陵博物院', cat: '博物馆与展馆' },
          { t: '越用越准', d: '每一次评分都写回画像；九个演示身份，直接看差别。', tag: '演示身份', to: '/#personas', img: 'https://tr-osdcp.qunarzz.com/tr-osd-tr-space/img/04cae8d4a8f30246fd9e6a8d34135485.jpg_480x360x95_cee2b10f.jpg', name: '丽江古城', cat: '古镇古村' },
        ].map((c) => (
          <Link key={c.t} to={c.to} className="group relative block h-[360px] overflow-hidden md:h-[520px]">
            <CategoryVisual category={c.cat} name={c.name} imageUrl={c.img} showName={false} zoomOnHover className="absolute inset-0 h-full w-full" />
            <div className="absolute inset-0 bg-gradient-to-t from-plum/70 via-transparent to-transparent" />
            <span className="absolute left-5 top-5 rounded-full bg-paper px-3 py-1 text-xs font-semibold text-plum">{c.tag}</span>
            <div className="absolute inset-x-0 bottom-0 p-5">
              <h3 className="font-display text-2xl">{c.t}</h3>
              <p className="mt-1 text-sm text-paper/80">{c.d}</p>
            </div>
          </Link>
        ))}
      </motion.div>
      <TornBottom color="#43273b" seed={22} />
    </section>
  )
}

/* ------------------------------------------------------------------ 六步：编号照片卡 + 手绘连线 */

const STEPS = [
  { n: '1', t: '画像', d: '评分、收藏、年龄段和常住城市，汇成十维偏好向量。', f: 'pref = 0.6·显式偏好 + 0.4·历史评分', img: 'https://img1.qunarzz.com/travel/d4/1611/17/a44565d15f4977b5.jpg_480x360x95_35048e9b.jpg', name: '九寨沟风景区', cat: '自然风光', pos: 'md:col-span-5 md:col-start-8' },
  { n: '2', t: '召回', d: '从 6,761 个景点里先取候选：同类型、相似用户喜欢过、文本相近。', f: '类型偏好 ∪ ItemCF 邻居 ∪ TF-IDF 近邻', img: 'https://img1.qunarzz.com/travel/d9/1610/ae/a638ae1167b652b5.jpg_480x360x95_08f778ec.jpg', name: '秦始皇帝陵博物院', cat: '博物馆与展馆', pos: 'md:col-span-4 md:col-start-2 md:mt-24' },
  { n: '3', t: '打分', d: '七路信号归一化后加权；权重是用留一法在真实评分上比出来的。', f: '0.10·NCF + 0.20·ItemCF + 0.20·内容 + 0.20·类型 + 0.20·热度 + 0.10·季节', img: 'https://tr-osdcp.qunarzz.com/tr-osd-tr-space/img/04cae8d4a8f30246fd9e6a8d34135485.jpg_480x360x95_cee2b10f.jpg', name: '丽江古城', cat: '古镇古村', pos: 'md:col-span-5 md:col-start-7 md:-mt-10' },
  { n: '4', t: '重排', d: '乘上距离因子，再限制同一类型扎堆；每条都能追溯到分数。', f: '距离因子 = 0.5 + 0.5·e^(−d / 100 km)', img: 'https://img1.qunarzz.com/travel/d1/1510/cc/66808f35a17b8ff7.jpg_480x360x95_01eaf81c.jpg', name: '泰山风景区', cat: '自然风光', pos: 'md:col-span-4 md:col-start-1 md:-mt-6' },
  { n: '5', t: '解释', d: '每条推荐附一句理由和七项打分：是“你喜欢这个类型”，还是“相似的人也喜欢”。', f: 'reason_source ∈ {类型, 文本, 协同, 热门, 季节}', img: 'https://img1.qunarzz.com/travel/d2/1712/be/6742be0b91cad2b5.jpg_480x360x95_715b0d28.jpg', name: '上海迪士尼度假区', cat: '主题乐园', pos: 'md:col-span-5 md:col-start-6 md:mt-16' },
  { n: '6', t: '反馈', d: '你打的每一分都写回画像，下一次推荐立刻不同。', f: 'pref ← pref + α·(评分 − 均值)', img: 'https://img1.qunarzz.com/travel/poi/1409/16/7efc7cd8b2287e5cffffffffc8d65eac.jpg_480x360x95_0d80c094.jpg', name: '稻城三神山', cat: '城市地标', pos: 'md:col-span-4 md:col-start-9 md:-mt-8' },
]

function HowItWorks() {
  const ref = useRef<HTMLElement>(null)
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start 70%', 'end 60%'] })
  const pathLength = useTransform(scrollYProgress, [0, 1], [0, 1])
  return (
    <section ref={ref} id="how" data-idx="03" className="relative overflow-hidden bg-cream py-20 md:py-28">
      <div className="pointer-events-none absolute inset-0 opacity-[0.35]">
        <CityMap className="h-full w-full object-cover" stroke="rgba(67,39,59,0.5)" />
      </div>
      <div className="relative mx-auto max-w-6xl px-6">
        <motion.div initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ duration: 0.7 }} className="text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.3em] text-terra">How it works</p>
          <h2 className="mt-3 font-display text-3xl text-plum md:text-5xl">我们如何支持<br />每一次选择</h2>
        </motion.div>
        <div className="relative mt-12">
          <svg aria-hidden viewBox="0 0 1200 1400" preserveAspectRatio="none" className="pointer-events-none absolute inset-0 hidden h-full w-full md:block">
            <motion.path
              d="M 900 120 C 700 260, 420 300, 300 420 S 820 560, 980 640 S 300 760, 160 860 S 700 980, 760 1080 S 1100 1200, 1040 1320"
              fill="none"
              stroke="rgba(67,39,59,0.35)"
              strokeWidth="2"
              strokeLinecap="round"
              strokeDasharray="6 7"
              style={{ pathLength }}
            />
          </svg>
          <div className="grid gap-10 md:grid-cols-12">
            {STEPS.map((s, i) => (
              <motion.div key={s.n} initial={{ opacity: 0, y: 36 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-60px' }} transition={{ duration: 0.7, delay: 0.08 }} className={`relative ${s.pos}`}>
                <div className="relative">
                  <CategoryVisual category={s.cat} name={s.name} imageUrl={s.img} showName={false} zoomOnHover className="h-56 w-full rounded-sm md:h-64" />
                  <span className="absolute -right-3 -top-3 flex h-9 w-9 items-center justify-center rounded-full bg-plum font-serif text-sm text-paper">{s.n}</span>
                </div>
                <h3 className="mt-4 font-display text-xl text-plum">{s.t}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-ink/70">{s.d}</p>
                <p className="mt-3 inline-block rounded-sm bg-plum-soft/70 px-2.5 py-1 font-mono text-xs text-plum/80">{s.f}</p>
              </motion.div>
            ))}
          </div>
        </div>
        <div className="mt-14 text-center">
          <Link to="/lab/compare" className="btn bg-plum text-paper hover:bg-ink">
            去对比五种算法 →
          </Link>
        </div>
      </div>
    </section>
  )
}

/* ------------------------------------------------------------------ 全幅照片带 + 数据来源 */

function Evidence() {
  const ref = useRef<HTMLElement>(null)
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start end', 'end start'] })
  const y = useTransform(scrollYProgress, [0, 1], ['-8%', '8%'])
  const stats = useQuery({ queryKey: ['home-stats'], queryFn: () => get<HomeStats>('/home/stats') })
  return (
    <section ref={ref} data-idx="04" className="relative overflow-hidden bg-plum text-paper" style={{ clipPath: tornClipTop(31) }}>
      <motion.img src="/img/dusk.jpg" alt="" style={{ y }} className="absolute left-0 top-[-8%] h-[116%] w-full object-cover" />
      <div className="absolute inset-0 bg-plum/40" />
      <div className="relative mx-auto max-w-6xl px-6 pb-28 pt-40 text-center md:pt-56">
        <motion.h2 initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ duration: 0.8 }} className="font-display text-4xl md:text-6xl">
          你可以
          <br />
          信赖的依据
        </motion.h2>
        <motion.div initial={{ opacity: 0 }} whileInView={{ opacity: 1 }} viewport={{ once: true }} transition={{ delay: 0.3, duration: 0.8 }} className="mt-8 flex flex-wrap justify-center gap-8 text-sm">
          <Link to="/about" className="underline-offset-4 hover:underline">
            离线评估 →
          </Link>
          <Link to="/about" className="underline-offset-4 hover:underline">
            数据口径 →
          </Link>
        </motion.div>
        {stats.data && (
          <div className="mx-auto mt-10 grid max-w-3xl grid-cols-3 gap-3 text-left">
            <Stat v={stats.data.attractions.toLocaleString()} l="个景点" />
            <Stat v={String(stats.data.cities)} l="座城市" />
            <Stat v={stats.data.ratings.toLocaleString()} l="条评分" />
          </div>
        )}
      </div>
      <div className="relative mx-auto max-w-6xl px-6 pb-16">
        <p className="text-center text-xs uppercase tracking-[0.3em] text-paper/60">数据与技术</p>
        <div className="mt-6 flex flex-wrap items-center justify-center gap-x-10 gap-y-4 font-serif text-lg tracking-[0.12em] text-paper/85 md:text-xl">
          {['去哪儿数据集', '维基百科 POI', 'FastAPI', 'PyTorch', 'React', 'SQLite'].map((s) => (
            <span key={s}>{s}</span>
          ))}
        </div>
      </div>
    </section>
  )
}

function Stat({ v, l }: { v: string; l: string }) {
  return (
    <div className="rounded-sm bg-paper/10 px-4 py-3 backdrop-blur-sm">
      <div className="font-display text-2xl md:text-3xl">{v}</div>
      <div className="text-xs text-paper/70">{l}</div>
    </div>
  )
}

/* ------------------------------------------------------------------ 身份轮播 */

function Personas() {
  const seeds = useQuery({ queryKey: ['seeds'], queryFn: () => get<SeedAccount[]>('/auth/seeds') })
  const [i, setI] = useState(0)
  const navigate = useNavigate()
  const setAuth = useAuth((s) => s.setAuth)
  const list = seeds.data ?? []
  const s = list[i % Math.max(1, list.length)]
  async function demoLogin(username: string) {
    const r = await post<{ access_token: string; user: User }>('/auth/demo-login', { username })
    setAuth(r.access_token, r.user)
    track('demo_login', { experiment_group: username })
    navigate('/recommend')
  }
  return (
    <section id="personas" data-idx="05" className="relative bg-[#efe9ea] py-20 text-plum md:py-28">
      <TornTop color="#efe9ea" seed={32} />
      <div className="mx-auto max-w-6xl px-6">
        <h2 className="text-center font-display text-3xl md:text-5xl">挑一个“闺蜜”身份，<br className="md:hidden" />直接看她的推荐</h2>
        {seeds.error ? (
          <ErrorBox message={(seeds.error as Error).message} />
        ) : !s ? (
          <Loading />
        ) : (
          <motion.div key={s.username} initial={{ opacity: 0, x: 30 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.5 }} className="mx-auto mt-10 max-w-xl border border-plum/15 bg-paper p-8 text-center">
            <p className="font-serif text-2xl italic">“{s.title}”</p>
            <p className="mt-2 text-sm text-ink/60">
              常住 {s.city ?? '未定位'} · 已有 {s.rating_count} 条评分
            </p>
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              {s.labels.map((l) => (
                <span key={l} className="rounded-full bg-terra-soft px-3 py-1 text-xs font-medium text-terra-deep">
                  {l}
                </span>
              ))}
            </div>
            <button type="button" onClick={() => void demoLogin(s.username)} className="btn bg-plum mt-6 text-paper hover:bg-ink">
              用这个身份进入 →
            </button>
          </motion.div>
        )}
        <div className="mt-6 flex items-center justify-center gap-3 text-sm">
          <button type="button" aria-label="上一个" onClick={() => setI((i - 1 + list.length) % Math.max(1, list.length))} className="flex h-9 w-9 items-center justify-center rounded-full border border-plum/30 hover:bg-plum hover:text-paper">
            ←
          </button>
          <span className="tabular-nums text-ink/60">
            {Math.min(i + 1, list.length)} / {list.length}
          </span>
          <button type="button" aria-label="下一个" onClick={() => setI((i + 1) % Math.max(1, list.length))} className="flex h-9 w-9 items-center justify-center rounded-full border border-plum/30 hover:bg-plum hover:text-paper">
            →
          </button>
        </div>
      </div>
      <TornBottom color="#f7f5eb" seed={41} />
    </section>
  )
}

/* ------------------------------------------------------------------ 大字宣言 */

function Statements() {
  return (
    <section data-idx="06" className="relative overflow-hidden bg-cream py-24 md:py-36">
      <div className="mx-auto max-w-6xl px-6">
        <motion.p initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ duration: 0.7 }} className="max-w-2xl font-display text-2xl leading-snug text-plum md:text-4xl">
          为每一个旅行者，提供说得清理由的推荐。
        </motion.p>
        <motion.p initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ duration: 0.7, delay: 0.1 }} className="mt-16 ml-auto max-w-xl text-right font-display text-2xl leading-snug text-plum md:text-4xl">
          热门榜不是一项特性，
          <br />
          而是每个人的起点都不同。
        </motion.p>
        <motion.p initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ duration: 0.7, delay: 0.1 }} className="mt-16 font-display text-3xl leading-tight text-outline-dark md:text-6xl">
          在热门榜单无法触及的范围里，<br />
          有一份专为你排出来的清单。
        </motion.p>
        <p className="mt-6 max-w-md text-sm leading-relaxed text-ink/70">基于内容、ItemCF 与 NCF 三路信号，加上距离与季节，权重由留一法在真实评分上选出；每条推荐都能展开看七项打分。</p>
      </div>
    </section>
  )
}

/* ------------------------------------------------------------------ 开始 + 页脚 */

function Start() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(t)
  }, [])
  const clock = now.toLocaleTimeString('zh-CN', { hour12: true, hour: '2-digit', minute: '2-digit', second: '2-digit' })
  return (
    <section data-idx="07" className="relative overflow-hidden bg-[#2b1a2a] text-paper" style={{ clipPath: tornClipTop(52, 6) }}>
      <img src="/img/night.jpg" alt="" className="absolute inset-0 h-full w-full object-cover opacity-80" />
      <div className="absolute inset-0 bg-plum/40 backdrop-blur-[2px]" />
      <div className="relative mx-auto max-w-6xl px-6 pb-20 pt-28 md:pt-36">
        <div className="grid gap-10 md:grid-cols-[1fr_1.1fr]">
          <div>
            <p className="text-xs uppercase tracking-[0.3em] text-paper/60">开始吧？</p>
            <h2 className="mt-3 font-display text-4xl md:text-5xl">三步建立画像，<br />马上拿到推荐。</h2>
            <p className="mt-4 max-w-sm text-sm text-paper/75">无需安装，注册即可；或直接用九个演示身份之一进入，看同一地点、不同人的清单差别。</p>
          </div>
          <div className="border border-paper/25 bg-paper/95 p-6 text-plum md:p-8">
            <label className="text-xs font-semibold text-ink/60">邮箱</label>
            <input type="email" placeholder="you@example.com" className="mt-1.5 w-full border-b border-plum/30 bg-transparent px-0 py-2 outline-none focus:border-plum" />
            <label className="mt-5 block text-xs font-semibold text-ink/60">你想去哪座城市？</label>
            <input type="text" placeholder="成都" className="mt-1.5 w-full border-b border-plum/30 bg-transparent px-0 py-2 outline-none focus:border-plum" />
            <div className="mt-6 flex flex-wrap gap-3">
              <Link to="/register" className="btn bg-plum text-paper hover:bg-ink">
                注册并建立画像 →
              </Link>
              <a href="#personas" className="btn bg-transparent text-plum ring-1 ring-plum/30 hover:bg-plum/5">
                用演示身份
              </a>
            </div>
            <p className="mt-4 text-xs text-ink/55">表单仅为示意，注册在下一页完成。</p>
          </div>
        </div>
        <div className="mt-20 grid gap-8 border-t border-paper/20 pt-8 text-sm md:grid-cols-4">
          <FooterCol title="首页" items={[['推荐', '/recommend'], ['景点库', '/attractions'], ['系统一览', '/system'], ['算法对比', '/lab/compare']]} />
          <FooterCol title="关于" items={[['数据与评估', '/about'], ['GitHub', 'https://github.com/NiuBi66666688'], ['邮箱', 'mailto:227110038@qq.com']]} />
          <div>
            <div className="font-display text-sm text-paper">联系方式</div>
            <p className="mt-3 text-paper/80">
              227110038@qq.com
              <br />
              github.com/NiuBi66666688
            </p>
          </div>
          <div className="md:text-right">
            <div className="font-display text-sm text-paper">当地时间</div>
            <p className="mt-3 font-serif text-2xl tabular-nums">{clock}</p>
            <p className="mt-1 text-xs text-paper/60">课程设计作品 · 非商用 · 2026</p>
          </div>
        </div>
      </div>
      <div aria-hidden className="relative overflow-hidden">
        <div className="translate-y-[18%] whitespace-nowrap text-center font-serif text-[22vw] leading-none tracking-[0.06em] text-paper">BESTIE</div>
      </div>
    </section>
  )
}

function FooterCol({ title, items }: { title: string; items: [string, string][] }) {
  return (
    <div>
      <div className="font-display text-sm text-paper">{title}</div>
      <ul className="mt-3 space-y-2 text-paper/80">
        {items.map(([label, to]) => (
          <li key={label + to}>
            {to.startsWith('http') || to.startsWith('mailto') ? (
              <a className="underline-offset-4 hover:underline" href={to} target={to.startsWith('http') ? '_blank' : undefined} rel="noreferrer">
                {label}
              </a>
            ) : (
              <Link className="underline-offset-4 hover:underline" to={to}>
                {label}
              </Link>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}

/* ------------------------------------------------------------------ 左侧序号指示器 */

function SectionIndex() {
  const [idx, setIdx] = useState('01')
  useEffect(() => {
    const els = Array.from(document.querySelectorAll<HTMLElement>('[data-idx]'))
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) setIdx((e.target as HTMLElement).dataset.idx ?? idx)
        })
      },
      { rootMargin: '-45% 0px -45% 0px' },
    )
    els.forEach((el) => io.observe(el))
    return () => io.disconnect()
  }, [])
  return (
    <div className="fixed bottom-6 left-4 z-40 hidden md:block">
      <span className="block rounded-full bg-terra px-2 py-3 font-serif text-xs text-paper [writing-mode:vertical-rl]">{idx}</span>
    </div>
  )
}

/* ------------------------------------------------------------------ 页面 */

export function Landing() {
  return (
    <div className="bg-cream">
      <SectionIndex />
      <Hero />
      <DarkBand />
      <HowItWorks />
      <Evidence />
      <Personas />
      <Statements />
      <Start />
      <AskBestie variant="edge" />
    </div>
  )
}
