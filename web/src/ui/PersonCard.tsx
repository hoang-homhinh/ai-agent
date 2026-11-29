import { useState } from 'react'
import { postInbox, putTeam } from '../api/poll'
import type { Person, Run } from '../api/types'
import { roleKey } from '../api/types'
import { useLive } from '../data/live'
import { TEAM, idxOfRole } from '../rd/team'
import { ChatThread } from './ChatThread'
import { dur, ellipsis, hm, hms, ROLE_TITLE, toolCounts, tokenText } from './util'

const PILL: Record<string, { c: string; t: string }> = {
  running: { c: 's-prog', t: 'Đang làm' }, waiting_perm: { c: 's-qa', t: 'Chờ cấp quyền' }, stale: { c: 's-idle', t: 'Không thấy hoạt động' },
  done: { c: 's-done', t: 'Xong' }, skipped: { c: 's-idle', t: 'Bỏ qua' }, idle: { c: 's-idle', t: 'Đang rảnh' },
  working: { c: 's-prog', t: 'Đang làm' }, waiting_pm: { c: 's-idle', t: 'Chờ bạn' },
}

export function RenameName({ roleKeyStr, name, after = '' }: { roleKeyStr: string; name: string; after?: string }) {
  const [edit, setEdit] = useState(false)
  const [v, setV] = useState(name)
  const [err, setErr] = useState('')
  const save = async () => {
    const t = v.trim()
    if (t.length < 1 || t.length > 24) { setErr('Tên dài 1 đến 24 ký tự'); return }
    const r = await putTeam(roleKeyStr, t)
    if (!r.ok) { setErr(String(r.data.error ?? 'Không lưu được')); return }
    setEdit(false); setErr('')
  }
  if (!edit) return <>{ellipsis(name, 14)}{after} <button type="button" className="edit" title="Đổi tên" aria-label="Đổi tên" onClick={() => { setV(name); setEdit(true) }}>✎</button></>
  return (
    <span className="rename">
      <input autoFocus value={v} maxLength={24} aria-label="Tên hiển thị" onChange={e => setV(e.target.value)}
        onKeyDown={e => { if (e.key === 'Enter') void save(); if (e.key === 'Escape') { setEdit(false); setErr('') } }} />
      <button type="button" onClick={() => void save()}>Lưu</button>
      {err && <i className="err">{err}</i>}
    </span>
  )
}

function RunCard({ r, cur }: { r: Run; cur: boolean }) {
  const sym = r.sym ?? ''
  const when = r.end ? `${hm(r.start)} → ${hm(r.end)} · ${dur(r.duration_s)} · xong` : `${hm(r.start)} → đang chạy · ${dur(r.duration_s)}`
  return (
    <div className={`runc${cur ? ' cur' : ''}`}>
      <div className="top"><b>{sym} {r.feature ?? 'không rõ feature'} · Lượt {r.round}</b><span className="when">{when}</span></div>
      <dl className="kv">
        <div className="kv-row"><dt>Việc được giao</dt><dd>{r.desc || '—'}</dd></div>
        {r.current_tool && <div className="kv-row"><dt>Tool đang chạy</dt><dd><b>{r.current_tool.text}</b></dd></div>}
        {r.waiting_perm && <div className="kv-row"><dt>Chờ cấp quyền</dt><dd><b>{r.waiting_perm.tool_name ?? 'tool'}</b> · cấp quyền trong terminal</dd></div>}
        <div className="kv-row"><dt>Tool đã dùng</dt><dd>{toolCounts(r)}</dd></div>
        <div className="kv-row"><dt>Token / model</dt><dd>{tokenText(r)}</dd></div>
        {r.files.length > 0 && <div className="kv-row"><dt>File đã đụng</dt><dd>{r.files.slice(-4).map(f => <code key={f}>{f.split('/').slice(-2).join('/')}</code>)}{r.files.length > 4 ? ` +${r.files.length - 4}` : ''}</dd></div>}
      </dl>
    </div>
  )
}

function Actions({ person, feature }: { person: Person; feature: string | null }) {
  const [mode, setMode] = useState<'' | 'redo' | 'stop'>('')
  const [reason, setReason] = useState('')
  const [msg, setMsg] = useState('')
  const live = person.status === 'running' || person.status === 'waiting_perm'
  const send = async (kind: 'redo' | 'stop') => {
    if (!feature) { setMsg('Chọn một feature ở thanh trên trước.'); return }
    if (kind === 'redo' && !reason.trim()) { setMsg('Cần nhập lý do làm lại.'); return }
    const r = await postInbox({ kind, feature, role: roleKey(person.role), text: reason.trim() || undefined })
    if (!r.ok) { setMsg(String(r.data.error ?? 'Lỗi')); return }
    setMode(''); setReason(''); setMsg('Đã gửi vào hộp thư. Claude (Team Lead) sẽ thực hiện.')
  }
  return (
    <>
      <div className="acts">
        <button type="button" onClick={() => { setMode('redo'); setMsg('') }}>↻ Làm lại vai này…</button>
        <button type="button" disabled={!live} title={live ? '' : 'Vai này không đang chạy'} onClick={() => { setMode('stop'); setMsg('') }}>■ Dừng</button>
      </div>
      {mode === 'redo' && <div className="composer"><textarea rows={2} value={reason} placeholder="Lý do làm lại (bắt buộc)" onChange={e => setReason(e.target.value)} />
        <div className="row"><button type="button" className="ghost" onClick={() => setMode('')}>Hủy</button><button type="button" onClick={() => void send('redo')}>Gửi yêu cầu làm lại</button></div></div>}
      {mode === 'stop' && <div className="composer"><div className="note">Dừng vai này? Claude sẽ dừng agent và không gọi vai tiếp theo.</div>
        <div className="row"><button type="button" className="ghost" onClick={() => setMode('')}>Hủy</button><button type="button" onClick={() => void send('stop')}>Xác nhận dừng</button></div></div>}
      {msg && <div className="note" role="status">{msg}</div>}
      <div className="note">Claude (Team Lead) thực hiện; dashboard không tự chạy hay dừng agent.</div>
    </>
  )
}

export function PersonCard({ role }: { role: number }) {
  const st = useLive(s => s.state)
  const feature = useLive(s => s.feature)
  const [tab, setTab] = useState<'status' | 'chat'>(new URLSearchParams(location.search).get('view') === 'chat' ? 'chat' : 'status')
  const m = TEAM[idxOfRole(role)]
  const b = st?.board
  const p = b?.people.find(x => x.role === role)
  if (!m || !st || !b || !p) return <div className="pc"><div className="note">Chưa có dữ liệu.</div></div>
  const key = roleKey(role)
  const name = st.team[key]?.name ?? m.name
  const pill = PILL[p.status] ?? PILL.idle
  const runs = [...p.runs].reverse()
  const syms = (f: string) => b.features.find(x => x.feature === f)?.sym ?? ''
  const outputs = [...new Set(p.runs.flatMap(r => r.files).filter(f => /\/0\d_[^/]+\.md$/.test(f)).map(f => f.split('/').pop()!))]
  const target = feature ?? p.doing?.feature ?? p.last_done?.feature ?? null
  const lead = role === 0
  return (
    <div className="pc">
      <div className="pc-head">
        <span className="av big" style={{ background: m.shirt }}>{name[0]}</span>
        <div className="who"><b><RenameName key={key + name} roleKeyStr={key} name={name} after={` · ${ROLE_TITLE[role]}`} /></b><span>{lead ? 'Team Lead (phiên Claude)' : `${m.agent} · bàn số ${role}`}</span></div>
        <span className="pill" style={{ ['--c' as string]: `var(--${pill.c})` }}>{pill.t}</span>
      </div>
      <div className="seg"><button aria-pressed={tab === 'status'} onClick={() => setTab('status')}>Trạng thái</button><button aria-pressed={tab === 'chat'} onClick={() => setTab('chat')}>Chat với {ellipsis(name, 14)}</button></div>
      {tab === 'status' ? <>
        <div className="doing">
          {lead
            ? <div><span className="k">Đang làm:</span> <b>{st.lead.activity || 'không có hoạt động gần đây'}</b>{st.lead.since ? ` · ${hms(st.lead.since)}` : ''}</div>
            : <div><span className="k">Đang làm:</span> <b>{p.doing ? `${syms(p.doing.feature ?? '')} ${p.doing.feature ?? 'không rõ feature'}` : 'không'}</b>{p.doing ? ` · ${p.doing.tool?.text ?? 'đang làm'}` : ' · đang rảnh'}</div>}
          {p.queue.length > 0 && <div><span className="k">Hồ sơ đang chờ:</span> {p.queue.map(q => <b key={q.feature}>{syms(q.feature)} {q.feature} <small>chờ từ {hm(q.since)}</small></b>)}</div>}
        </div>
        {!lead && runs.length === 0 && <div className="note">Chưa có lượt chạy nào trong dữ liệu.</div>}
        {runs.map(r => <RunCard key={r.run_id} r={r} cur={r.status !== 'done'} />)}
        {outputs.length > 0 && <div className="files">File kết quả: {outputs.map(o => <b key={o}>{o} </b>)}</div>}
        {!lead && <Actions person={p} feature={target} />}
      </> : <ChatThread role={lead ? null : key} who={name} via={!lead} />}
    </div>
  )
}
