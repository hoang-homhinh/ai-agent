// Chụp ảnh mock 3D + đo fps (GPU thật). Usage: node scripts/shoot.mjs http://127.0.0.1:4790/ <thư mục ra>
import { chromium } from 'playwright-core'

const base = process.argv[2] ?? 'http://127.0.0.1:4790/'
const out = process.argv[3] ?? '.'
const browser = await chromium.launch({
  executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  args: ['--enable-gpu', '--use-angle=d3d11', '--ignore-gpu-blocklist'],
})
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 1 })
const errors = []
page.on('pageerror', e => errors.push(String(e)))
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
const only = process.env.ONLY ? process.env.ONLY.split(',') : null
const shots = [
  ['mock3d_overview', '?scene=overview'],
  ['mock3d_walk', '?scene=walk'],
  ['mock3d_gate', '?scene=gate'],
  ['mock3d_night', '?scene=overview&theme=night'],
  ['mock3d_chat', '?scene=overview&view=chat'],
].filter(([n]) => !only || only.includes(n))
const fps = {}
for (const [name, qs] of shots) {
  await page.goto(base + qs, { waitUntil: 'networkidle' })
  await page.waitForFunction(() => !!window.__rd)
  await page.waitForTimeout(3500)
  fps[name] = await page.evaluate(() => ({ ...window.__rd.perf }))
  await page.screenshot({ path: `${out}/${name}.png`, fullPage: true })
}
if (!only) {
  // fps khi camera bay liên tục giữa các góc nhìn
  await page.goto(base + '?scene=overview', { waitUntil: 'networkidle' })
  await page.waitForTimeout(1500)
  await page.evaluate(() => { const v = ['all', 'building', 'team', 'meeting', 'lounge']; let i = 0; setInterval(() => window.__rd.view(v[i++ % 3]), 900) })
  await page.waitForTimeout(4200)
  fps.camera_moving = await page.evaluate(() => ({ ...window.__rd.perf }))
}
console.log(JSON.stringify({ fps, errors: errors.slice(0, 8) }, null, 1))
await browser.close()
