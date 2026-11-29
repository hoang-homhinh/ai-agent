import { Html } from '@react-three/drei'
import { Bike, Code2, Coffee, DoorOpen, Droplets, Server, Sofa, Users, type LucideIcon } from 'lucide-react'
import { ROOMS, type RoomId } from '../sim/layout'
import { useOffice, type ViewId } from '../store'
import { source } from '../data/rdWorld'
import { useLive } from '../data/live'
import { useUI } from '../ui/uiStore'

const ICONS: Record<RoomId, LucideIcon> = {
  dev: Code2, meeting: Users, pantry: Coffee, lounge: Sofa, lobby: DoorOpen, server: Server, wc: Droplets, parking: Bike,
}
const VIEW_OF: Partial<Record<RoomId, ViewId>> = {
  dev: 'team', meeting: 'meeting', pantry: 'pantry', lounge: 'lounge', server: 'server', parking: 'outside',
}

/** Label x overrides so tags don't collide with the team-cluster tag or the entrance path. */
const LABEL_X: Partial<Record<RoomId, number>> = { dev: 4.8, lobby: 17, parking: 5.2 }

export function RoomLabels() {
  const setView = useOffice(s => s.setView)
  const openGate = useUI(s => s.openGate)
  useOffice(s => s.tick)
  const st = source.world.stats()
  return (
    <group>
      {ROOMS.map(r => {
        const Icon = ICONS[r.id]
        const [x0, , x1, z1] = r.rect
        const v = VIEW_OF[r.id]
        const x = LABEL_X[r.id] ?? (x0 + x1) / 2
        return (
          <Html key={r.id} position={[r.id === 'dev' ? 8.8 : x, 0.12, z1 - 0.45]} center zIndexRange={[9, 0]}>
            <button type="button" className="roomtag" style={{ ['--rc' as string]: r.color }} onClick={() => { if (!v) return; setView(v); if (r.id === 'meeting') openGate(useLive.getState().state?.board.gates[0]?.feature ?? null) }} disabled={!v}>
              <Icon size={14} strokeWidth={2.2} />
              {r.name}
              {r.id === 'server' && <span className={`rt-dot${st.ciFailRecent ? ' bad' : st.pipelineBusy ? ' busy' : ''}`} />}
            </button>
          </Html>
        )
      })}
    </group>
  )
}
