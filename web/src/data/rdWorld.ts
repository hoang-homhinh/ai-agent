/**
 * CR-14: "thế giới" của cảnh team-office dựng từ /api/state.board (thay mô phỏng lịch ngày).
 * Giữ đúng các trường scene/* đọc: t, team, people[] (pos, heading, place, dest, path, act, bikeOn),
 * isPresent(), wf.stageOf(), stats(). Thêm pose, status, carry, bubble.
 * Vị trí do `apply(state)` + director quyết định; `tick(dt)` chỉ đi dọc đường đã tính (2.2 m/s).
 */
import type { Board, State } from '../api/types'
import { direct, targetPlace, type Task } from '../anim/director'
import { placePos, routeFrom, WALK_SPEED } from '../anim/route'
import { TEAM, type Member, type Pose } from '../rd/team'
import type { Activity, DisplayStage, PersonConfig, PlaceKey, Vec2 } from '../sim/types'

export type Status = 'idle' | 'running' | 'done' | 'skipped' | 'stale' | 'perm'

export interface RdPerson {
  idx: number
  role: number
  cfg: PersonConfig
  pos: Vec2
  heading: number
  place: PlaceKey
  dest: PlaceKey
  path: Vec2[]
  act: Activity
  bikeOn: boolean
  leaving: boolean
  present: boolean
  pose: Pose
  status: Status
  carry?: string
  bubble?: string
  verdict?: string | null
  /** nội bộ */
  at: string
  queue: Task[]
  cur: Task | null
}

const STAGE: Record<Status, DisplayStage> = { running: 'doing', perm: 'qa', stale: 'blocked', done: 'done', skipped: 'testidle', idle: 'testidle' }
const PLACE_KEY = (p: string): PlaceKey => p.startsWith('desk') || p === 'leadSeat' || p === 'lead' ? 'seat' : p === 'pm' ? 'meet' : 'sofa'

function mapStatus(s: string): Status {
  switch (s) {
    case 'running': case 'working': return 'running'
    case 'waiting_perm': return 'perm'
    case 'stale': return 'stale'
    case 'done': return 'done'
    case 'skipped': return 'skipped'
    default: return 'idle'
  }
}

export const reducedMotion = () => typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches

export class RdWorld {
  t = 630
  /** ép giờ trong ngày (nút giao diện sáng/tối); null = giờ thật */
  forceT: number | null = null
  day = 1
  readonly team: PersonConfig[] = TEAM as unknown as PersonConfig[]
  people: RdPerson[]
  board: Board | null = null
  /** số hoạt ảnh đang chạy (QC đọc qua window.__rd.anim.active) */
  anim = { active: 0 }
  wf = { stageOf: (i: number): DisplayStage => STAGE[this.people[i].status] }

  constructor() {
    this.people = TEAM.map((m: Member, idx) => {
      const present = m.role >= 0
      const at = m.role === 0 ? 'leadSeat' : m.role > 0 ? `idle-${m.role}` : ''
      const pp = present ? placePos(at) : { x: 0, z: 0, heading: 0, pose: 'stand' as const }
      return {
        idx, role: m.role, cfg: m as unknown as PersonConfig, pos: { x: pp.x, z: pp.z }, heading: pp.heading,
        place: present ? PLACE_KEY(at) : 'home', dest: present ? PLACE_KEY(at) : 'home', path: [], act: 'standup',
        bikeOn: false, leaving: false, present, pose: pp.pose, status: 'idle', at, queue: [], cur: null,
      } as RdPerson
    })
  }

  isPresent(p: RdPerson) { return p.present }
  stats() { return { present: this.people.filter(p => p.present).length, pipelineBusy: false, ciFailRecent: false } }
  /** hồ sơ đang được ai đó cầm đi (không vẽ hồ sơ tĩnh) */
  carrying(): Set<string> {
    const s = new Set<string>()
    for (const p of this.people) if (p.carry && (p.path.length || p.cur)) s.add(p.carry)
    return s
  }

  private place(p: RdPerson, at: string) {
    const pp = placePos(at)
    p.at = at
    p.pos = { x: pp.x, z: pp.z }
    p.path = []
    p.carry = undefined
    p.place = PLACE_KEY(at)
    p.dest = p.place
    this.settle(p)
  }

  /** tư thế khi đã tới chỗ */
  private settle(p: RdPerson) {
    const pp = placePos(p.at)
    p.heading = pp.heading
    const working = p.status === 'running' || p.status === 'perm'
    if (p.at.startsWith('desk') || p.at === 'leadSeat') { p.pose = working ? 'type' : 'sit'; p.act = working ? 'work' : 'standup' }
    else { p.pose = pp.pose === 'type' ? 'sit' : pp.pose; p.act = 'standup' }
  }

  apply(state: State, opts: { snap?: boolean } = {}) {
    const board = state.board
    const prev = this.board
    const snap = !!opts.snap || !prev || reducedMotion()
    // tên hiển thị (CR-08)
    for (const m of TEAM) {
      const key = m.role === 0 ? 'lead' : m.agent
      const nm = state.team?.[key]?.name
      if (nm && m.role >= 0) m.name = nm
    }
    for (const p of this.people) {
      if (p.role < 0) continue
      const bp = board.people.find(x => x.role === p.role)
      p.status = bp ? mapStatus(bp.status) : 'idle'
      p.verdict = bp?.last_done?.verdict ?? null
      const f = bp?.doing
      const sym = board.features.find(x => x.feature === f?.feature)?.sym ?? ''
      p.bubble = f && p.role > 0 ? `${sym} ${f.feature ?? ''} · ${f.tool?.text ?? 'đang làm'}`.trim() : undefined
    }
    const tasks = snap ? [] : direct(prev, board)
    this.board = board
    if (snap) {
      for (const p of this.people) {
        if (p.role < 0) continue
        p.queue = []; p.cur = null
        const bp = board.people.find(x => x.role === p.role)
        this.place(p, bp ? targetPlace(bp) : p.at)
      }
    } else {
      for (const t of tasks) this.people.find(p => p.role === t.who)?.queue.push(t)
      for (const p of this.people) {
        if (p.role < 0) continue
        const bp = board.people.find(x => x.role === p.role)
        if (!bp) continue
        const target = targetPlace(bp)
        const last = p.queue.length ? p.queue[p.queue.length - 1].to : (p.cur ? p.cur.to : p.at)
        if (last !== target) p.queue.push({ who: p.role, from: last, to: target })
        p.dest = PLACE_KEY(target)
        if (!p.cur && !p.path.length) this.settle(p)
      }
    }
    this.anim.active = this.people.filter(p => p.cur || p.queue.length).length
  }

  tick(dt: number) {
    const d = new Date()
    this.t = this.forceT ?? d.getHours() * 60 + d.getMinutes()
    for (const p of this.people) {
      if (p.role < 0) continue
      if (!p.cur && p.queue.length) {
        p.cur = p.queue.shift()!
        p.carry = p.cur.carry
        p.path = routeFrom(p.pos, p.cur.to).slice(1)
        p.pose = 'walk'
        p.act = 'standup'
        p.place = PLACE_KEY(p.cur.to)
        if (!p.path.length) this.arrive(p)
      }
      if (p.cur && p.path.length) {
        let left = WALK_SPEED * dt
        while (left > 0 && p.path.length) {
          const nx = p.path[0]
          const dx = nx.x - p.pos.x, dz = nx.z - p.pos.z
          const dist = Math.hypot(dx, dz)
          if (dist > 1e-4) p.heading = Math.atan2(dx, dz)
          if (dist <= left) { p.pos = { x: nx.x, z: nx.z }; p.path.shift(); left -= dist }
          else { p.pos = { x: p.pos.x + (dx / dist) * left, z: p.pos.z + (dz / dist) * left }; left = 0 }
        }
        if (!p.path.length) this.arrive(p)
      }
    }
    this.anim.active = this.people.filter(p => p.cur || p.queue.length).length
  }

  private arrive(p: RdPerson) {
    p.at = p.cur!.to
    p.cur = null
    p.carry = undefined
    p.path = []
    p.place = PLACE_KEY(p.at)
    this.settle(p)
  }
}

export const source = {
  kind: 'live' as const,
  world: new RdWorld(),
  tick(dt?: number) { this.world.tick(dt ?? 0.016) },
}
