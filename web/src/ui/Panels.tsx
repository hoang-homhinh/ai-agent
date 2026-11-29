import { useState } from 'react'
import type { LogEntry } from '../api/types'
import { useLive } from '../data/live'
import { useOffice } from '../store'
import { TEAM, idxOfRole } from '../rd/team'
import { ChatThread } from './ChatThread'
import { PersonCard } from './PersonCard'
import { useUI, type SideTab } from './uiStore'
import { dur, hm, hms, nameOfRole, ROLE_TITLE } from './util'

const KIND_LABEL: Record<LogEntry['kind'], string> = {
  start: 'Bắt đầu', stop: 'Xong', tool: 'Tool', pm: 'PM', handback: 'Bàn giao', perm: 'Chờ quyền', reply: 'Trả lời',
}

export function LogPanel() {
  const st = useLive(s => s.state)
  const [open, setOpen] = useState<number | null>(null)
  const rows = [...(st?.log ?? [])].reverse()
  if (!rows.length) return <div className="pc"><div className="note">Chưa có sự kiện nào.</div></div>
  return (
    <div className="pc logp">
      {rows.map((e, i) => {
        const who = e.kind === 'pm' ? 'Bạn' : e.role !== null ? nameOfRole(st, e.role) : e.who
        return (
          <div key={i} className={`logr k-${e.kind}`}>
            <div className="logh" role="button" tabIndex={0} onClick={() => e.detail && setOpen(open === i ? null : i)}
              onKeyDown={ev => { if (ev.key === 'Enter' && e.detail) setOpen(open === i ? null : i) }}>
              <span className="lt">{hms(e.ts)}</span>
              <span className="lw">{e.sym ?? ''} {who}</span>
              <span className="lk">{KIND_LABEL[e.kind]}</span>
              <span className="lx">{e.text}</span>
            </div>
            {open === i && e.detail && <pre className="logd">{e.detail}</pre>}
          </div>
        )
      })}
    </div>
  )
}

export function SidePanel() {
  const tab = useUI(s => s.sideTab)
  const setTab = useUI(s => s.setSideTab)
  const selected = useOffice(s => s.selected)
  const st = useLive(s => s.state)
  const tabs: [SideTab, string][] = [['person', 'Thẻ người'], ['log', 'Nhật ký'], ['chat', 'Chat với Claude']]
  const selRole = selected !== null ? TEAM[selected]?.role : undefined
  const fallback = st?.board.people.find(p => p.role > 0 && (p.status === 'running' || p.status === 'waiting_perm'))?.role
    ?? st?.board.people.find(p => p.role > 0 && p.status === 'done')?.role ?? 3
  const role = selRole !== undefined && selRole >= 0 ? selRole : fallback
  void idxOfRole; void dur; void hm; void ROLE_TITLE
  return (
    <aside className="panel side">
      <div className="sidetabs">{tabs.map(([k, l]) => <button key={k} aria-pressed={tab === k} onClick={() => setTab(k)}>{l}</button>)}</div>
      {tab === 'person' && <PersonCard key={role} role={role} />}
      {tab === 'log' && <LogPanel />}
      {tab === 'chat' && <div className="pc"><ChatThread role={null} who={st?.team.lead?.name ?? 'Claude'} /></div>}
    </aside>
  )
}
