import { Maximize2, Minus, Plus, RotateCcw, RotateCw } from 'lucide-react'
import { camApi, VIEWS } from '../scene/CameraRig'
import { useOffice, type ViewId } from '../store'

const NAV: ViewId[] = ['all', 'building', 'team', 'meeting', 'lounge']

export function StageOverlay() {
  const view = useOffice(s => s.view)
  const setView = useOffice(s => s.setView)
  const full = () => {
    const el = document.querySelector('.stage')
    if (!document.fullscreenElement) el?.requestFullscreen?.().catch(() => {})
    else document.exitFullscreen?.().catch(() => {})
  }
  return (
    <>
      <div className="hint">Kéo để xoay · chuột phải để di chuyển · cuộn để phóng to · bấm vào người hoặc bàn để mở thẻ người</div>
      <div className="camtools" role="group" aria-label="Điều khiển camera">
        <button type="button" onClick={() => camApi.zoom(4)} aria-label="Phóng to"><Plus size={16} /></button>
        <button type="button" onClick={() => camApi.zoom(-4)} aria-label="Thu nhỏ"><Minus size={16} /></button>
        <button type="button" onClick={() => camApi.rotate(0.5)} aria-label="Xoay trái"><RotateCcw size={16} /></button>
        <button type="button" onClick={() => camApi.rotate(-0.5)} aria-label="Xoay phải"><RotateCw size={16} /></button>
        <button type="button" onClick={full} aria-label="Toàn màn hình"><Maximize2 size={16} /></button>
      </div>
      <nav className="roomnav" aria-label="Chọn khu vực">
        {NAV.map(v => (
          <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)}>{VIEWS[v].label}</button>
        ))}
      </nav>
    </>
  )
}
