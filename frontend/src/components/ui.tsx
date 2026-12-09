import { useEffect, useState, type ButtonHTMLAttributes, type ReactNode } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import { motion } from 'motion/react'
import { useAuth, useUi } from '@/store/auth'
import { ALGORITHMS, AUTHOR, CATEGORY_EMOJI, CATEGORY_GRADIENT } from '@/lib/constants'
import type { RecItem } from '@/types'

/* ------------------------------------------------------------------ 基础 */

export function Button({ variant = 'mint', className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'mint' | 'cream' | 'grape' }) {
  return <button {...props} className={`btn btn-${variant} ${className}`} />
}

export function Reveal({ children, className = '', delay = 0 }: { children: ReactNode; className?: string; delay?: number }) {
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: 18 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: '-40px' }}
      transition={{ duration: 0.6, delay, ease: [0.22, 1, 0.36, 1] }}
    >
      {children}
    </motion.div>
  )
}

export function Pill({ active, onClick, children }: { active?: boolean; onClick?: () => void; children: ReactNode }) {
  return (
    <button type="button" onClick={onClick} className={`pill ${active ? 'pill-active' : 'hover:bg-cream/60'}`}>
      {children}
    </button>
  )
}

export function Tabs<T extends string>({ tabs, value, onChange, dark }: { tabs: { key: T; label: string }[]; value: T; onChange: (k: T) => void; dark?: boolean }) {
  return (
    <div className={`inline-flex flex-wrap gap-1 rounded-full p-1 ${dark ? 'bg-black/25' : 'bg-plum/5 ring-1 ring-plum/10'}`}>
      {tabs.map((t) => (
        <button
          key={t.key}
          type="button"
          onClick={() => onChange(t.key)}
          className={`rounded-full px-4 py-1.5 text-sm font-semibold transition-colors ${value === t.key ? 'bg-paper text-plum shadow-sm' : dark ? 'text-cream/80 hover:text-cream' : 'text-plum/70 hover:text-plum'}`}
        >
          {t.label}
        </button>
      ))}
    </div>
  )
}

export function Accordion({ items, dark }: { items: { title: string; body: ReactNode }[]; dark?: boolean }) {
  const [open, setOpen] = useState<number | null>(0)
  return (
    <div className="space-y-3">
      {items.map((it, i) => (
        <div key={it.title} className={`card overflow-hidden ${dark ? '' : 'shadow-sm'}`}>
          <button type="button" onClick={() => setOpen(open === i ? null : i)} className="flex w-full items-center justify-between px-5 py-4 text-left font-semibold">
            <span>{it.title}</span>
            <span className={`ml-4 text-forest transition-transform ${open === i ? 'rotate-45' : ''}`}>+</span>
          </button>
          {open === i && <div className="px-5 pb-4 text-sm leading-relaxed text-ink/75">{it.body}</div>}
        </div>
      ))}
    </div>
  )
}

export function StickerNumber({ value, label, suffix = '' }: { value: number; label: string; suffix?: string }) {
  const [shown, setShown] = useState(0)
  useEffect(() => {
    let raf = 0
    const start = performance.now()
    const dur = 1200
    const tick = (now: number) => {
      const p = Math.min(1, (now - start) / dur)
      setShown(Math.round(value * (1 - Math.pow(1 - p, 3))))
      if (p < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [value])
  return (
    <div className="card px-6 py-5">
      <div className="font-display text-3xl text-terra tabular-nums md:text-4xl">
        {shown.toLocaleString()}
        {suffix}
      </div>
      <div className="mt-1 text-sm text-ink/70">{label}</div>
    </div>
  )
}

export function Stars({ value, onChange, size = 'text-base' }: { value: number; onChange?: (v: number) => void; size?: string }) {
  return (
    <span className={`inline-flex ${size} leading-none ${onChange ? 'cursor-pointer' : ''}`} title={`${value} 分`}>
      {[1, 2, 3, 4, 5].map((i) => (
        <span
          key={i}
          onClick={() => onChange?.(i)}
          className={`${i <= Math.round(value) ? 'text-amber-400' : 'text-ink/20'} ${onChange ? 'hover:scale-110 transition-transform' : ''}`}
        >
          ★
        </span>
      ))}
    </span>
  )
}

export function CategoryVisual({ category, name, imageUrl, className = '', showName = true, zoomOnHover = false }: { category: string; name: string; imageUrl?: string | null; className?: string; showName?: boolean; zoomOnHover?: boolean }) {
  const [broken, setBroken] = useState(false)
  const src = imageUrl && !broken ? imageUrl : ''
  return (
    <div className={`relative flex items-center justify-center overflow-hidden bg-gradient-to-br ${CATEGORY_GRADIENT[category] ?? 'from-plum-soft to-plum'} ${className}`}>
      {src ? (
        <img
          src={src}
          alt={name}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setBroken(true)}
          className={`absolute inset-0 h-full w-full object-cover ${zoomOnHover ? 'transition-transform duration-500 group-hover/card:scale-105' : ''}`}
        />
      ) : (
        <span className="text-5xl drop-shadow-sm md:text-6xl">{CATEGORY_EMOJI[category] ?? '🎬'}</span>
      )}
      {showName && (
        <span className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/60 to-transparent px-3 pb-1.5 pt-5 text-xs font-semibold text-white drop-shadow">
          <span className="block truncate">{name}</span>
        </span>
      )}
    </div>
  )
}

export function TicketTag({ price }: { price: number }) {
  if (price > 0) return <span>· 门票 ¥{price}</span>
  if (price === 0) return <span>· 免费开放</span>
  return <span>· 门票以现场公示为准</span>
}

/* ------------------------------------------------------------------ 雷达图 */

export function Radar({ values, labels, dark, size = 260 }: { values: Record<string, number>; labels: string[]; dark?: boolean; size?: number }) {
  const n = labels.length
  const cx = size / 2
  const cy = size / 2
  const r = size / 2 - 34
  const point = (i: number, v: number) => {
    const ang = (Math.PI * 2 * i) / n - Math.PI / 2
    return [cx + Math.cos(ang) * r * v, cy + Math.sin(ang) * r * v] as const
  }
  const max = Math.max(0.0001, ...labels.map((l) => Math.abs(values[l] ?? 0)))
  const poly = labels.map((l, i) => point(i, Math.max(0, (values[l] ?? 0) / max)).join(',')).join(' ')
  return (
    <svg viewBox={`0 0 ${size} ${size}`} className="max-w-full" role="img" aria-label="偏好雷达图">
      {[0.33, 0.66, 1].map((k) => (
        <polygon key={k} points={labels.map((_, i) => point(i, k).join(',')).join(' ')} fill="none" stroke={dark ? 'rgba(247,245,235,0.25)' : 'rgba(67,39,59,0.18)'} />
      ))}
      {labels.map((_, i) => {
        const [x, y] = point(i, 1)
        return <line key={i} x1={cx} y1={cy} x2={x} y2={y} stroke={dark ? 'rgba(247,245,235,0.25)' : 'rgba(67,39,59,0.18)'} />
      })}
      <polygon points={poly} fill={dark ? 'rgba(246,231,225,0.3)' : 'rgba(178,83,64,0.22)'} stroke={dark ? '#f6e7e1' : '#b25340'} strokeWidth={2} />
      {labels.map((l, i) => {
        const [x, y] = point(i, 1.17)
        return (
          <text key={l} x={x} y={y} textAnchor="middle" dominantBaseline="middle" fontSize={11} fill={dark ? '#faf6e8' : '#222222'}>
            {l.replace('与展馆', '')}
          </text>
        )
      })}
    </svg>
  )
}

/* ------------------------------------------------------------------ 导航与页脚 */

const NAV = [
  { to: '/', label: '首页' },
  { to: '/recommend', label: '推荐' },
  { to: '/attractions', label: '景点库' },
  { to: '/lab/compare', label: '算法对比' },
  { to: '/about', label: '关于' },
]

export function PillNav() {
  const { user, logout } = useAuth()
  const dataMode = useUi((s) => s.dataMode)
  const [open, setOpen] = useState(false)
  const navigate = useNavigate()
  return (
    <div className="fixed inset-x-0 top-0 z-50 border-b border-plum/10 bg-cream/90 backdrop-blur">
      <nav className="mx-auto flex h-14 w-full max-w-6xl items-center gap-2 px-4 md:px-6">
        <Link to="/" className="font-display text-base tracking-wide text-plum">
          闺蜜，您去哪啊？
        </Link>
        <div className="ml-4 hidden items-center gap-1 md:flex">
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === '/'} className={({ isActive }) => `rounded-full px-3 py-1.5 text-sm font-semibold transition-colors ${isActive ? 'bg-plum text-cream' : 'text-plum/75 hover:text-plum'}`}>
              {n.label}
            </NavLink>
          ))}
        </div>
        <div className="ml-auto flex items-center gap-2">
          {dataMode === 'mock' && <span className="hidden rounded-full bg-terra-soft px-2.5 py-1 text-xs font-semibold text-terra sm:inline">演示数据</span>}
          {user ? (
            <>
              <Link to="/me" className="hidden rounded-full px-3 py-1.5 text-sm font-semibold text-plum ring-1 ring-plum/15 sm:inline">
                {user.is_seed ? user.seed_role : user.nickname}
              </Link>
              <button
                type="button"
                className="rounded-full px-2 py-1.5 text-sm text-plum/70 hover:text-plum"
                onClick={() => {
                  logout()
                  navigate('/')
                }}
              >
                退出
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="rounded-full px-3 py-1.5 text-sm font-semibold text-plum">
                登录
              </Link>
              <Link to="/register" className="hidden rounded-full bg-plum px-3 py-1.5 text-sm font-semibold text-cream sm:inline">
                注册
              </Link>
            </>
          )}
          <Link to="/recommend" className="hidden rounded-full bg-terra px-4 py-1.5 text-sm font-semibold text-paper hover:bg-terra-deep md:inline">
            开始推荐 →
          </Link>
          <button type="button" aria-label="菜单" onClick={() => setOpen(!open)} className="rounded-full px-2.5 py-1 text-lg font-bold text-plum md:hidden">
            ☰
          </button>
        </div>
      </nav>
      {open && (
        <div className="border-t border-plum/10 bg-cream p-4 md:hidden">
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === '/'} onClick={() => setOpen(false)} className="block rounded-xl px-4 py-3 font-semibold text-plum">
              {n.label}
            </NavLink>
          ))}
        </div>
      )}
    </div>
  )
}

export function Footer() {
  return (
    <footer className="contour relative overflow-hidden pt-16 text-cream">
      <div className="mx-auto grid max-w-6xl gap-10 px-6 pb-10 md:grid-cols-4">
        <div>
          <div className="font-display text-xl text-paper">闺蜜，您去哪啊？</div>
          <p className="mt-3 text-sm text-cream/75">基于内容、ItemCF 与 NCF 的个性化旅游景点推荐系统。课程设计作品，非商用。</p>
        </div>
        <FooterCol title="页面" items={[['首页', '/'], ['推荐', '/recommend'], ['景点库', '/attractions'], ['我的画像', '/me'], ['算法对比', '/lab/compare']]} />
        <FooterCol title="算法与数据" items={ALGORITHMS.filter((a) => a.key !== 'popular').map((a) => [a.label, '/lab/compare'] as [string, string]).concat([['数据来源与边界', '/about']])} />
        <div>
          <div className="font-display text-sm text-paper">联系</div>
          <ul className="mt-3 space-y-2 text-sm text-cream/85">
            <li>
              <a className="underline-offset-4 hover:underline" href={AUTHOR.github} target="_blank" rel="noreferrer">
                github.com/NiuBi66666688
              </a>
            </li>
            <li>
              <a className="underline-offset-4 hover:underline" href={`mailto:${AUTHOR.email}`}>
                {AUTHOR.email}
              </a>
            </li>
          </ul>
        </div>
      </div>
      <ArcText text="BESTIE, WHERE TO?" />
      <div className="flex items-center justify-between px-6 pb-6 text-xs text-cream/70">
        <span>课程设计作品・非商用・2026</span>
        <button type="button" className="rounded-full bg-paper px-4 py-2 font-semibold text-plum" onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}>
          回到顶部 ↑
        </button>
      </div>
    </footer>
  )
}

function FooterCol({ title, items }: { title: string; items: [string, string][] }) {
  return (
    <div>
      <div className="font-display text-sm text-paper">{title}</div>
      <ul className="mt-3 space-y-2 text-sm text-cream/85">
        {items.map(([label, to]) => (
          <li key={label + to}>
            <Link className="underline-offset-4 hover:underline" to={to}>
              {label}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

function ArcText({ text }: { text: string }) {
  const id = 'arc'
  return (
    <svg viewBox="0 0 1200 260" className="w-full" aria-hidden>
      <defs>
        <path id={id} d="M 60 220 Q 600 -40 1140 220" fill="none" />
      </defs>
      <text className="font-serif" fill="rgba(247,245,235,0.22)" fontSize="92" letterSpacing="10">
        <textPath href={`#${id}`} startOffset="50%" textAnchor="middle">
          {text}
        </textPath>
      </text>
    </svg>
  )
}

/* ------------------------------------------------------------------ 推荐卡片 */

export function AttractionCard({ item, favorited, onFavorite, algorithm }: { item: RecItem; favorited?: boolean; onFavorite?: () => void; algorithm?: string }) {
  const [open, setOpen] = useState(false)
  const s = item.scores
  const bars: [string, number | null | undefined][] = [
    ['类型匹配', s?.type_match],
    ['文本匹配', s?.text_match],
    ['NCF', s?.ncf],
    ['ItemCF', s?.itemcf],
    ['热度', s?.popularity],
    ['距离', s?.distance],
    ['季节', s?.season],
  ]
  return (
    <article className="card group/card overflow-hidden transition-all hover:-translate-y-0.5 hover:shadow-md hover:shadow-plum/10">
      <div className="grid gap-4 p-4 md:grid-cols-[1fr_220px] md:gap-5 md:p-5">
        <div className="flex flex-col">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-mint px-2.5 py-0.5 text-xs font-semibold text-forest">{item.category}</span>
            <span className="text-xs text-ink/60">
              {item.city}
              {item.distance_km != null && ` · 距你约 ${item.distance_km} 公里（直线）`}
            </span>
          </div>
          <h3 className="mt-2 text-xl font-bold">{item.name}</h3>
          <div className="mt-1 flex items-center gap-2 text-sm text-ink/70">
            <Stars value={item.avg_rating} />
            <span>{item.avg_rating.toFixed(1)}</span>
            <span>· {item.rating_count.toLocaleString()} 条评分</span>
          </div>
          <p className="mt-3 rounded-2xl bg-mint/50 px-3 py-2 text-sm text-forest">{item.reason}</p>
          <div className="mt-auto flex flex-wrap items-center gap-2 pt-3 text-sm">
            <Link to={`/attractions/${item.attraction_id}`} className="rounded-full border-2 border-forest/30 px-4 py-1.5 font-semibold text-forest hover:bg-mint">
              查看详情
            </Link>
            {onFavorite && (
              <button type="button" onClick={onFavorite} className={`rounded-full px-3 py-1.5 font-semibold ${favorited ? 'bg-forest text-cream' : 'border-2 border-forest/30 text-forest hover:bg-mint'}`}>
                {favorited ? '★ 已收藏' : '☆ 收藏'}
              </button>
            )}
            {item.scores && (
              <button type="button" onClick={() => setOpen(!open)} className="text-xs font-semibold text-plum/80 underline-offset-4 hover:underline">
                {open ? '收起依据' : '为什么推荐？'}
              </button>
            )}
            {algorithm && <span className="ml-auto text-xs text-ink/50">{algorithm}</span>}
          </div>
          {open && (
            <div className="mt-3 grid grid-cols-1 gap-1.5 rounded-2xl bg-cream/70 p-3 sm:grid-cols-2">
              {bars
                .filter(([, v]) => v != null)
                .map(([label, v]) => (
                  <div key={label} className="flex items-center gap-2 text-xs">
                    <span className="w-14 text-ink/60">{label}</span>
                    <span className="h-2 flex-1 overflow-hidden rounded-full bg-ink/10">
                      <span className="block h-full rounded-full bg-grape" style={{ width: `${Math.round(Math.min(1, Math.max(0, v ?? 0)) * 100)}%` }} />
                    </span>
                    <span className="w-9 text-right tabular-nums">{(v ?? 0).toFixed(2)}</span>
                  </div>
                ))}
            </div>
          )}
        </div>
        <CategoryVisual category={item.category} name={item.name} imageUrl={item.image_url} className="h-40 w-full md:h-full" zoomOnHover />
      </div>
    </article>
  )
}

export function Loading({ label = '加载中…' }: { label?: string }) {
  return <div className="rounded-3xl bg-cream/70 px-6 py-10 text-center text-sm text-ink/60">{label}</div>
}

export function ErrorBox({ message }: { message: string }) {
  return <div className="rounded-3xl border-2 border-red-300 bg-red-50 px-6 py-4 text-sm text-red-700">{message}</div>
}
