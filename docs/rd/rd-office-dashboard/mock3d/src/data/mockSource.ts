/**
 * CR-14: thay mô phỏng lịch ngày của team-office bằng "thế giới" dựng từ trạng thái thật (ở mock: dữ liệu giả).
 * Giữ đúng các trường mà scene/* của team-office đọc: t, team, people[], isPresent(), wf.stageOf(), stats().
 * Bản thật: RdWorld nhận /api/state.board mỗi lần poll và director (spec 9.4) nội suy vị trí/đường đi.
 */
import type { Activity, DisplayStage, PersonConfig, PlaceKey, Vec2 } from '../sim/types'
import { IDLE_SPOTS, RD_SEATS, S, TEAM, type Pose, type Status } from '../rd/mock'

export interface RdPerson {
  idx: number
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
}

const STAGE: Record<Status, DisplayStage> = { running: 'doing', perm: 'qa', stale: 'blocked', done: 'done', skipped: 'testidle', idle: 'testidle' }

export class RdWorld {
  t = S.t
  day = 1
  readonly team = TEAM as unknown as PersonConfig[]
  people: RdPerson[]
  wf = { stageOf: (i: number): DisplayStage => STAGE[this.people[i].status] }

  constructor() {
    this.people = TEAM.map((m, idx) => {
      const pm = S.people[m.id]
      const seat = RD_SEATS[idx]
      let pos: Vec2 = { x: seat.x, z: seat.z }, heading = seat.face > 0 ? 0 : Math.PI, pose: Pose = 'type', place: PlaceKey = 'seat'
      if (pm?.at === 'idle') { const s = IDLE_SPOTS[pm.idle ?? 0]; pos = { x: s.x, z: s.z }; heading = s.heading; pose = s.pose; place = 'sofa' }
      if (pm?.at === 'free' && pm.free) { pos = { x: pm.free.x, z: pm.free.z }; heading = pm.free.heading; pose = pm.pose ?? 'stand'; place = pm.free.x > 20.5 && pm.free.z < 5 ? 'meet' : 'sofa' }
      if (pm?.pose) pose = pm.pose
      return {
        idx, cfg: m as unknown as PersonConfig, pos, heading, place, dest: place,
        path: pose === 'walk' ? [pos] : [], act: pose === 'type' ? 'work' : 'standup',
        bikeOn: false, leaving: false, present: !!pm, pose, status: pm?.status ?? 'idle', carry: pm?.carry, bubble: pm?.bubble,
      } as RdPerson
    })
  }
  isPresent(p: RdPerson) { return p.present }
  stats() {
    return { present: this.people.filter(p => p.present).length, pipelineBusy: false, ciFailRecent: false }
  }
}

export const source = {
  kind: 'mock' as const,
  world: new RdWorld(),
  tick(_dt?: number, _speed?: number) {},
  jump(t: number) { this.world.t = t },
}
