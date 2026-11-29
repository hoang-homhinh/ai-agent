import { AlertTriangle, Building2, CheckCircle2, Clock3, Coins, Hourglass, Monitor, Moon, Plus, Stamp, Sun } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { State } from '../api/types'
import { useLive } from '../data/live'
import { useOffice, type ThemePref } from '../store'
import { useUI } from './uiStore'
import { hms, kfmt, nameOfRole, startOfToday } from './util'

const THEMES: { id: ThemePref; icon: typeof Sun; label: string }[] = [
  { id: 'light', icon: Sun, label: 'Giao diện sáng' },
  { id: 'system', icon: Monitor, label: 'Theo giờ thật và hệ thống' },
  { id: 'dark', icon: Moon, label: 'Giao diện tối' },
]

export function TopBar() {
  const theme = useOffice(s => s.theme)
  const setTheme = useOffice(s => s.setTheme)
  const st = useLive(s => s.state)
  const feature = useLive(s => s.feature)
  const setFeature = useLive(s => s.setFeature)
  const lastOk = useLive(s => s.lastOk)
  const error = useLive(s => s.error)
  const mock = useLive(s => s.mock)
  const setNewReq = useUI(s => s.setNewReq)
  const [, force] = useState(0)
  useEffect(() => { const t = setInterval(() => force(n => n + 1), 1000); return () => clearInterval(t) }, [])
  const active = st?.board.features.filter(f => !f.complete) ?? []
  const running = st?.board.features.filter(f => f.state === 'running').length ?? 0
  const ago = lastOk ? Math.max(0, Math.round((Date.now() - lastOk) / 1000)) : null
  const now = new Date()
  return (
    <header className="topbar">
      <div className="brand">
        <span className="brand-mark"><Building2 size={20} /></span>
        <div><h1>Phòng R&amp;D</h1><p>8 vai làm lần lượt theo quy trình · Claude điều phối · hiển thị từ sự kiện thật, không tốn token</p></div>
      </div>
      <label className="fsel"><small>Feature</small>
        <select value={feature ?? ''} onChange={e => setFeature(e.target.value || null)} aria-label="Chọn feature">
          <option value="">Tất cả đang chạy ({active.length})</option>
          {st?.features.map(f => <option key={f.name} value={f.name}>{f.name}</option>)}
        </select>
      </label>
      <button type="button" className="newreq" onClick={() => setNewReq(true)}><Plus size={15} />Yêu cầu mới</button>
      <div className="clock">
        {mock && <span className="sample">Dữ liệu mẫu</span>}
        <span className="time">{`${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`}</span>
        <span className="phase">
          <b><i className={`conn${error ? ' off' : ''}`} />{error ? 'Mất kết nối' : ago === null ? 'Đang tải…' : `Cập nhật ${hms(lastOk / 1000)}`}</b>
          <small>{running}/2 feature song song</small>
        </span>
      </div>
      <div className="theme" role="group" aria-label="Giao diện">
        {THEMES.map(t => (
          <button key={t.id} type="button" aria-pressed={theme === t.id} title={t.label} aria-label={t.label} onClick={() => setTheme(t.id)}><t.icon size={15} /></button>
        ))}
      </div>
    </header>
  )
}

export function Banners({ st }: { st: State | null }) {
  const error = useLive(s => s.error)
  const noLog = st?.warnings.some(w => w.code === 'no_log')
  return (
    <>
      {error && <div className="banner bad" role="alert">{error} Giao diện giữ trạng thái cũ và sẽ thử lại.</div>}
      {noLog && <div className="banner">Chưa có log sự kiện (events.jsonl). Phòng sẽ cập nhật khi hook ghi sự kiện đầu tiên.</div>}
    </>
  )
}

export function StatCards() {
  const st = useLive(s => s.state)
  const b = st?.board
  const today = startOfToday()
  const people = b?.people.filter(p => p.role > 0) ?? []
  const working = people.filter(p => p.status === 'running' || p.status === 'waiting_perm')
  const queued = b?.features.filter(f => f.state === 'queued') ?? []
  const runs = people.flatMap(p => p.runs)
  const doneToday = b?.timeline.filter(t => t.end !== null && t.end >= today).length ?? 0
  const tokens = runs.filter(r => r.start >= today).reduce((a, r) => ({ n: a.n + (r.tokens?.new ?? 0), c: a.c + (r.tokens?.cache_read ?? 0) }), { n: 0, c: 0 })
  const gates = b?.gates.length ?? 0
  const warn = st?.warnings.filter(w => w.code !== 'bad_lines').length ?? 0
  const cards = [
    { label: 'Đang làm', token: 's-prog', icon: Clock3, value: working.length, sub: working.length ? working.map(p => `${nameOfRole(st, p.role)}${p.doing?.feature ? ' · ' + (b?.features.find(f => f.feature === p.doing?.feature)?.sym ?? '') + ' ' + p.doing.feature : ''}`).join(', ') : 'không ai đang chạy' },
    { label: 'Chờ duyệt', token: 's-review', icon: Stamp, value: gates, sub: gates ? `phòng PM · ${gates} chốt` : 'không có chốt chờ' },
    { label: 'Chờ người bận', token: 's-qa', icon: Hourglass, value: queued.length, sub: queued.length ? queued.map(f => `${f.sym ?? ''} ${f.feature} chờ ${nameOfRole(st, typeof f.need_role === 'number' ? f.need_role : 0)}`).join(', ') : '—' },
    { label: 'Xong hôm nay', token: 's-done', icon: CheckCircle2, value: doneToday, sub: 'lượt chạy xong' },
    { label: 'Token hôm nay', token: 'accent', icon: Coins, value: kfmt(tokens.n), sub: `mới · cache đọc ${kfmt(tokens.c)}` },
    { label: 'Cảnh báo', token: 's-blocked', icon: AlertTriangle, value: warn, sub: warn ? st!.warnings.filter(w => w.code !== 'bad_lines').map(w => w.code).slice(0, 2).join(', ') : 'không có' },
  ]
  return (
    <div className="stats">
      {cards.map(c => (
        <div key={c.label} className="stat" style={{ ['--c' as string]: `var(--${c.token})` }}>
          <span className="stat-ic"><c.icon size={18} /></span>
          <span className="stat-txt"><span className="stat-label">{c.label}</span><span className="stat-val">{c.value}</span><span className="stat-sub" title={c.sub}>{c.sub}</span></span>
        </div>
      ))}
    </div>
  )
}

const FSTATE: Record<string, string> = { running: 'đang chạy', stale: 'không thấy hoạt động', gate: 'chờ bạn duyệt', queued: 'xếp hàng chờ người bận', ready: 'chờ Claude giao việc', idle: 'đang rảnh' }

export function Strip() {
  const st = useLive(s => s.state)
  const openGate = useUI(s => s.openGate)
  if (!st) return <div className="rdstrip">Đang tải…</div>
  const gates = st.board.gates
  if (gates.length) return (
    <div className="rdstrip gate"><Stamp size={16} /> <b>{gates.length} chốt chờ bạn duyệt:</b>
      {gates.map(g => <span key={g.feature}>{g.sym} {g.feature} – {g.label}</span>)}
      <button type="button" onClick={() => openGate(null)}>Mở khung duyệt</button></div>
  )
  const fs = st.board.features.filter(f => !f.complete)
  if (!fs.length) return <div className="rdstrip">Không có feature nào đang chạy. Dùng "Yêu cầu mới" để bắt đầu.</div>
  return (
    <div className="rdstrip">{fs.map(f => <span key={f.feature}><b>{f.sym} {f.feature}:</b> {f.current || FSTATE[f.state] || f.state}</span>)}</div>
  )
}
