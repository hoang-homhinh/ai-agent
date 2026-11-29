import { X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { postInbox } from '../api/poll'
import { useUI } from './uiStore'

const KEBAB = /^[a-z0-9]+(-[a-z0-9]+)*$/

export function NewRequest() {
  const open = useUI(s => s.newReqOpen)
  const setOpen = useUI(s => s.setNewReq)
  const [title, setTitle] = useState('')
  const [text, setText] = useState('')
  const [sug, setSug] = useState('')
  const [att, setAtt] = useState('')
  const [errs, setErrs] = useState<Record<string, string>>({})
  const [done, setDone] = useState(false)
  useEffect(() => { if (!open) return; const f = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }; window.addEventListener('keydown', f); return () => window.removeEventListener('keydown', f) }, [open, setOpen])
  if (!open) return null
  const submit = async () => {
    const e: Record<string, string> = {}
    if (!title.trim()) e.title = 'Cần nhập tiêu đề.'
    if (title.trim().length > 120) e.title = 'Tiêu đề tối đa 120 ký tự.'
    if (!text.trim()) e.text = 'Cần mô tả yêu cầu.'
    if (sug.trim() && !KEBAB.test(sug.trim())) e.sug = 'Chỉ gồm chữ thường, số và dấu gạch ngang (ví dụ: bank-ocr).'
    const attachments = att.split('\n').map(s => s.trim()).filter(Boolean)
    if (attachments.length > 5) e.att = 'Tối đa 5 đường dẫn.'
    if (attachments.some(a => a.length > 300)) e.att = 'Mỗi đường dẫn tối đa 300 ký tự.'
    setErrs(e)
    if (Object.keys(e).length) return
    const r = await postInbox({ kind: 'new_request', title: title.trim(), text: text.trim(), feature_suggest: sug.trim() || null, attachments })
    if (!r.ok) { setErrs({ form: String(r.data.error ?? `Lỗi ${r.status}`) }); return }
    setDone(true)
    setTimeout(() => { setDone(false); setOpen(false); setTitle(''); setText(''); setSug(''); setAtt('') }, 1400)
  }
  return (
    <div className="nr-wrap" role="dialog" aria-modal="true" aria-label="Yêu cầu mới">
      <div className="nr">
        <button type="button" className="x" aria-label="Đóng" onClick={() => setOpen(false)}><X size={18} /></button>
        <h2>Yêu cầu mới</h2>
        <p className="note">Claude (Team Lead) sẽ tạo feature và giao cho BA làm bước 1. Tin nằm trong hộp thư, không tự chạy agent.</p>
        <label>Tiêu đề<input value={title} maxLength={130} onChange={e => setTitle(e.target.value)} />{errs.title && <i className="err">{errs.title}</i>}</label>
        <label>Mô tả<textarea rows={5} value={text} onChange={e => setText(e.target.value)} />{errs.text && <i className="err">{errs.text}</i>}</label>
        <label>Tên feature gợi ý (không bắt buộc)<input value={sug} placeholder="vd: bank-ocr" onChange={e => setSug(e.target.value)} />{errs.sug && <i className="err">{errs.sug}</i>}</label>
        <label>Tài liệu đính kèm (mỗi dòng một đường dẫn, tối đa 5)<textarea rows={2} value={att} onChange={e => setAtt(e.target.value)} />{errs.att && <i className="err">{errs.att}</i>}</label>
        {errs.form && <div className="err" role="alert">{errs.form}</div>}
        {done && <div className="note" role="status">Đã gửi vào hộp thư.</div>}
        <div className="row"><button type="button" className="ghost" onClick={() => setOpen(false)}>Hủy</button><button type="button" className="approve sm" onClick={() => void submit()}>Gửi yêu cầu</button></div>
      </div>
    </div>
  )
}
