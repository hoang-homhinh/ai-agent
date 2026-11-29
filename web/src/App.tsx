import { useEffect } from 'react'
import { applyState, startPolling } from './api/poll'
import { useLive } from './data/live'
import { source } from './data/rdWorld'
import { mockState, type MockScene } from './mock/mockState'
import { Office, perf } from './scene/Office'
import { camApi } from './scene/CameraRig'
import { useOffice, type ViewId } from './store'
import { StageOverlay } from './ui/StageOverlay'
import { Banners, StatCards, Strip, TopBar } from './ui/Header'
import { GateModal } from './ui/GateModal'
import { NewRequest } from './ui/NewRequest'
import { SidePanel } from './ui/Panels'
import { Timeline } from './ui/Timeline'
import { useUI } from './ui/uiStore'
import { TEAM, idxOfRole } from './rd/team'

declare global { interface Window { __rd?: { perf: typeof perf; view: (v: ViewId) => void; anim: { active: number }; world: typeof source.world } } }

const q = new URLSearchParams(location.search)
const MOCK = q.get('mock') as MockScene | null

function setFavicon(dot: boolean) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="#0E7A6C"/><text x="16" y="22" font-family="Segoe UI,sans-serif" font-size="15" font-weight="800" fill="#fff" text-anchor="middle">R&amp;D</text>${dot ? '<circle cx="25" cy="7" r="6" fill="#C8352B" stroke="#fff" stroke-width="2"/>' : ''}</svg>`
  let l = document.querySelector<HTMLLinkElement>('link[rel="icon"]')
  if (!l) { l = document.createElement('link'); l.rel = 'icon'; document.head.appendChild(l) }
  l.type = 'image/svg+xml'
  l.href = 'data:image/svg+xml,' + encodeURIComponent(svg)
}

export default function App() {
  const setTheme = useOffice(s => s.setTheme)
  const setView = useOffice(s => s.setView)
  const select = useOffice(s => s.select)
  const bump = useOffice(s => s.bump)
  const theme = useOffice(s => s.theme)
  const st = useLive(s => s.state)

  useEffect(() => {
    if (q.get('theme') === 'night') setTheme('dark')
    else if (MOCK) setTheme('light')
    window.__rd = { perf, view: v => setView(v), anim: source.world.anim, world: source.world }
    const v = q.get('view')
    if (v === 'team' || v === 'meeting' || v === 'lounge' || v === 'all' || v === 'building') setView(v)
    let stop = () => {}
    const timers: number[] = []
    if (MOCK) {
      useLive.setState({ mock: true })
      if (MOCK === 'walk') {
        applyState(mockState('walk', 0), true)
        timers.push(window.setTimeout(() => { applyState(mockState('walk', 1)); bump() }, 1500))
        setView('team')
      } else applyState(mockState(MOCK, 1), true)
      if (MOCK === 'gate') { setView('meeting'); useUI.getState().openGate(null) }
      const tab = q.get('tab')
      if (tab === 'log' || tab === 'chat') useUI.getState().setSideTab(tab)
      const sel = q.get('sel')
      if (sel !== null) select(idxOfRole(Number(sel)))
    } else stop = startPolling()
    return () => { stop(); timers.forEach(clearTimeout) }
  }, [setTheme, setView, select, bump])

  useEffect(() => { const r = document.documentElement; if (theme === 'system') delete r.dataset.theme; else r.dataset.theme = theme }, [theme])
  useEffect(() => { source.world.forceT = theme === 'dark' ? 1260 : theme === 'light' ? 630 : null; source.world.t = source.world.forceT ?? source.world.t }, [theme])
  // CR-06: tiêu đề tab và favicon báo cần chú ý
  useEffect(() => {
    const need = (st?.board.attention.length ?? 0) > 0
    document.title = need ? '(!) Phòng R&D' : 'Phòng R&D'
    setFavicon(need)
  }, [st])
  useEffect(() => { void camApi; void TEAM }, [])

  return (
    <div className="app">
      <TopBar />
      <Banners st={st} />
      <StatCards />
      <Strip />
      <div className="rdmain">
        <section className="stage">
          <Office active />
          <StageOverlay />
        </section>
        <SidePanel />
      </div>
      <Timeline />
      <GateModal />
      <NewRequest />
    </div>
  )
}
