import type { Run, State } from '../api/types'
import { roleKey } from '../api/types'

export const pad = (n: number) => String(n).padStart(2, '0')
export const hms = (ts: number) => { const d = new Date(ts * 1000); return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}` }
export const hm = (ts: number) => { const d = new Date(ts * 1000); return `${pad(d.getHours())}:${pad(d.getMinutes())}` }
export function dur(s: number): string {
  s = Math.max(0, Math.round(s))
  if (s < 60) return `${s} giây`
  if (s < 3600) return `${Math.floor(s / 60)} phút`
  return `${Math.floor(s / 3600)}g ${pad(Math.floor((s % 3600) / 60))}p`
}
export const kfmt = (n: number) => (n >= 1e6 ? `${(n / 1e6).toFixed(1).replace('.', ',')}M` : n >= 1000 ? `${Math.round(n / 1000)}k` : String(n))
export const ellipsis = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1) + '…' : s)

export const ROLE_TITLE = ['Team Lead', 'BA', 'Architect', 'Dev', 'AI/OCR', 'Reviewer', 'QC', 'Writer', 'DevOps']
export const nameOfRole = (st: State | null, role: number) => st?.team?.[roleKey(role)]?.name ?? (role === 0 ? 'Claude' : `Vai ${role}`)

export function modelShort(m: string | null | undefined): string {
  if (!m) return '—'
  const x = /(opus|sonnet|haiku|fable)/.exec(m)
  return x ? x[1] : m
}
export function tokenText(r: Run): string {
  const t = r.tokens
  if (!t) return '—'
  return `mới ${kfmt(t.new)} · cache ${kfmt(t.cache_read)} · ${modelShort(t.model)}`
}
export function toolCounts(r: Run): string {
  const e = Object.entries(r.tool_counts).sort((a, b) => b[1] - a[1]).slice(0, 6)
  return e.length ? e.map(([k, v]) => `${k} ${v}`).join(' · ') : '—'
}
export function startOfToday(): number { const d = new Date(); d.setHours(0, 0, 0, 0); return d.getTime() / 1000 }
