/**
 * Dữ liệu giả cho mock Phòng R&D (CR-14: cảnh team-office, chỉ đổi phòng).
 * Bản thật: lấy từ /api/state (board) – mục 7.5 của spec.
 */
import type { PersonConfig } from '../sim/types'

export const q = new URLSearchParams(location.search)
export const SCENE = (q.get('scene') ?? 'overview') as 'overview' | 'walk' | 'gate'
export const NIGHT = q.get('theme') === 'night'
export const VIEW_TAB = (q.get('view') ?? 'status') as 'status' | 'chat'

/** Thứ tự chỗ ngồi = chỉ số người (cụm bàn team-office có 10 ghế: 0..4 dãy sau, 5..9 dãy trước). */
export type Member = Omit<PersonConfig, 'role'> & { role: number; title: string; agent: string }
const P = (id: string, name: string, role: number, title: string, agent: string, shirt: string, longHair: boolean, skin = '#F0C8A2', hair = '#2A211C', pants = '#2F3A4F'): Member =>
  ({ id, name, role, title, agent, shirt, pants, skin, hair, longHair })
export const TEAM: Member[] = [
  P('linh', 'Linh', 1, 'BA', 'rd-1-brse-ba', '#3D5A8A', true, '#E2AD84', '#3A2A20'),
  P('khanh', 'Khánh', 2, 'Architect', 'rd-2-architect', '#7B5A8C', false),
  P('minh', 'Minh', 3, 'Dev', 'rd-3-dev', '#D9694B', false),
  P('hai', 'Hải', 4, 'AI/OCR', 'rd-4-ai-ocr', '#5E9E7C', false, '#C98C62', '#1E1A18', '#5B4A3A'),
  P('phuong', 'Phương', 5, 'Reviewer', 'rd-5-reviewer', '#B5566F', true, '#E2AD84'),
  P('claude', 'Claude', 0, 'Team Lead', 'lead', '#0E7A6C', false, '#F0C8A2', '#5A3B28'),
  P('trong', '', -1, '', '', '#999999', false), // ghế trống cạnh Claude
  P('quan', 'Quân', 8, 'DevOps', 'rd-8-devops', '#2F6E8F', false, '#C98C62'),
  P('an', 'An', 7, 'Writer', 'rd-7-writer', '#4F7F5E', false),
  P('thao', 'Thảo', 6, 'QC', 'rd-6-qc', '#C99A3E', true, '#F0C8A2', '#5A3B28', '#2E4A5C'),
]
export const idxOfRole = (role: number) => TEAM.findIndex(m => m.role === role)
/** CR-14: 8 bàn trải trên 4 cụm bàn sẵn có của team-office theo chữ U (dãy sau 1→4, dãy giữa 5→8), Claude ở bàn riêng giữa phòng. */
export const RD_SEATS: { x: number; z: number; face: number }[] = [
  { x: 3.1, z: 1.1, face: 1 }, { x: 5.7, z: 1.1, face: 1 }, { x: 11.9, z: 1.1, face: 1 }, { x: 14.5, z: 1.1, face: 1 },
  { x: 14.5, z: 6.5, face: 1 }, { x: 8.85, z: 4.35, face: 1 }, { x: 0, z: 0, face: 1 },
  { x: 3.1, z: 6.5, face: 1 }, { x: 5.7, z: 6.5, face: 1 }, { x: 11.9, z: 6.5, face: 1 },
]
export const LEAD_DESK = { x: 8.85, z: 5.1 }
export const LEAD_IDX = 5

/** Ký hiệu feature (CR-13) – không dùng màu. */
export const FEATS = [{ name: 'agent-l', sym: '●' }, { name: 'bank-ocr', sym: '▲' }]
export const symOf = (f: string) => FEATS.find(x => x.name === f)?.sym ?? '◆'

export type Status = 'idle' | 'running' | 'done' | 'skipped' | 'stale' | 'perm'
export type Pose = 'type' | 'sit' | 'stand' | 'walk' | 'beanbag'
/** Chỗ rảnh trong khu thư giãn: 3 sofa, 3 ghế lười, 2 người đánh bóng bàn. */
export const IDLE_SPOTS: { x: number; z: number; heading: number; pose: Pose }[] = [
  { x: 1.6, z: 13.95, heading: 0, pose: 'sit' }, { x: 2.8, z: 13.95, heading: 0, pose: 'sit' }, { x: 4.0, z: 13.95, heading: 0, pose: 'sit' },
  { x: 6.4, z: 17.75, heading: Math.PI * 0.85, pose: 'beanbag' }, { x: 7.9, z: 17.95, heading: Math.PI, pose: 'beanbag' }, { x: 9.1, z: 17.45, heading: -Math.PI * 0.8, pose: 'beanbag' },
  { x: 5.55, z: 15.76, heading: Math.PI / 2, pose: 'stand' }, { x: 9.2, z: 15.76, heading: -Math.PI / 2, pose: 'stand' },
]

export interface PersonMock {
  at: 'seat' | 'idle' | 'free'
  idle?: number
  pose?: Pose
  free?: { x: number; z: number; heading: number }
  status: Status
  carry?: string
  bubble?: string
  verdict?: 'FAIL' | 'PASS'
  runs?: number
}
export interface FolderMock { feature: string; at: 'desk' | 'pm' | 'lead'; role?: number; waiting?: boolean; slot?: number }
export interface SceneMock {
  t: number
  people: Record<string, PersonMock>
  folders: FolderMock[]
  gates: { feature: string; label: string }[]
  strip: [string, string][]
  card: { doing: string; doingStep: string; queue: string[]; runs: { label: string; feature: string; when: string; desc: string; tok: string; cur?: boolean; tool?: string }[]; status: string }
}

const idle = (i: number, extra: Partial<PersonMock> = {}): PersonMock => ({ at: 'idle', idle: i, status: 'idle', ...extra })
const T = NIGHT ? 1260 : 630

export const SCENES: Record<typeof SCENE, SceneMock> = {
  overview: {
    t: T,
    people: {
      linh: idle(0, { status: 'done' }), khanh: idle(1, { status: 'done', runs: 2 }), hai: idle(2, { status: 'skipped' }),
      phuong: idle(3, { status: 'done', verdict: 'FAIL' }), thao: idle(4), an: idle(6), quan: idle(7),
      minh: { at: 'seat', status: 'running', runs: 2, bubble: '● agent-l · Sửa reconcile.py · 04:12' },
      claude: { at: 'seat', status: 'running', pose: 'type' },
    },
    folders: [{ feature: 'agent-l', at: 'desk', role: 3 }, { feature: 'bank-ocr', at: 'desk', role: 3, waiting: true }],
    gates: [],
    strip: [['agent-l', '3 – Dev vòng 2 (Minh đang làm)'], ['bank-ocr', '3 – Dev, xếp hàng chờ Minh']],
    card: {
      status: 'Đang làm · 04:12', doing: 'agent-l', doingStep: 'bước 3 – Dev (vòng 2)', queue: ['▲ bank-ocr · bước 3 – Dev · chờ từ 22:12 (Khánh nộp)'],
      runs: [
        { label: 'Lượt 2 – vòng sửa lỗi', feature: 'agent-l', when: '22:10:02 → đang chạy', desc: 'Sửa 3 lỗi theo review vòng 1 (05_review.md)', tok: 'mới 61k · cache 120k · sonnet', cur: true, tool: 'Sửa reconcile.py · 12 giây' },
        { label: 'Lượt 1', feature: 'agent-l', when: '21:40 → 21:58 · 18 phút · xong', desc: 'Code theo 02_spec.md (T-01…T-07)', tok: 'mới 88k · cache 310k · sonnet' },
      ],
    },
  },
  walk: {
    t: T,
    people: {
      linh: idle(0, { status: 'done' }), khanh: idle(1, { status: 'done', runs: 2 }), hai: idle(2, { status: 'skipped' }),
      thao: idle(4), an: idle(6), quan: idle(7),
      minh: { at: 'seat', status: 'running', bubble: '▲ bank-ocr · Viết ocr_parser.py' },
      phuong: { at: 'free', status: 'done', verdict: 'FAIL', pose: 'walk', carry: 'agent-l', free: { x: 13.5, z: 4.6, heading: -Math.PI * 0.62 }, bubble: 'FAIL → mang về bàn Minh' },
      claude: { at: 'seat', status: 'running', pose: 'type' },
    },
    folders: [{ feature: 'bank-ocr', at: 'desk', role: 3 }],
    gates: [],
    strip: [['agent-l', '5 – Review xong (FAIL) → về Dev, sẽ chờ Minh'], ['bank-ocr', '3 – Dev (Minh đang làm)']],
    card: {
      status: 'Đang làm · 02:40', doing: 'bank-ocr', doingStep: 'bước 3 – Dev (lượt 1)', queue: ['● agent-l · bước 3 – Dev vòng 2 · Phương đang mang tới (Review FAIL)'],
      runs: [
        { label: 'Lượt 1', feature: 'bank-ocr', when: '22:11:30 → đang chạy', desc: 'Code theo 02_spec.md của bank-ocr (T-01…T-05)', tok: 'mới 24k · cache 51k · sonnet', cur: true, tool: 'Viết ocr_parser.py · 8 giây' },
        { label: 'Lượt 1', feature: 'agent-l', when: '21:40 → 21:58 · 18 phút · xong', desc: 'Code theo 02_spec.md (T-01…T-07)', tok: 'mới 88k · cache 310k · sonnet' },
      ],
    },
  },
  gate: {
    t: T,
    people: {
      linh: idle(0, { status: 'done' }), minh: idle(1), hai: idle(2), phuong: idle(3), thao: idle(4), an: idle(6), quan: idle(7),
      khanh: { at: 'free', status: 'done', pose: 'stand', free: { x: 27.7, z: 2.45, heading: -Math.PI / 2 }, bubble: 'Đã nộp 02_spec.md (● agent-l)' },
      claude: { at: 'seat', status: 'running', pose: 'type' },
    },
    folders: [{ feature: 'agent-l', at: 'pm', slot: 0 }, { feature: 'bank-ocr', at: 'pm', slot: 1 }],
    gates: [{ feature: 'agent-l', label: 'Duyệt thiết kế' }, { feature: 'bank-ocr', label: 'Duyệt requirement' }],
    strip: [],
    card: {
      status: 'Xong · 17 phút', doing: '—', doingStep: 'đang rảnh', queue: [],
      runs: [{ label: 'Lượt 1', feature: 'agent-l', when: '21:15 → 21:32 · 17 phút · xong', desc: 'Thiết kế agent-l, viết 02_spec.md', tok: 'mới 58k · cache 140k · opus' }],
    },
  },
}
export const S = SCENES[SCENE]
