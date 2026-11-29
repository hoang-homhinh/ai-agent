import { Html } from '@react-three/drei'
import { useFrame } from '@react-three/fiber'
import { useMemo, useRef } from 'react'
import * as THREE from 'three'
import type { BoardFeature } from '../api/types'
import { symOf, useLive } from '../data/live'
import { source, type RdPerson } from '../data/rdWorld'
import { MEET_TABLE } from '../sim/layout'
import { useOffice } from '../store'
import { useUI } from '../ui/uiStore'
import { LEAD_DESK, RD_SEATS, TEAM } from './team'

const LAMP = '#FFC45E'
const isNight = () => { const t = source.world.t; return t >= 1080 || t < 360 }

function canvasTex(w: number, h: number, draw: (g: CanvasRenderingContext2D) => void) {
  const c = document.createElement('canvas')
  c.width = w; c.height = h
  draw(c.getContext('2d')!)
  const t = new THREE.CanvasTexture(c)
  t.colorSpace = THREE.SRGBColorSpace
  t.anisotropy = 8
  return t
}
/** Dấu tròn đỏ son "XONG" (CR-10): nền trắng ngà để đọc được ở toàn cảnh. */
const stampTex = () => canvasTex(256, 256, g => {
  const SHU = '#C8352B'
  g.translate(128, 128); g.rotate(-0.14)
  g.fillStyle = 'rgba(255,250,240,0.92)'; g.beginPath(); g.arc(0, 0, 118, 0, Math.PI * 2); g.fill()
  g.strokeStyle = SHU; g.fillStyle = SHU
  g.lineWidth = 14; g.beginPath(); g.arc(0, 0, 108, 0, Math.PI * 2); g.stroke()
  g.lineWidth = 4; g.beginPath(); g.arc(0, 0, 86, 0, Math.PI * 2); g.stroke()
  g.font = '800 58px "Segoe UI", sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'
  g.fillText('XONG', 0, 4)
})
const poolTex = () => canvasTex(256, 256, g => {
  const r = g.createRadialGradient(128, 128, 0, 128, 128, 128)
  r.addColorStop(0, 'rgba(255,200,110,0.95)'); r.addColorStop(0.45, 'rgba(255,190,100,0.38)'); r.addColorStop(1, 'rgba(255,190,100,0)')
  g.fillStyle = r; g.fillRect(0, 0, 256, 256)
})
const hatchTex = () => canvasTex(128, 128, g => {
  g.fillStyle = '#D9D4CA'; g.fillRect(0, 0, 128, 128)
  g.strokeStyle = '#9C968A'; g.lineWidth = 5
  for (let i = -128; i < 256; i += 22) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i + 128, 128); g.stroke() }
})

/** Tâm mặt bàn trước ghế số i (cụm bàn team-office: bàn nằm về phía `face`). */
const deskCenter = (i: number) => { const s = RD_SEATS[i]; return { x: s.x, z: s.z + s.face * 0.85, face: s.face } }

function Desk({ i, p, near }: { i: number; p: RdPerson; near: boolean }) {
  const stamp = useMemo(stampTex, [])
  const pool = useMemo(poolTex, [])
  const hatch = useMemo(hatchTex, [])
  const poolMat = useMemo(() => new THREE.MeshBasicMaterial({ map: pool, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0 }), [pool])
  const ref = useRef<THREE.Sprite>(null)
  const m = TEAM[i]
  const select = useOffice(s => s.select)
  const setSideTab = useUI(s => s.setSideTab)
  const board = useLive(s => s.state?.board)
  const st = p.status
  const lit = st === 'running' || st === 'perm' ? 1 : st === 'stale' ? 0.3 : 0
  useFrame(({ clock }) => {
    poolMat.opacity = lit * (isNight() ? 0.9 : 0.6)
    if (ref.current) ref.current.position.y = (near ? 2.35 : 3.3) + Math.sin(clock.elapsedTime * 1.3 + i) * 0.05
  })
  const d = deskCenter(i)
  const plateZ = RD_SEATS[i].z - d.face * 0.75
  const bp = board?.people.find(x => x.role === m.role)
  const round = bp?.doing ? (bp.runs.find(r => r.run_id === bp.doing!.run_id)?.round ?? 1) : 1
  const verdict = st === 'done' ? p.verdict : null
  return (
    <group>
      <mesh position={[d.x, 0.035, d.z - d.face * 0.4]} rotation={[-Math.PI / 2, 0, 0]} material={poolMat}><planeGeometry args={[3.2, 3.2]} /></mesh>
      {st === 'done' && <sprite ref={ref} position={[d.x, near ? 2.35 : 3.3, d.z]} scale={near ? [0.95, 0.95, 1] : [2.1, 2.1, 1]} renderOrder={5}><spriteMaterial map={stamp} depthTest={false} toneMapped={false} /></sprite>}
      {st === 'skipped' && <mesh position={[d.x, 0.775, d.z]} rotation={[-Math.PI / 2, 0, 0]}><planeGeometry args={[1.18, 0.66]} /><meshStandardMaterial map={hatch} /></mesh>}
      {st === 'perm' && <Html position={[d.x + 1.05, 0.95, d.z + 0.35]} center zIndexRange={[12, 0]} style={{ pointerEvents: 'none' }}><div className="permsign">Chờ cấp quyền</div></Html>}
      {m.role !== -1 && <Html position={[d.x, 0.05, plateZ]} center zIndexRange={[8, 0]}>
        <div className={`plate3d ${st}${m.role === 0 ? ' lead' : ''}${near ? '' : ' mini'}`} title={`${m.name} · ${m.title}`} role="button"
          onClick={() => { select(i, true); setSideTab('person') }}>
          <b>{m.role === 0 ? '★' : m.role}</b>{near && <>{m.name} · {m.title}</>}
          {near && round > 1 && st === 'running' ? <i>L{round}</i> : null}
          {verdict === 'FAIL' && <i className="fail">FAIL</i>}
          {near && st === 'skipped' && <i>bỏ qua</i>}
        </div>
      </Html>}
    </group>
  )
}

function Folder({ x, z, rot = 0, feature, waiting, near }: { x: number; z: number; rot?: number; feature: string; waiting?: boolean; near: boolean }) {
  return (
    <group position={[x, 0.79, z]} rotation={[0, rot, 0]}>
      <mesh castShadow><boxGeometry args={[0.36, 0.05, 0.27]} /><meshStandardMaterial color="#C9A66B" roughness={0.8} /></mesh>
      <mesh position={[0, 0.028, 0.02]}><boxGeometry args={[0.25, 0.006, 0.15]} /><meshStandardMaterial color="#F3EEE2" /></mesh>
      <Html position={[0, 0.25, 0]} center zIndexRange={[20, 10]} style={{ pointerEvents: 'none' }}>
        <div className={`ftag${waiting ? ' wait' : ''}`}><span>{symOf(feature)}</span>{near || waiting ? feature : ''}{waiting && <i>chờ</i>}</div>
      </Html>
    </group>
  )
}

export function RdLayer() {
  const w = source.world
  const st = useLive(s => s.state)
  const view = useOffice(s => s.view)
  useOffice(s => s.tick)
  const near = view === 'team' || view === 'dev' || view === 'meeting'
  const pmLight = useRef<THREE.PointLight>(null)
  const gates = st?.board.gates ?? []
  const active = w.people.filter(p => (p.status === 'running' || p.status === 'perm') && p.role > 0).slice(0, 2)
  useFrame(({ clock }) => {
    if (pmLight.current) pmLight.current.intensity = gates.length ? 10 * (0.75 + 0.25 * Math.sin(clock.elapsedTime * 2.2)) : 0
  })
  const carried = w.carrying()
  const feats: BoardFeature[] = (st?.board.features ?? []).filter(f => !f.complete && !carried.has(f.feature))
  const pmSlots = feats.filter(f => f.folder.at === 'pm')
  const leadSlots = feats.filter(f => f.folder.at === 'lead')
  return (
    <group>
      {w.people.map((p, i) => <Desk key={i} i={i} p={p} near={near} />)}
      {/* bàn Claude: gỗ sồi, 2 màn hình, giữa phòng chung */}
      <mesh position={[LEAD_DESK.x, 0.74, LEAD_DESK.z]} castShadow receiveShadow><boxGeometry args={[2.0, 0.05, 0.8]} /><meshStandardMaterial color="#C79B6B" roughness={0.55} /></mesh>
      <mesh position={[LEAD_DESK.x, 0.37, LEAD_DESK.z + 0.1]} castShadow><boxGeometry args={[1.8, 0.72, 0.5]} /><meshStandardMaterial color="#5B4030" roughness={0.6} /></mesh>
      {[-0.36, 0.36].map(o => <mesh key={o} position={[LEAD_DESK.x + o, 1.02, LEAD_DESK.z + 0.25]} castShadow><boxGeometry args={[0.6, 0.36, 0.03]} /><meshStandardMaterial color="#14181D" emissive="#6FB6FF" emissiveIntensity={0.9} /></mesh>)}
      <mesh position={[LEAD_DESK.x, 0.45, LEAD_DESK.z - 0.75]} castShadow><boxGeometry args={[0.5, 0.08, 0.46]} /><meshStandardMaterial color="#2F3640" /></mesh>
      <mesh position={[LEAD_DESK.x, 0.78, LEAD_DESK.z - 1.0]} castShadow><boxGeometry args={[0.48, 0.58, 0.06]} /><meshStandardMaterial color="#2F3640" /></mesh>
      {/* 2 đèn bàn cố định (không tạo/xoá đèn lúc chạy) */}
      {[0, 1].map(k => { const p = active[k]; const d = p ? deskCenter(p.idx) : null
        return <pointLight key={k} position={d ? [d.x, 1.7, d.z - d.face * 0.2] : [0, -5, 0]} color={LAMP} intensity={d ? (isNight() ? 8 : 5) : 0} distance={4.5} decay={1.6} /> })}
      <pointLight ref={pmLight} position={[24.5, 2.2, 2.5]} color={LAMP} intensity={0} distance={9} decay={1.4} />
      {feats.map(f => {
        const at = f.folder.at
        const m = /^desk-(\d)$/.exec(at)
        if (m) {
          const idx = TEAM.findIndex(x => x.role === Number(m[1]))
          if (idx < 0) return null
          const d = deskCenter(idx)
          return f.folder.waiting
            ? <Folder key={f.feature} x={d.x + 0.42} z={d.z + d.face * 0.1} rot={-0.3} feature={f.feature} waiting near={near} />
            : <Folder key={f.feature} x={d.x - 0.35} z={d.z - d.face * 0.05} rot={0.25} feature={f.feature} near={near} />
        }
        if (at === 'pm') return <Folder key={f.feature} x={MEET_TABLE.x0 + 1.4 + pmSlots.indexOf(f) * 1.8} z={MEET_TABLE.z0 + 0.45} rot={-0.15} feature={f.feature} near={near} />
        if (at === 'lead') return <Folder key={f.feature} x={LEAD_DESK.x - 0.55 + leadSlots.indexOf(f) * 0.55} z={LEAD_DESK.z - 0.05} rot={0.1} feature={f.feature} near={near} />
        return null
      })}
      {gates.length > 0 && <Html position={[24.5, 2.9, 2.5]} center zIndexRange={[25, 10]}>
        <div className="gate3d">Chờ bạn duyệt · {gates.map(g => `${g.sym ?? ''} ${g.feature}`).join(' · ')}</div>
      </Html>}
    </group>
  )
}
