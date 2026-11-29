import { describe, expect, it } from 'vitest'
import type { Board, BoardFeature, Person, PersonStatus } from '../api/types'
import { direct, targetPlace } from './director'
import { pathLength, placePos, route } from './route'

const person = (role: number, status: PersonStatus): Person => ({ role, agent_type: 'x', status, doing: null, queue: [], last_done: null, runs: [] })
const feat = (feature: string, at: string, over: Partial<BoardFeature> = {}): BoardFeature => ({
  feature, sym: '●', root: '', branch: '', current: '', state: 'idle', need_role: null,
  folder: { at, waiting: false, since: null }, complete: false, running_runs: [], gate: null, ...over,
})
const board = (statuses: Record<number, PersonStatus>, features: BoardFeature[]): Board => ({
  mode: 'all', features, people: [0, 1, 2, 3, 4, 5, 6, 7, 8].map(r => person(r, statuses[r] ?? 'idle')),
  gates: [], timeline: [], warnings: [], attention: [],
})

describe('director (spec 9.4)', () => {
  it('lần poll đầu không sinh hoạt ảnh', () => {
    expect(direct(null, board({}, []))).toEqual([])
  })
  it('vai 5 running->done, hồ sơ F cần vai 3: mang F tới bàn 3 rồi về sofa', () => {
    const prev = board({ 5: 'running' }, [feat('F', 'desk-5')])
    const next = board({}, [feat('F', 'desk-3', { state: 'ready', need_role: 3 })])
    expect(direct(prev, next)).toEqual([
      { who: 5, carry: 'F', from: 'desk-5', to: 'desk-3' },
      { who: 5, from: 'desk-3', to: 'idle-5' },
    ])
  })
  it('vai 3 idle->running, hồ sơ ở lead: Claude mang tới bàn 3, vai 3 về bàn', () => {
    const prev = board({}, [feat('F', 'lead')])
    const next = board({ 3: 'running' }, [feat('F', 'desk-3', { state: 'running', need_role: 3 })])
    expect(direct(prev, next)).toEqual([
      { who: 3, from: 'idle-3', to: 'desk-3' },
      { who: 0, carry: 'F', from: 'lead', to: 'desk-3' },
      { who: 0, from: 'desk-3', to: 'leadSeat' },
    ])
  })
  it('xong và hồ sơ vào chốt: mang vào phòng PM', () => {
    const prev = board({ 2: 'running' }, [feat('F', 'desk-2')])
    const next = board({}, [feat('F', 'pm', { state: 'gate', need_role: 'gate' })])
    expect(direct(prev, next)[0]).toEqual({ who: 2, carry: 'F', from: 'desk-2', to: 'pm' })
  })
  it('hồ sơ chờ không bị mang đi; xong không có hồ sơ chỉ về sofa', () => {
    const prev = board({ 3: 'running' }, [feat('Q', 'desk-3', { folder: { at: 'desk-3', waiting: true, since: 1 } })])
    const next = board({}, [feat('Q', 'desk-3')])
    expect(direct(prev, next)).toEqual([{ who: 3, from: 'desk-3', to: 'idle-3' }])
  })
  it('đích tính từ state', () => {
    expect(targetPlace(person(3, 'running'))).toBe('desk-3')
    expect(targetPlace(person(3, 'done'))).toBe('idle-3')
    expect(targetPlace(person(0, 'working'))).toBe('leadSeat')
  })
})

describe('route (mặt bằng team-office)', () => {
  const inDesk = (x: number, z: number) => x > 7.85 && x < 9.85 && z > 4.7 && z < 5.5
  it('mọi đoạn song song trục, đi ngang qua bàn Claude không xuyên bàn', () => {
    const places: string[] = ['lead', 'leadSeat', 'pm']
    for (let r = 1; r <= 8; r++) places.push(`desk-${r}`, `idle-${r}`)
    for (const a of places) for (const b of places) {
      if (a === b) continue
      const pts = route(a, b)
      expect(pts[0].x).toBeCloseTo(placePos(a).x, 5)
      expect(pts[pts.length - 1].z).toBeCloseTo(placePos(b).z, 5)
      for (let i = 1; i < pts.length; i++) {
        const dx = Math.abs(pts[i].x - pts[i - 1].x), dz = Math.abs(pts[i].z - pts[i - 1].z)
        expect(Math.min(dx, dz)).toBeLessThan(1e-6)
        for (let t = 0; t <= 1; t += 0.05) {
          const x = pts[i - 1].x + (pts[i].x - pts[i - 1].x) * t, z = pts[i - 1].z + (pts[i].z - pts[i - 1].z) * t
          expect(inDesk(x, z)).toBe(false)
        }
      }
    }
  })
  it('có đường giữa mọi cặp chỗ và độ dài hợp lý', () => {
    expect(pathLength(route('desk-1', 'desk-3'))).toBeGreaterThan(5)
    expect(pathLength(route('desk-5', 'pm'))).toBeLessThan(60)
    expect(pathLength(route('idle-1', 'leadSeat'))).toBeLessThan(60)
  })
})
