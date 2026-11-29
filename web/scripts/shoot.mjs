// Chụp ảnh giao diện + đo fps (Chrome GPU thật).
// Dùng: node scripts/shoot.mjs http://127.0.0.1:4799/ <thư mục ra>
// ONLY=real_overview,mock_gate  để chụp một phần. Biến FPS=0 để bỏ đo camera bay.
import { chromium } from 'playwright-core'
import { mkdirSync } from 'node:fs'

const base = process.argv[2] ?? 'http://127.0.0.1:4777/'
const out = process.argv[3] ?? '.'
mkdirSync(out, { recursive: true })
const browser = await chromium.launch({
  executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  args: ['--enable-gpu', '--use-angle=d3d11', '--ignore-gpu-blocklist'],
})
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 1 })
const errors = []
const external = []
page.on('pageerror', e => errors.push(String(e)))
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
page.on('request', r => { const u = new URL(r.url()); if (!['127.0.0.1', 'localhost'].includes(u.hostname) && u.protocol.startsWith('http')) external.push(r.url()) })
const only = process.env.ONLY ? process.env.ONLY.split(',') : null
const shots = [
  ['real_overview', '', 6000],
  ['real_team', '?view=team', 3500],
  ['mock_overview', '?mock=overview', 3500],
  ['mock_walk', '?mock=walk', 3600],
  ['mock_gate', '?mock=gate', 3500],
  ['mock_night', '?mock=overview&theme=night', 3500],
  ['mock_perm_team', '?mock=perm&view=team&sel=3', 3500],
  ['mock_chat', '?mock=overview&view=chat&sel=3', 2500],
  ['mock_log', '?mock=overview&tab=log', 2500],
].filter(([n]) => !only || only.includes(n))
const fps = {}
for (const [name, qs, wait] of shots) {
  await page.goto(base + qs, { waitUntil: 'load' })
  await page.waitForFunction(() => !!window.__rd)
  await page.waitForTimeout(wait)
  fps[name] = await page.evaluate(() => ({ ...window.__rd.perf, anim: window.__rd.anim.active }))
  await page.screenshot({ path: `${out}/${name}.png`, fullPage: true })
}
if (!only && process.env.FPS !== '0') {
  await page.goto(base + '?mock=overview', { waitUntil: 'load' })
  await page.waitForTimeout(1500)
  await page.evaluate(() => { const v = ['all', 'building', 'team', 'meeting', 'lounge']; let i = 0; setInterval(() => window.__rd.view(v[i++ % 5]), 900) })
  await page.waitForTimeout(4600)
  fps.camera_moving = await page.evaluate(() => ({ ...window.__rd.perf }))
}
console.log(JSON.stringify({ fps, external, errors: errors.slice(0, 8) }, null, 1))
await browser.close()
