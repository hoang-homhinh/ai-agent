import { create } from 'zustand'

export type SideTab = 'person' | 'log' | 'chat'
interface UI {
  sideTab: SideTab
  gateOpen: boolean
  gateFeature: string | null
  newReqOpen: boolean
  setSideTab: (t: SideTab) => void
  openGate: (feature?: string | null) => void
  closeGate: () => void
  setNewReq: (o: boolean) => void
}
export const useUI = create<UI>(set => ({
  sideTab: 'person', gateOpen: false, gateFeature: null, newReqOpen: false,
  setSideTab: sideTab => set({ sideTab }),
  openGate: (f = null) => set({ gateOpen: true, gateFeature: f }),
  closeGate: () => set({ gateOpen: false }),
  setNewReq: newReqOpen => set({ newReqOpen }),
}))
