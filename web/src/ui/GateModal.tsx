import { X } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { getDoc, postInbox } from '../api/poll'
import type { Gate } from '../api/types'
import { useLive } from '../data/live'
import { renderMarkdown } from './markdown'
import { useUI } from './uiStore'

const EMPTY: Gate[] = []

function DocView({ feature, file }: { feature: string; file: string }) {
  const [text, setText] = useState<string | null>(null)
  const [fail, setFail] = useState(false)
  useEffect(() => {
    let live = true
    setText(null); setFail(false)
    void getDoc(feature, file).then(d => { if (!live) return; if (d) setText(d.text); else setFail(true) })
    return () => { live = false }
  }, [feature, file])
  const html = useMemo(() => (text === null ? '' : renderMarkdown(text, feature)), [text, feature])
  if (fail) return <div className="md"><p>Không mở được {file}.</p></div>
  if (text === null) return <div className="md"><p>Đang tải {file}…</p></div>
  return <div className="md" dangerouslySetInnerHTML={{ __html: html }} />
}

function Side({ g, onDone }: { g: Gate; onDone: () => void }) {
  const [text, setText] = useState('')
  const [confirm, setConfirm] = useState(false)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const pending = !!g.pending_approve_id
  const send = async (kind: 'approve' | 'feedback') => {
    if (kind === 'feedback' && !text.trim()) { setErr('Góp ý cần có nội dung.'); return }
    setBusy(true); setErr('')
    const r = await postInbox({ kind, feature: g.feature, gate: g.index, text: text.trim() || undefined })
    setBusy(false)
    if (!r.ok) { setErr(String(r.data.error ?? `Lỗi ${r.status}`)); return }
    setConfirm(false); setText(''); onDone()
  }
  return (
    <div className="gm-side">
      <div className="note">{g.sym} {g.feature} · chốt {g.index}</div>
      <h2>{g.label}</h2>
      <div className="sum"><b>Tóm tắt của Claude</b><br />{g.summary || 'Claude chưa có tóm tắt cho chốt này. Xem tài liệu bên trái.'}</div>
      <label className="note" htmlFor="gm-text">Góp ý (bắt buộc khi "Gửi góp ý", tùy chọn khi duyệt)</label>
      <textarea id="gm-text" value={text} maxLength={4000} onChange={e => setText(e.target.value)} />
      {err && <div className="err" role="alert">{err}</div>}
      {pending
        ? <div className="pendingbox" role="status">Đã gửi duyệt – chờ Team Lead xác nhận</div>
        : confirm
          ? <div className="confirm"><b>Xác nhận duyệt "{g.label}" cho {g.feature}?</b>
            <div className="row"><button type="button" className="ghost" onClick={() => setConfirm(false)}>Hủy</button>
              <button type="button" className="approve sm" disabled={busy} onClick={() => void send('approve')}>Duyệt chắc chắn</button></div></div>
          : <button type="button" className="approve" onClick={() => setConfirm(true)}><span className="ck">✓</span>Duyệt</button>}
      <button type="button" className="ghost" disabled={busy} onClick={() => void send('feedback')}>Gửi góp ý (chưa duyệt)</button>
      <div className="note">Bấm Duyệt sẽ hỏi xác nhận lần 2. Dashboard chỉ gửi tin vào hộp thư; STATUS do Claude cập nhật.</div>
    </div>
  )
}

export function GateModal() {
  const open = useUI(s => s.gateOpen)
  const close = useUI(s => s.closeGate)
  const want = useUI(s => s.gateFeature)
  const gates = useLive(s => s.state?.board.gates) ?? EMPTY
  const [pick, setPick] = useState<string | null>(null)
  const [file, setFile] = useState<string | null>(null)
  useEffect(() => { if (!open) return; const f = (e: KeyboardEvent) => { if (e.key === 'Escape') close() }; window.addEventListener('keydown', f); return () => window.removeEventListener('keydown', f) }, [open, close])
  if (!open) return null
  if (!gates.length) return (
    <div className="gm-wrap"><div className="gm one"><div className="gm-side"><button type="button" className="x" aria-label="Đóng" onClick={close}><X size={18} /></button>
      <h2>Không có chốt nào đang chờ duyệt</h2><div className="note">Khi một vai nộp bản cuối của chốt ⛔, khung duyệt sẽ có ở đây.</div></div></div></div>
  )
  const g = gates.find(x => x.feature === (pick ?? want)) ?? gates[0]
  const fname = g.files.find(f => f.name === file)?.name ?? g.files[0]?.name ?? null
  return (
    <div className="gm-wrap">
      <div className="gm">
        <div className="gm-doc">
          <div className="gm-tabs">
            {gates.map(x => <button key={x.feature} aria-pressed={x.feature === g.feature} onClick={() => { setPick(x.feature); setFile(null) }}>{x.sym} {x.feature} – {x.label}</button>)}
            <span className="sp" />
          </div>
          <div className="gm-tabs sub">{g.files.map(f => <button key={f.name} aria-pressed={f.name === fname} onClick={() => setFile(f.name)}>{f.name}</button>)}</div>
          <div className="mdwrap">{fname ? <DocView feature={g.feature} file={fname} /> : <div className="md"><p>Chưa có tài liệu để xem cho chốt này.</p></div>}</div>
        </div>
        <div className="gm-side-wrap">
          <button type="button" className="x" aria-label="Đóng" onClick={close}><X size={18} /></button>
          <Side key={g.feature + g.index} g={g} onDone={() => { /* giữ khung mở để thấy "đã gửi duyệt" */ }} />
        </div>
      </div>
    </div>
  )
}
