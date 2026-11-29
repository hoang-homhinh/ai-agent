/** Dữ liệu giả cho ?mock=overview|walk|gate (QC chụp ảnh, giống mock3d). Cùng khuôn với /api/state. */
import type { Board, BoardFeature, ChatMsg, LogEntry, Person, PersonStatus, Run, State, TimelineRun } from '../api/types'

export type MockScene = 'overview' | 'walk' | 'gate' | 'perm'
const NOW = () => Math.floor(Date.now() / 1000)
const TEAM: Record<string, { name: string }> = {
  'rd-1-brse-ba': { name: 'Linh' }, 'rd-2-architect': { name: 'Khánh' }, 'rd-3-dev': { name: 'Minh' }, 'rd-4-ai-ocr': { name: 'Hải' },
  'rd-5-reviewer': { name: 'Phương' }, 'rd-6-qc': { name: 'Thảo' }, 'rd-7-writer': { name: 'An' }, 'rd-8-devops': { name: 'Quân' },
  lead: { name: 'Claude' }, pm: { name: 'PM' },
}
const AT = ['', 'rd-1-brse-ba', 'rd-2-architect', 'rd-3-dev', 'rd-4-ai-ocr', 'rd-5-reviewer', 'rd-6-qc', 'rd-7-writer', 'rd-8-devops']
const A = { n: 'agent-l', s: '●' }
const GA = { n: 'rd-office-dashboard', s: '●' }, B = { n: 'bank-ocr', s: '▲' }

function run(role: number, f: { n: string; s: string }, round: number, startAgo: number, endAgo: number | null, over: Partial<Run> = {}): Run {
  const now = NOW()
  return {
    run_id: `m${role}${f.n}${round}#1`, agent_id: `m${role}${round}`, session: 's1', role, feature: f.n, sym: f.s, round,
    desc: `Bước ${role}: ${f.n}`, start: now - startAgo, end: endAgo === null ? null : now - endAgo, start_inferred: false,
    end_source: endAgo === null ? null : 'stop', status: endAgo === null ? 'running' : 'done',
    duration_s: startAgo - (endAgo ?? 0), last_event_ts: now - (endAgo ?? 2), tools: 11, tool_counts: { Read: 6, Edit: 3, Bash: 2 },
    files: ['agent_l/reconcile.py', 'tests/test_reconcile.py'], current_tool: null, activity: 'Đọc spec', waiting_perm: null,
    tokens: { new: 61000, cache_read: 120000, model: 'claude-sonnet-5-5', models: ['claude-sonnet-5-5'], messages: 14 }, ...over,
  }
}

function person(role: number, status: PersonStatus, runs: Run[] = [], over: Partial<Person> = {}): Person {
  return { role, agent_type: role ? AT[role] : 'lead', status, doing: null, queue: [], last_done: null, runs, ...over }
}
const feat = (f: { n: string; s: string }, at: string, over: Partial<BoardFeature> = {}): BoardFeature => ({
  feature: f.n, sym: f.s, root: 'D:\\mock', branch: 'feature/' + f.n, current: '', state: 'idle', need_role: null,
  folder: { at, waiting: false, since: null }, complete: false, running_runs: [], gate: null, ...over,
})

function log(): LogEntry[] {
  const now = NOW()
  const L = (ago: number, who: string, role: number | null, kind: LogEntry['kind'], text: string, f = A): LogEntry =>
    ({ ts: now - ago, who, role, kind, text, detail: null, feature: f.n, sym: f.s })
  return [
    L(900, 'rd-2-architect', 2, 'start', 'Bắt đầu làm việc'), L(870, 'rd-2-architect', 2, 'tool', 'Đọc 01_requirement.md'),
    L(640, 'rd-2-architect', 2, 'tool', 'Viết 02_spec.md'), L(600, 'rd-2-architect', 2, 'stop', 'Hoàn thành, bàn giao'),
    L(590, 'pm', null, 'pm', 'Duyệt thiết kế, tiếp tục Dev nhé'), L(560, 'lead', 0, 'reply', 'Đã nhận. Giao Minh làm bước 3.'),
    L(300, 'rd-3-dev', 3, 'start', 'Bắt đầu làm việc'), L(240, 'rd-3-dev', 3, 'tool', 'Sửa reconcile.py'),
    L(30, 'rd-3-dev', 3, 'tool', 'Chạy test', B),
  ]
}

function timeline(extra: TimelineRun[] = []): TimelineRun[] {
  const now = NOW()
  const t = (role: number, f: { n: string; s: string }, a: number, b: number | null, status: TimelineRun['status'] = 'done', round = 1, verdict: string | null = null): TimelineRun =>
    ({ run_id: `t${role}${f.n}${a}`, role, feature: f.n, sym: f.s, round, start: now - a, end: b === null ? null : now - b, status, verdict })
  return [t(1, A, 7000, 6500), t(2, A, 6400, 5400), t(1, B, 4800, 4300), t(2, B, 4200, 3300), t(3, A, 3000, 1900), t(5, A, 1800, 1300, 'done', 1, 'FAIL'), ...extra]
}

function chat(): ChatMsg[] {
  const now = NOW()
  return [
    { id: 'm1', ts: now - 400, kind: 'chat', feature: A.n, role: null, gate: null, title: null, text: 'Nhớ giữ nguyên chữ ký hàm reconcile() nhé.', status: 'replied', received_ts: now - 395, reply: { ts: now - 380, text: 'Đã ghi nhận: chỉ sửa thân hàm, không đổi tham số.', truncated: false } },
    { id: 'm2', ts: now - 60, kind: 'chat', feature: A.n, role: 'rd-3-dev', gate: null, title: null, text: 'Xong vòng 2 thì báo mình xem luôn.', status: 'received', received_ts: now - 55, reply: null },
  ]
}

export function mockState(scene: MockScene, stage: 0 | 1 = 1): State {
  const now = NOW()
  let people: Person[]
  let features: BoardFeature[]
  let gates: Board['gates'] = []
  let warnings: Board['warnings'] = []
  const dev = run(3, A, 2, 250, null, { current_tool: { name: 'Edit', text: 'Sửa reconcile.py', since: now - 12 }, activity: 'Sửa reconcile.py' })
  const done = (r: number, f = A, verdict: string | null = null) => person(r, 'done', [run(r, f, 1, 3000, 2000)], { last_done: { feature: f.n, end: now - 2000, verdict } })
  const doing = (f: { n: string; s: string }, r: Run) => ({ feature: f.n, run_id: r.run_id, tool: r.current_tool, since: r.start })
  if (scene === 'gate') {
    people = [person(0, 'working'), done(1, B), done(2, GA), person(3, 'idle'), person(4, 'idle'), person(5, 'idle'), person(6, 'idle'), person(7, 'idle'), person(8, 'idle')]
    features = [feat(GA, 'pm', { state: 'gate', need_role: 'gate', gate: 2, current: '⛔ chờ user duyệt thiết kế' }), feat(B, 'pm', { state: 'gate', need_role: 'gate', gate: 1, current: '⛔ chờ user duyệt requirement' })]
    gates = [
      { feature: GA.n, sym: GA.s, index: 2, label: 'Duyệt thiết kế', files: [{ name: '02_spec.md', url: '/api/doc?feature=rd-office-dashboard&path=02_spec.md' }, { name: '01_requirement.md', url: '/api/doc?feature=rd-office-dashboard&path=01_requirement.md' }], summary: 'Khánh xong 02_spec.md: 7 task cho Dev, bước 4 AI/OCR bỏ qua, 12 golden test. Cần bạn quyết: ngưỡng fuzzy 0.92 cho tên chi nhánh.', summary_ts: now - 100, pending_approve_id: null },
      { feature: B.n, sym: B.s, index: 1, label: 'Duyệt requirement', files: [{ name: '01_requirement.md', url: '/api/doc?feature=bank-ocr&path=01_requirement.md' }], summary: 'Linh xong phân tích yêu cầu bank-ocr.', summary_ts: now - 300, pending_approve_id: null },
    ]
  } else if (scene === 'walk') {
    const rev = (s: PersonStatus) => person(5, s, [run(5, A, 1, 600, s === 'running' ? null : 5, { current_tool: s === 'running' ? { name: 'Read', text: 'Đọc reconcile.py', since: now - 5 } : null })])
    const minhB = run(3, B, 1, 150, null, { current_tool: { name: 'Write', text: 'Viết ocr_parser.py', since: now - 8 } })
    if (stage === 0) {
      people = [person(0, 'working'), done(1), done(2), person(3, 'idle'), person(4, 'skipped'), rev('running'), person(6, 'idle'), person(7, 'idle'), person(8, 'idle')]
      features = [feat(A, 'desk-5', { state: 'running', need_role: 5 }), feat(B, 'lead', { state: 'ready', need_role: 3 })]
    } else {
      people = [person(0, 'working'), done(1), done(2), person(3, 'running', [minhB], { doing: doing(B, minhB), queue: [{ feature: A.n, since: now, from_role: 5 }] }), person(4, 'skipped'), rev('done'), person(6, 'idle'), person(7, 'idle'), person(8, 'idle')]
      features = [feat(A, 'desk-3', { state: 'queued', need_role: 3, folder: { at: 'desk-3', waiting: true, since: now } }), feat(B, 'desk-3', { state: 'running', need_role: 3 })]
    }
  } else {
    people = [person(0, 'working'), done(1), done(2), person(3, 'running', [dev], { doing: doing(A, dev), queue: [{ feature: B.n, since: now - 120, from_role: 2 }] }), person(4, 'skipped'), person(5, 'done', [run(5, A, 1, 3000, 1900)], { last_done: { feature: A.n, end: now - 1900, verdict: 'FAIL' } }), person(6, 'idle'), person(7, 'idle'), person(8, 'idle')]
    features = [feat(A, 'desk-3', { state: 'running', need_role: 3, current: '3 – Dev vòng 2' }), feat(B, 'desk-3', { state: 'queued', need_role: 3, current: '3 – Dev, chờ Minh', folder: { at: 'desk-3', waiting: true, since: now - 120 } })]
    if (scene === 'perm') {
      people[3] = person(3, 'waiting_perm', [{ ...dev, status: 'waiting_perm', waiting_perm: { tool_name: 'Bash', message: 'Cần quyền chạy Bash', ts: now - 20 } }], { doing: doing(A, dev) })
    }
  }
  const board: Board = { mode: 'all', features, people, gates, timeline: timeline(), warnings, attention: gates.length ? ['gate'] : [] }
  return {
    v: 1, now, server: { log: 'mock', events_total: 120, bad_lines: 0, rotations: 0, roots: [] },
    features: [{ name: A.n, root: '', last_activity: now, current: '' }, { name: B.n, root: '', last_activity: now, current: '' }],
    sessions: [{ id: 's1', short: 's1', cwd: null, last_ts: now, features: [A.n, B.n] }],
    selected: { feature: A.n, session: null, mode: 'all' }, rooms: null, gate_box: null,
    lead: { session: 's1', state: 'working', activity: 'Giao việc', since: now - 10, waiting_perm: null },
    attention: board.attention, warnings, log: log(), team: TEAM, unassigned_runs: 0,
    chat: { watcher_alive: true, watcher_seen: now, messages: chat() }, board,
  }
}
