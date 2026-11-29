import { useEffect, useState } from 'react'
import { useLive } from '../data/live'
import { TEAM, idxOfRole } from '../rd/team'
import { hm, nameOfRole, ROLE_TITLE } from './util'

/** Dòng thời gian 8 làn (một làn mỗi vai); thanh theo từng feature (ký hiệu + sọc cho feature thứ 2 trở đi). */
export function Timeline() {
  const st = useLive(s => s.state)
  const [now, setNow] = useState(Date.now() / 1000)
  useEffect(() => { const t = setInterval(() => setNow(Date.now() / 1000), 5000); return () => clearInterval(t) }, [])
  const tl = st?.board.timeline ?? []
  const feats = [...new Set(tl.map(t => t.feature ?? ''))]
  const t1 = Math.max(now, st?.now ?? now)
  const minStart = tl.length ? Math.min(...tl.map(t => t.start)) : t1 - 3600
  const t0 = Math.min(minStart - 120, t1 - 3600)
  const X = (t: number) => `${Math.max(0, Math.min(100, ((t - t0) / (t1 - t0)) * 100))}%`
  const W = (a: number, b: number) => `${Math.max(0.4, ((b - a) / (t1 - t0)) * 100)}%`
  const ticks = Array.from({ length: 6 }, (_, i) => t0 + ((t1 - t0) * i) / 5)
  const skipped = (r: number) => st?.board.people.find(p => p.role === r)?.status === 'skipped'
  return (
    <div className="panel tlp">
      <h2>Dòng thời gian · {st?.selected.mode === 'feature' ? st.selected.feature : 'tất cả feature'}
        <span className="lg">{feats.filter(Boolean).map(f => `${tl.find(t => t.feature === f)?.sym ?? ''} ${f}`).join(' · ')}</span></h2>
      <div className="tlw">
        {[1, 2, 3, 4, 5, 6, 7, 8].map(r => {
          const m = TEAM[idxOfRole(r)]
          const bars = tl.filter(t => t.role === r)
          return (
            <div className="tlr" key={r}>
              <span className="tln" title={`${nameOfRole(st, r)} · ${ROLE_TITLE[r]}`}>
                <span className="av sm" style={{ background: m.shirt }}>{nameOfRole(st, r)[0]}</span>{r} · {nameOfRole(st, r)} <small>{ROLE_TITLE[r]}</small>
              </span>
              <div className="tlb">
                {skipped(r) && bars.length === 0 && <em>bỏ qua</em>}
                {bars.map(b => {
                  const fi = feats.indexOf(b.feature ?? '')
                  const label = `${b.sym ?? ''} ${b.feature ?? ''}${b.round > 1 ? ` L${b.round}` : ''}${b.verdict === 'FAIL' ? ' FAIL' : ''}`
                  return <span key={b.run_id} className={`seg${b.end === null ? ' run' : ''}${fi > 0 ? ' f2' : ''}${b.verdict === 'FAIL' ? ' fail' : ''}`}
                    style={{ left: X(b.start), width: W(b.start, b.end ?? t1) }} title={`${label} · ${hm(b.start)}${b.end ? ' → ' + hm(b.end) : ' → đang chạy'}`}>{label}</span>
                })}
              </div>
            </div>
          )
        })}
        <div className="tlr axis"><span className="tln" /><div className="tlb">{ticks.map((t, i) => <span key={i} style={{ left: X(t) }}>{hm(t)}</span>)}<i className="now" style={{ left: X(t1) }} /></div></div>
      </div>
    </div>
  )
}
