import { useEffect, useRef, useState } from 'react'
import { postInbox } from '../api/poll'
import type { ChatMsg } from '../api/types'
import { useLive } from '../data/live'
import { hm } from './util'

const STATUS_TXT: Record<string, string> = { sent: 'Đã gửi', received: 'Claude đã nhận', replied: 'Đã trả lời' }

function Bubble({ m, who }: { m: ChatMsg; who: string }) {
  const [more, setMore] = useState(false)
  const watcher = useLive(s => s.state?.chat.watcher_alive)
  const label = m.kind === 'new_request' ? `Yêu cầu mới: ${m.title ?? ''}` : m.kind === 'approve' ? 'Duyệt' : m.kind === 'feedback' ? 'Góp ý' : m.kind === 'redo' ? 'Làm lại' : m.kind === 'stop' ? 'Dừng' : ''
  const rep = m.reply
  const long = !!rep && rep.text.length > 400
  return (
    <>
      <div className="bub pm"><small>Bạn → {who} · {hm(m.ts)}{label ? ` · ${label}` : ''}</small>{m.text}</div>
      <div className={`st ${m.status}`}><b>{STATUS_TXT[m.status]}</b>{m.status === 'sent' && watcher === false ? ' · Team Lead chưa bật theo dõi hộp thư' : ''}</div>
      {rep && (
        <div className="bub tl"><small>{who} (qua Claude) · {hm(rep.ts)}</small>
          {long && !more ? rep.text.slice(0, 400) + '…' : rep.text}
          {(long && !more) && <button type="button" className="more" onClick={() => setMore(true)}>Xem thêm</button>}
          {rep.truncated && <span className="note">Nội dung đã bị cắt bớt khi ghi log.</span>}
        </div>
      )}
    </>
  )
}

/** Luồng chat. role = null: chat với Claude; 'rd-N-…': chat với một người (qua Claude). */
export function ChatThread({ role, who, via }: { role: string | null; who: string; via?: boolean }) {
  const st = useLive(s => s.state)
  const feature = useLive(s => s.feature)
  const [text, setText] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const end = useRef<HTMLDivElement>(null)
  const msgs = (st?.chat.messages ?? []).filter(m => m.kind !== 'new_request' ? (role === null ? m.role === null : m.role === role) : role === null)
  useEffect(() => { end.current?.scrollIntoView({ block: 'end' }) }, [msgs.length])
  const target = feature ?? st?.selected.feature ?? null
  const send = async () => {
    const t = text.trim()
    if (!t) { setErr('Hãy nhập nội dung.'); return }
    setBusy(true); setErr('')
    const body: Record<string, unknown> = { kind: 'chat', text: t, feature: feature }
    if (role) body.role = role
    const r = await postInbox(body)
    setBusy(false)
    if (!r.ok) { setErr(String(r.data.error ?? `Lỗi ${r.status}`)); return }
    setText('')
  }
  return (
    <>
      {via && <div className="via">Tin đi qua Claude (Team Lead) · Claude chuyển cho {who} hoặc trả lời thay khi {who} đã xong</div>}
      <div className="msgs">
        {msgs.length === 0 && <div className="note">Chưa có tin nào. Tin của bạn nằm trong hộp thư; Team Lead đọc khi rảnh.</div>}
        {msgs.map(m => <Bubble key={m.id} m={m} who={who} />)}
        <div ref={end} />
      </div>
      <div className="composer">
        <textarea value={text} placeholder={`Nhắn cho ${who}… (Enter gửi, Shift+Enter xuống dòng)`} rows={2} maxLength={4000}
          onChange={e => setText(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void send() } }} />
        {err && <div className="err" role="alert">{err}</div>}
        <div className="row"><span className="note">{target ? `Gắn: ${target}` : 'Chat chung'}{role ? ` · ${role}` : ''}</span>
          <button type="button" disabled={busy} onClick={() => void send()}>Gửi</button></div>
      </div>
    </>
  )
}
