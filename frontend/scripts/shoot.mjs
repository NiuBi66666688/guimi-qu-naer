import puppeteer from 'puppeteer-core'
import fs from 'node:fs/promises'
import path from 'node:path'

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe'
const CDP = 'http://127.0.0.1:9222'
const BASE = 'http://localhost:5174'
const API = 'http://127.0.0.1:8020'
const OUT = path.resolve('../docs/screenshots')
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

await fs.mkdir(OUT, { recursive: true })

// 本机直接 launch 会被拦，改为连接外部已启动的 headless Edge（--remote-debugging-port=9222）
const browser = await puppeteer.connect({ browserURL: CDP, defaultViewport: null })
// 隔离上下文：公开页必须无登录态，功能页单独注入 token
const pubCtx = await browser.createBrowserContext()
const appCtx = await browser.createBrowserContext()

async function newPage(ctx, w = 1440, h = 900, scale = 1.5) {
  const page = await ctx.newPage()
  await page.setViewport({ width: w, height: h, deviceScaleFactor: scale })
  await page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'reduce' }])
  page.setDefaultNavigationTimeout(90000)
  return page
}

async function shoot(page, file, { sel = null, offset = -12, extra = 0, wait = 1400 } = {}) {
  if (sel) {
    await page.evaluate(
      (s, off, ex) => {
        const el = document.querySelector(s)
        if (!el) return
        const y = el.getBoundingClientRect().top + window.scrollY + off + ex
        window.scrollTo(0, Math.max(0, y))
      },
      sel,
      offset,
      extra,
    )
  } else {
    await page.evaluate(() => window.scrollTo(0, 0))
  }
  await sleep(wait)
  await page.screenshot({ path: path.join(OUT, file), type: 'jpeg', quality: 86 })
  console.log('  ✓', file)
}

/* ---------------------------------------------------------- 未登录：宣传首页 */
const pub = await newPage(pubCtx)
await pub.goto(`${BASE}/`, { waitUntil: 'networkidle2' })
await sleep(2500)

const shots = [
  ['01-landing-hero.jpg', null, 0],
  ['02-landing-dark.jpg', '[data-idx="02"]', -60],
  ['03-landing-steps.jpg', '[data-idx="03"]', -40],
  ['04-landing-steps2.jpg', '[data-idx="03"]', -40, 700],
  ['05-landing-evidence.jpg', '[data-idx="04"]', -70],
  ['06-landing-personas.jpg', '#personas', -20],
  ['07-landing-start.jpg', '[data-idx="07"]', -10],
]
for (const [file, sel, offset, extra = 0] of shots) {
  await shoot(pub, file, { sel, offset, extra })
}

/* ---------------------------------------------------------- 登录：功能页 */
const login = await fetch(`${API}/api/auth/demo-login`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ username: 'demo_history' }),
}).then((r) => r.json())
if (!login.access_token) throw new Error('demo login failed: ' + JSON.stringify(login).slice(0, 200))

const app = await newPage(appCtx)
await app.evaluateOnNewDocument(
  (token, user) => {
    localStorage.setItem('guimi_token', token)
    localStorage.setItem('guimi_user', JSON.stringify(user))
  },
  login.access_token,
  login.user,
)

const pages = [
  ['08-system-overview.jpg', '/system', 2500],
  ['09-recommend.jpg', '/recommend', 4500],
  ['10-profile.jpg', '/me', 3500],
  ['11-compare.jpg', '/lab/compare', 7000],
  ['12-attractions.jpg', '/attractions', 3000],
]
for (const [file, url, wait] of pages) {
  await app.goto(`${BASE}${url}`, { waitUntil: 'networkidle2' })
  await sleep(wait)
  await shoot(app, file, { wait: 600 })
}

/* 景点详情：取一个带图的景点 */
const detailId = 5359
await app.goto(`${BASE}/attractions/${detailId}`, { waitUntil: 'networkidle2' })
await sleep(3000)
await shoot(app, '13-attraction-detail.jpg', { wait: 600 })

/* ---------------------------------------------------------- 手机宽度首屏 */
const mob = await newPage(pubCtx, 390, 844, 2)
await mob.goto(`${BASE}/`, { waitUntil: 'networkidle2' })
await sleep(2500)
await shoot(mob, '14-mobile-hero.jpg', { wait: 800 })

await browser.disconnect()
const files = (await fs.readdir(OUT)).filter((f) => f.endsWith('.jpg')).sort()
console.log('\ndone:', files.length, 'files')
for (const f of files) {
  const s = await fs.stat(path.join(OUT, f))
  console.log(' ', f, Math.round(s.size / 1024) + ' KB')
}