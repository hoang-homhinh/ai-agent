/**
 * Đạo diễn hoạt ảnh (spec 9.4): so board trước/sau lần poll, sinh danh sách việc cho từng nhân vật.
 * Chỉ là gợi ý hoạt ảnh; đích cuối luôn được RdWorld tính lại từ state mới nhất.
 *
 * Task: { who: role (0 = Claude), carry?: feature, from: Place, to: Place }
 * Place: desk-N | idle-N | lead | leadSeat | pm (xem route.ts)
 */
import type { Board, BoardFeature, Person } from '../api/types'

export interface Task { who: number; carry?: string; from: string; to: string }

const LIVE = new Set(['running', 'waiting_perm', 'stale'])
const isLive = (p: Person | undefined) => !!p && LIVE.has(p.status)
const byRole = (b: Board, r: number) => b.people.find(p => p.role === r)
const feat = (b: Board, f: string): BoardFeature | undefined => b.features.find(x => x.feature === f)

/** Vị trí hồ sơ trong board -> Place để mang tới (null nếu không có chỗ để mang). */
export function folderPlace(f: BoardFeature | undefined): string | null {
  if (!f || f.complete) return null
  const at = f.folder.at
  if (at === 'pm' || at === 'lead') return at
  const m = /^desk-(\d)$/.exec(at)
  return m ? `desk-${m[1]}` : null
}

export function direct(prev: Board | null, next: Board): Task[] {
  if (!prev) return []
  const tasks: Task[] = []
  for (let r = 1; r <= 8; r++) {
    const a = byRole(prev, r), b = byRole(next, r)
    if (!a || !b) continue
    const wasLive = isLive(a), nowLive = isLive(b)
    if (wasLive && !nowLive) {
      // vừa xong: mang các hồ sơ đã rời bàn mình tới nơi mới, rồi về chỗ rảnh
      const moved = prev.features.filter(f => f.folder.at === `desk-${r}` && !f.folder.waiting)
        .map(f => ({ name: f.feature, dest: folderPlace(feat(next, f.feature)) }))
        .filter(x => x.dest && x.dest !== `desk-${r}`)
      let at = `desk-${r}`
      for (const m of moved) {
        tasks.push({ who: r, carry: m.name, from: at, to: m.dest! })
        at = m.dest!
      }
      tasks.push({ who: r, from: at, to: `idle-${r}` })
    } else if (!wasLive && nowLive) {
      tasks.push({ who: r, from: `idle-${r}`, to: `desk-${r}` })
      // hồ sơ đang ở chỗ Claude được Claude mang tới bàn người này
      for (const f of prev.features) {
        if (f.folder.at !== 'lead') continue
        const nf = feat(next, f.feature)
        if (nf && nf.folder.at === `desk-${r}` && !nf.folder.waiting) {
          tasks.push({ who: 0, carry: f.feature, from: 'lead', to: `desk-${r}` })
          tasks.push({ who: 0, from: `desk-${r}`, to: 'leadSeat' })
        }
      }
    }
  }
  return tasks
}

/** Chỗ mong muốn của một người theo state (không phụ thuộc lịch sử). */
export function targetPlace(p: Person): string {
  if (p.role === 0) return 'leadSeat'
  return isLive(p) ? `desk-${p.role}` : `idle-${p.role}`
}
