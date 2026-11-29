/**
 * Đường đi trên mặt bằng team-office (spec 9.2, đã chỉnh theo bố cục thật của tòa nhà):
 * đồ thị làn đi trục x/z, Dijkstra trên các nút. Không dùng A*.
 *
 * Place: `desk-N` (ghế bàn vai N), `idle-N` (chỗ rảnh của vai N ở khu thư giãn),
 *        `lead` (đứng trước bàn Claude), `leadSeat` (ghế Claude), `pm` (bên bàn họp phòng PM).
 */
import type { Vec2 } from '../sim/types'
import { IDLE_OF_ROLE, IDLE_SPOTS, LEAD_STAND, PM_VISIT, RD_SEATS, idxOfRole } from '../rd/team'

export type Place = string

export const WALK_SPEED = 2.2 // m/s

const AISLE_L = 0.6, AISLE_R = 17.2, LANE_TOP = 0.55, LANE_MID = 5.8, LANE_BOT = 12, AISLE_E = 19.75

export function placePos(p: Place): Vec2 & { heading: number; pose: 'type' | 'sit' | 'stand' | 'beanbag' } {
  if (p === 'lead') return { ...LEAD_STAND, heading: Math.PI, pose: 'stand' }
  if (p === 'pm') return { ...PM_VISIT, heading: -Math.PI / 2, pose: 'stand' }
  if (p === 'leadSeat') { const s = RD_SEATS[idxOfRole(0)]; return { x: s.x, z: s.z, heading: 0, pose: 'type' } }
  const m = /^(desk|idle)-(\d)$/.exec(p)
  if (!m) throw new Error('place không hợp lệ: ' + p)
  const role = Number(m[2])
  if (m[1] === 'desk') { const s = RD_SEATS[idxOfRole(role)]; return { x: s.x, z: s.z, heading: s.face > 0 ? 0 : Math.PI, pose: 'type' } }
  const sp = IDLE_SPOTS[IDLE_OF_ROLE[role] ?? 0]
  return { x: sp.x, z: sp.z, heading: sp.heading, pose: sp.pose === 'walk' ? 'stand' : sp.pose }
}

const key = (x: number, z: number) => `${x.toFixed(2)},${z.toFixed(2)}`
const nodes = new Map<string, Vec2>()
const adj = new Map<string, Map<string, number>>()
function node(x: number, z: number) {
  const k = key(x, z)
  if (!nodes.has(k)) { nodes.set(k, { x, z }); adj.set(k, new Map()) }
  return k
}
function edge(a: Vec2, b: Vec2) {
  const ka = node(a.x, a.z), kb = node(b.x, b.z)
  const d = Math.abs(a.x - b.x) + Math.abs(a.z - b.z)
  adj.get(ka)!.set(kb, d)
  adj.get(kb)!.set(ka, d)
}
/** Nối các điểm liên tiếp trên một đường thẳng (axis 'x': z cố định, đi dọc x). */
function line(axis: 'x' | 'z', fixed: number, vals: number[]) {
  const v = [...vals].sort((a, b) => a - b)
  for (let i = 0; i + 1 < v.length; i++) {
    const a = axis === 'x' ? { x: v[i], z: fixed } : { x: fixed, z: v[i] }
    const b = axis === 'x' ? { x: v[i + 1], z: fixed } : { x: fixed, z: v[i + 1] }
    edge(a, b)
  }
}
function polyline(pts: [number, number][]) {
  for (let i = 0; i + 1 < pts.length; i++) edge({ x: pts[i][0], z: pts[i][1] }, { x: pts[i + 1][0], z: pts[i + 1][1] })
}

// ---- phòng làm việc chung
const topSeats = RD_SEATS.filter((s, i) => s.z < 2 && i !== 6).map(s => s.x)
const lowSeats = RD_SEATS.filter((s, i) => s.z > 6 && s.z < 7 && i !== 6).map(s => s.x)
line('x', LANE_TOP, [AISLE_L, ...topSeats, AISLE_R])
line('x', LANE_MID, [AISLE_L, ...topSeats.filter(x => lowSeats.includes(x)), ...lowSeats, 7.6, 8.85, AISLE_R, AISLE_E])
line('z', AISLE_L, [LANE_TOP, LANE_MID, LANE_BOT])
line('z', AISLE_R, [LANE_TOP, LANE_MID, LANE_BOT])
line('z', 8.85, [LANE_MID, LANE_BOT])
line('z', AISLE_E, [2.5, LANE_MID, LANE_BOT])
line('x', LANE_BOT, [AISLE_L, 5.0, 8.85, AISLE_R, AISLE_E])
for (const x of topSeats) edge({ x, z: LANE_TOP }, { x, z: RD_SEATS.find(s => s.x === x && s.z < 2)!.z })
for (const x of lowSeats) edge({ x, z: LANE_MID }, { x, z: RD_SEATS.find(s => s.x === x && s.z > 6 && s.z < 7)!.z })
// bàn Claude: ghế phía bắc bàn, vào từ phía tây; chỗ đứng nộp hồ sơ ở phía nam bàn
polyline([[7.6, LANE_MID], [7.6, RD_SEATS[idxOfRole(0)].z], [RD_SEATS[idxOfRole(0)].x, RD_SEATS[idxOfRole(0)].z]])
edge({ x: 8.85, z: LANE_MID }, { x: LEAD_STAND.x, z: LEAD_STAND.z })
// ---- phòng PM
polyline([[AISLE_E, 2.5], [21.4, 2.5], [21.4, 4.4], [PM_VISIT.x, 4.4], [PM_VISIT.x, PM_VISIT.z]])
// ---- khu thư giãn
polyline([[5.0, LANE_BOT], [5.0, 13.5]])
line('x', 13.5, [1.6, 2.8, 4.0, 5.0])
for (const x of [1.6, 2.8, 4.0]) edge({ x, z: 13.5 }, { x, z: 13.95 })
polyline([[5.0, 13.5], [5.0, 16.4]])
line('x', 16.4, [5.0, 5.55, 6.4, 7.9, 9.1, 9.2])
for (const s of IDLE_SPOTS.slice(3)) edge({ x: s.x, z: 16.4 }, { x: s.x, z: s.z })

function dijkstra(from: string, to: string): string[] {
  const dist = new Map<string, number>([[from, 0]])
  const prev = new Map<string, string>()
  const todo = new Set<string>([from])
  while (todo.size) {
    let cur = '', best = Infinity
    for (const k of todo) { const d = dist.get(k)!; if (d < best) { best = d; cur = k } }
    todo.delete(cur)
    if (cur === to) break
    for (const [n, w] of adj.get(cur)!) {
      const nd = best + w
      if (nd < (dist.get(n) ?? Infinity)) { dist.set(n, nd); prev.set(n, cur); todo.add(n) }
    }
  }
  if (!dist.has(to)) return [from, to]
  const out = [to]
  while (out[0] !== from) out.unshift(prev.get(out[0])!)
  return out
}

function nearestNode(p: Vec2): string {
  let best = '', bd = Infinity
  for (const [k, v] of nodes) { const d = Math.abs(v.x - p.x) + Math.abs(v.z - p.z); if (d < bd) { bd = d; best = k } }
  return best
}

/** Đường đi từ một vị trí bất kỳ tới `to` (danh sách điểm, điểm đầu là vị trí hiện tại). */
export function routeFrom(pos: Vec2, to: Place): Vec2[] {
  const dest = placePos(to)
  const a = nearestNode(pos), b = nearestNode(dest)
  const mid = dijkstra(a, b).map(k => nodes.get(k)!)
  const pts: Vec2[] = [{ x: pos.x, z: pos.z }, ...mid, { x: dest.x, z: dest.z }]
  return pts.filter((p, i) => i === 0 || Math.abs(p.x - pts[i - 1].x) + Math.abs(p.z - pts[i - 1].z) > 0.01)
}

export function route(from: Place, to: Place): Vec2[] {
  const p = placePos(from)
  return routeFrom({ x: p.x, z: p.z }, to)
}

export function pathLength(pts: Vec2[]): number {
  let L = 0
  for (let i = 1; i < pts.length; i++) L += Math.hypot(pts[i].x - pts[i - 1].x, pts[i].z - pts[i - 1].z)
  return L
}
