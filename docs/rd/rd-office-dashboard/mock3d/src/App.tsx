import { AlertTriangle, CheckCircle2, Clock3, Coins, Hourglass, Plus, Stamp, Building2, Monitor, Moon, Sun, X } from 'lucide-react'
import { useEffect } from 'react'
import { Office, perf } from './scene/Office'
import { camApi } from './scene/CameraRig'
import { useOffice, type ThemePref, type ViewId } from './store'
import { StageOverlay } from './ui/StageOverlay'
import { NIGHT, S, SCENE, TEAM, VIEW_TAB, symOf } from './rd/mock'

declare global { interface Window { __rd?: { perf: typeof perf; view: (v: ViewId) => void } } }

const THEMES: { id: ThemePref; icon: typeof Sun; label: string }[] = [
  { id: 'light', icon: Sun, label: 'Giao diện sáng' },
  { id: 'system', icon: Monitor, label: 'Theo hệ thống' },
  { id: 'dark', icon: Moon, label: 'Giao diện tối' },
]

function TopBar() {
  const theme = useOffice(s => s.theme)
  const setTheme = useOffice(s => s.setTheme)
  return (
    <header className="topbar">
      <div className="brand">
        <span className="brand-mark"><Building2 size={20} /></span>
        <div><h1>Phòng R&amp;D</h1><p>8 vai làm lần lượt theo quy trình · Claude điều phối · hiển thị từ sự kiện thật, không tốn token</p></div>
      </div>
      <div className="fsel"><small>Feature</small><b>Tất cả đang chạy ({S.gates.length ? 2 : 2})</b><span>▾</span></div>
      <button type="button" className="newreq"><Plus size={15} />Yêu cầu mới</button>
      <div className="clock">
        <span className="sample">Dữ liệu mẫu</span>
        <span className="time">{NIGHT ? '21:00' : '22:14'}</span>
        <span className="phase"><b>Cập nhật 2 giây trước</b><small>2/2 feature song song</small></span>
      </div>
      <div className="theme" role="group" aria-label="Giao diện">
        {THEMES.map(t => (
          <button key={t.id} type="button" aria-pressed={theme === t.id} title={t.label} aria-label={t.label} onClick={() => setTheme(t.id)}><t.icon size={15} /></button>
        ))}
      </div>
    </header>
  )
}

function StatCards() {
  const g = S.gates.length
  const cards = [
    { label: 'Đang làm', token: 's-prog', icon: Clock3, value: SCENE === 'gate' ? 0 : 1, sub: SCENE === 'walk' ? 'Minh · ▲ bank-ocr' : SCENE === 'gate' ? 'không ai đang chạy' : 'Minh · ● agent-l' },
    { label: 'Chờ duyệt', token: 's-review', icon: Stamp, value: g, sub: g ? 'phòng PM · 2 chốt' : 'không có chốt chờ' },
    { label: 'Chờ người bận', token: 's-qa', icon: Hourglass, value: SCENE === 'gate' ? 0 : 1, sub: SCENE === 'walk' ? '● agent-l chờ Minh' : SCENE === 'gate' ? '—' : '▲ bank-ocr chờ Minh' },
    { label: 'Xong hôm nay', token: 's-done', icon: CheckCircle2, value: SCENE === 'gate' ? 2 : 5, sub: 'lượt chạy xong' },
    { label: 'Token hôm nay', token: 'accent', icon: Coins, value: '412k', sub: 'mới · cache đọc 1,2M' },
    { label: 'Cảnh báo', token: 's-blocked', icon: AlertTriangle, value: 0, sub: 'không có' },
  ]
  return (
    <div className="stats">
      {cards.map(c => (
        <div key={c.label} className="stat" style={{ ['--c' as string]: `var(--${c.token})` }}>
          <span className="stat-ic"><c.icon size={18} /></span>
          <span className="stat-txt"><span className="stat-label">{c.label}</span><span className="stat-val">{c.value}</span><span className="stat-sub">{c.sub}</span></span>
        </div>
      ))}
    </div>
  )
}

function Strip() {
  if (S.gates.length) return (
    <div className="rdstrip gate"><Stamp size={16} /> <b>{S.gates.length} chốt chờ bạn duyệt:</b>
      {S.gates.map(g => <span key={g.feature}>{symOf(g.feature)} {g.feature} – {g.label}</span>)}<button type="button">Mở khung duyệt</button></div>
  )
  return <div className="rdstrip">{S.strip.map(([f, s]) => <span key={f}><b>{symOf(f)} {f}:</b> {s}</span>)}</div>
}

function PersonCard() {
  const m = SCENE === 'gate' ? TEAM[1] : TEAM[2]
  const c = S.card
  const tab = VIEW_TAB
  return (
    <div className="pc">
      <div className="pc-head">
        <span className="av big" style={{ background: m.shirt }}>{m.name[0]}</span>
        <div className="who"><b>{m.name} · {m.title} <span className="edit">✎</span></b><span>{m.agent} · bàn số {m.role}</span></div>
        <span className="pill" style={{ ['--c' as string]: `var(--${SCENE === 'gate' ? 's-done' : 's-prog'})` }}>{c.status}</span>
      </div>
      <div className="seg"><button aria-pressed={tab === 'status'}>Trạng thái</button><button aria-pressed={tab === 'chat'}>Chat với {m.name}</button></div>
      {tab === 'status' ? <>
        <div className="doing">
          <div><span className="k">Đang làm:</span> <b>{c.doing === '—' ? 'không' : `${symOf(c.doing)} ${c.doing}`}</b> · {c.doingStep}</div>
          {c.queue.length > 0 && <div><span className="k">Hồ sơ đang chờ:</span> {c.queue.map(x => <b key={x}>{x}</b>)}</div>}
        </div>
        {c.runs.map((r, k) => (
          <div key={k} className={`runc${r.cur ? ' cur' : ''}`}>
            <div className="top"><b>{symOf(r.feature)} {r.feature} · {r.label}</b><span className="when">{r.when}</span></div>
            <dl className="kv">
              <div className="kv-row"><dt>Việc được giao</dt><dd>{r.desc}</dd></div>
              {r.tool && <div className="kv-row"><dt>Tool đang chạy</dt><dd><b>{r.tool}</b></dd></div>}
              {r.cur && <div className="kv-row"><dt>Tool đã dùng</dt><dd>Read 6 · Edit 3 · Bash 2 · Grep 1</dd></div>}
              <div className="kv-row"><dt>Token / model</dt><dd>{r.tok}</dd></div>
              {r.cur && <div className="kv-row"><dt>File đã đụng</dt><dd><code>{r.feature === 'agent-l' ? 'agent_l/reconcile.py' : 'bank_ocr/ocr_parser.py'}</code> <code>tests/…</code></dd></div>}
            </dl>
          </div>
        ))}
        <div className="files">File kết quả: <a>{SCENE === 'gate' ? '02_spec.md' : '03_dev.md'}</a></div>
        <div className="acts"><button type="button">↻ Làm lại vai này…</button><button type="button">■ Dừng</button></div>
        <div className="note">Claude (Team Lead) thực hiện; dashboard không tự chạy hay dừng agent.</div>
      </> : <>
        <div className="via">Tin đi qua Claude (Team Lead) · Claude chuyển cho {m.name} hoặc trả lời thay khi {m.name} đã xong</div>
        <div className="msgs">
          <div className="bub pm"><small>Bạn → Minh · 22:11</small>Nhớ giữ nguyên chữ ký hàm reconcile() nhé.</div>
          <div className="st">Đã trả lời</div>
          <div className="bub tl"><small>Minh (qua Claude) · 22:12</small>Đã ghi nhận: chỉ sửa thân hàm reconcile(), không đổi tham số. Test cũ vẫn chạy.</div>
          <div className="bub pm"><small>Bạn → Minh · 22:14</small>Xong vòng 2 thì báo mình xem luôn.</div>
          <div className="st"><b>Claude đã nhận</b> · 22:14</div>
        </div>
        <div className="composer"><div className="ta">Nhắn cho Minh… (Enter gửi, Shift+Enter xuống dòng)</div><div className="row"><span className="note">Gắn: ● agent-l · rd-3-dev</span><button type="button">Gửi</button></div></div>
      </>}
    </div>
  )
}

function Timeline() {
  const t0 = 21 * 60, t1 = 22 * 60 + 20
  const X = (m: number) => `${((m - t0) / (t1 - t0)) * 100}%`
  const W = (a: number, b: number) => `${((b - a) / (t1 - t0)) * 100}%`
  type Bar = [number, number, string, string, boolean?]
  const A = 'agent-l', B = 'bank-ocr'
  const bars: Record<number, Bar[]> = {
    1: [[0, 8, A, 'agent-l'], [20, 29, B, 'bank-ocr']],
    2: [[9, 26, A, 'agent-l'], [31, 46, B, 'bank-ocr']],
    3: SCENE === 'gate' ? [] : [[28, 45, A, 'agent-l L1'], SCENE === 'overview' ? [70, 74, A, 'L2', true] : [68, 74, B, 'bank-ocr', true]],
    5: SCENE === 'gate' ? [] : [[50, 58, A, 'agent-l FAIL']],
  }
  const order = [1, 2, 3, 4, 5, 6, 7, 8]
  return (
    <div className="panel tlp">
      <h2>Dòng thời gian · tất cả feature <span className="lg">● agent-l · ▲ bank-ocr (sọc)</span></h2>
      <div className="tlw">
        {order.map(r => { const m = TEAM.find(x => x.role === r)!
          return (
            <div className="tlr" key={r}>
              <span className="tln"><span className="av sm" style={{ background: m.shirt }}>{m.name[0]}</span>{r} · {m.name} <small>{m.title}</small></span>
              <div className="tlb">
                {r === 4 && <em>bỏ qua</em>}
                {(bars[r] ?? []).map(([a, b, f, l, run], i) => <span key={i} className={`seg${run ? ' run' : ''}${f === B ? ' f2' : ''}`} style={{ left: X(t0 + a), width: W(t0 + a, t0 + b) }}>{l}</span>)}
              </div>
            </div>)
        })}
        <div className="tlr axis"><span className="tln" /><div className="tlb">{[0, 10, 20, 30, 40, 50, 60, 70].map(m => <span key={m} style={{ left: X(t0 + m) }}>{`${21 + Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}`}</span>)}<i className="now" style={{ left: X(t0 + 74) }} /></div></div>
      </div>
    </div>
  )
}

function GateModal() {
  return (
    <div className="gm-wrap">
      <div className="gm">
        <div className="gm-doc">
          <div className="gm-tabs"><button aria-pressed>● agent-l – Duyệt thiết kế</button><button>▲ bank-ocr – Duyệt requirement</button><span className="sp" /><span className="file">02_spec.md · diagrams/flow.png · 01_requirement.md</span></div>
          <div className="md">
            <h1>SPEC – agent-l</h1>
            <div className="meta">Phiên bản v1 · 2026-11-30 · Nguồn: 01_requirement.md (đã duyệt)</div>
            <h2>1. Mục tiêu &amp; phạm vi</h2>
            <p>Đối chiếu số dư tiền gửi giữa <code>trial_balance</code> và xác nhận ngân hàng; luật Python xác định, AI chỉ là tầng dự phòng cuối.</p>
            <h2>5. Mapping Business Rule</h2>
            <table><tbody>
              <tr><th>BR</th><th>Mô tả</th><th>Xử lý ở</th><th>Loại</th></tr>
              <tr><td>BR-01</td><td>Chuẩn hóa tên ngân hàng (toàn/bán độ rộng)</td><td><code>normalize.py</code></td><td>Luật</td></tr>
              <tr><td>BR-02</td><td>So khớp số tiền, cho phép số âm</td><td><code>reconcile.py</code></td><td>Luật</td></tr>
              <tr><td>BR-03</td><td>Tên chi nhánh không khớp</td><td><code>fuzzy.py</code> ngưỡng 0.92</td><td>Fuzzy</td></tr>
            </tbody></table>
            <h2>9. Danh sách task</h2>
            <ul><li><b>T-01</b> Dev – <code>normalize.py</code>: bảng chuẩn hóa, test 20 case</li><li><b>T-02</b> Dev – <code>reconcile.py</code>: khóa nhóm, ghi lý do loại dòng</li></ul>
          </div>
        </div>
        <div className="gm-side">
          <button type="button" className="x" aria-label="Đóng"><X size={18} /></button>
          <div className="note">● agent-l · chốt 2/3 · Khánh đã nộp</div>
          <h2>Duyệt thiết kế</h2>
          <div className="sum"><b>Tóm tắt của Claude</b><br />Khánh xong 02_spec.md: 7 task cho Dev, bước 4 AI/OCR bỏ qua, 12 golden test. Cần bạn quyết: ngưỡng fuzzy 0.92 cho tên chi nhánh.</div>
          <label className="note">Góp ý (bắt buộc khi "Gửi góp ý", tùy chọn khi duyệt)</label>
          <textarea defaultValue="Ngưỡng 0.92 ok. Thêm case chi nhánh viết tắt." />
          <button type="button" className="approve"><span className="ck">✓</span>Duyệt</button>
          <button type="button" className="ghost">Gửi góp ý (chưa duyệt)</button>
          <div className="note">Bấm Duyệt sẽ hỏi xác nhận lần 2. Dashboard chỉ gửi tin vào hộp thư; STATUS do Claude cập nhật.</div>
        </div>
      </div>
    </div>
  )
}

export default function App() {
  const setTheme = useOffice(s => s.setTheme)
  const setView = useOffice(s => s.setView)
  useEffect(() => {
    setTheme(NIGHT ? 'dark' : 'light')
    if (SCENE === 'walk') setView('team')
    if (SCENE === 'gate') setView('meeting')
    window.__rd = { perf, view: v => setView(v) }
  }, [setTheme, setView])
  const theme = useOffice(s => s.theme)
  useEffect(() => { const r = document.documentElement; if (theme === 'system') delete r.dataset.theme; else r.dataset.theme = theme }, [theme])
  void camApi
  return (
    <div className="app">
      <TopBar />
      <StatCards />
      <Strip />
      <div className="rdmain">
        <section className="stage">
          <Office active />
          <StageOverlay />
        </section>
        <aside className="panel side">
          <div className="sidetabs"><button aria-pressed>Thẻ người</button><button>Nhật ký</button><button>Chat với Claude</button></div>
          <PersonCard />
        </aside>
      </div>
      <Timeline />
      {SCENE === 'gate' && <GateModal />}
    </div>
  )
}
