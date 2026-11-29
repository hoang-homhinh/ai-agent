import { create } from 'zustand'
import type { State } from '../api/types'

export interface LiveStore {
  state: State | null
  /** null = "Tất cả đang chạy" (CR-13) */
  feature: string | null
  session: string | null
  error: string | null
  lastOk: number
  mock: boolean
  setState: (s: State) => void
  setError: (e: string | null) => void
  setFeature: (f: string | null) => void
  setSession: (s: string | null) => void
}

export const useLive = create<LiveStore>(set => ({
  state: null, feature: null, session: null, error: null, lastOk: 0, mock: false,
  setState: state => set({ state, error: null, lastOk: Date.now() }),
  setError: error => set({ error }),
  setFeature: feature => set({ feature }),
  setSession: session => set({ session }),
}))

/** Tên hiển thị của vai (CR-08). key: rd-N-… | lead | pm */
export function nameOf(state: State | null, key: string, fallback = ''): string {
  return state?.team?.[key]?.name ?? fallback
}

/** Ký hiệu feature (CR-13) lấy từ server. */
export function symOf(feature: string): string {
  return useLive.getState().state?.board.features.find(f => f.feature === feature)?.sym ?? '◆'
}
