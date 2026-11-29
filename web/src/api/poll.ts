import { useLive } from '../data/live'
import { source } from '../data/rdWorld'
import type { State } from './types'

const base = ''

export async function getState(feature: string | null, session: string | null): Promise<State> {
  const q = new URLSearchParams()
  if (feature) q.set('feature', feature)
  if (session) q.set('session', session)
  const r = await fetch(`${base}/api/state${q.size ? '?' + q : ''}`, { cache: 'no-store' })
  if (!r.ok) throw new Error('HTTP ' + r.status)
  return (await r.json()) as State
}

export function applyState(s: State, snap = false) {
  useLive.getState().setState(s)
  source.world.apply(s, { snap })
}

/** Poll 2 s (tab ẩn 10 s, lỗi mạng 5 s). Trả hàm dừng. */
export function startPolling(): () => void {
  let stop = false
  let timer: number | undefined
  const loop = async () => {
    let wait = 2000
    try {
      const { feature, session } = useLive.getState()
      applyState(await getState(feature, session))
    } catch {
      useLive.getState().setError('Mất kết nối – server đã dừng?')
      wait = 5000
    }
    if (document.hidden) wait = Math.max(wait, 10000)
    if (!stop) timer = window.setTimeout(loop, wait)
  }
  loop()
  const poke = () => { window.clearTimeout(timer); if (!stop) void loop() }
  const unsub = useLive.subscribe((s, p) => { if (s.feature !== p.feature || s.session !== p.session) poke() })
  document.addEventListener('visibilitychange', poke)
  return () => { stop = true; window.clearTimeout(timer); unsub(); document.removeEventListener('visibilitychange', poke) }
}

async function send(method: string, path: string, body: unknown): Promise<{ ok: boolean; status: number; data: Record<string, unknown> }> {
  try {
    const r = await fetch(base + path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
    let data: Record<string, unknown> = {}
    try { data = await r.json() } catch { /* không có thân */ }
    return { ok: r.ok, status: r.status, data }
  } catch {
    return { ok: false, status: 0, data: { error: 'Không kết nối được tới server' } }
  }
}

export const postInbox = (body: Record<string, unknown>) => send('POST', '/api/inbox', body)
export const putTeam = (role: string, name: string) => send('PUT', '/api/team', { role, name })

export async function getDoc(feature: string, path: string): Promise<{ text: string } | null> {
  try {
    const r = await fetch(`${base}/api/doc?feature=${encodeURIComponent(feature)}&path=${encodeURIComponent(path)}`, { cache: 'no-store' })
    return r.ok ? ((await r.json()) as { text: string }) : null
  } catch { return null }
}
