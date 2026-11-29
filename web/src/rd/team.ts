/** Dữ liệu tĩnh của cảnh (ngoại hình, chỗ ngồi). Tên hiển thị lấy từ state.team (CR-08). */
import type { PersonConfig } from '../sim/types'

export type Pose = 'type' | 'sit' | 'stand' | 'walk' | 'beanbag'
export interface Member extends Omit<PersonConfig, 'role'> { role: number; title: string; agent: string }
const P = (id: string, name: string, role: number, title: string, agent: string, shirt: string, longHair: boolean, skin = '#F0C8A2', hair = '#2A211C', pants = '#2F3A4F'): Member =>
  ({ id, name, role, title, agent, shirt, pants, skin, hair, longHair })
/** Chỉ số người = chỉ số ghế trong RD_SEATS (cụm bàn team-office có 10 ghế). Ghế 6 trống. */
export const TEAM: Member[] = [
  P('linh', 'Linh', 1, 'BA', 'rd-1-brse-ba', '#3D5A8A', true, '#E2AD84', '#3A2A20'),
  P('khanh', 'Khánh', 2, 'Architect', 'rd-2-architect', '#7B5A8C', false),
  P('minh', 'Minh', 3, 'Dev', 'rd-3-dev', '#D9694B', false),
  P('hai', 'Hải', 4, 'AI/OCR', 'rd-4-ai-ocr', '#5E9E7C', false, '#C98C62', '#1E1A18', '#5B4A3A'),
  P('phuong', 'Phương', 5, 'Reviewer', 'rd-5-reviewer', '#B5566F', true, '#E2AD84'),
  P('claude', 'Claude', 0, 'Team Lead', 'lead', '#0E7A6C', false, '#F0C8A2', '#5A3B28'),
  P('trong', '', -1, '', '', '#999999', false),
  P('quan', 'Quân', 8, 'DevOps', 'rd-8-devops', '#2F6E8F', false, '#C98C62'),
  P('an', 'An', 7, 'Writer', 'rd-7-writer', '#4F7F5E', false),
  P('thao', 'Thảo', 6, 'QC', 'rd-6-qc', '#C99A3E', true, '#F0C8A2', '#5A3B28', '#2E4A5C'),
]
export const idxOfRole = (role: number) => TEAM.findIndex(m => m.role === role)
export const RD_SEATS: { x: number; z: number; face: number }[] = [
  { x: 3.1, z: 1.1, face: 1 }, { x: 5.7, z: 1.1, face: 1 }, { x: 11.9, z: 1.1, face: 1 }, { x: 14.5, z: 1.1, face: 1 },
  { x: 14.5, z: 6.5, face: 1 }, { x: 8.85, z: 4.35, face: 1 }, { x: 0, z: 0, face: 1 },
  { x: 3.1, z: 6.5, face: 1 }, { x: 5.7, z: 6.5, face: 1 }, { x: 11.9, z: 6.5, face: 1 },
]
export const LEAD_DESK = { x: 8.85, z: 5.1 }
export const LEAD_IDX = 5
export const IDLE_SPOTS: { x: number; z: number; heading: number; pose: Pose }[] = [
  { x: 1.6, z: 13.95, heading: 0, pose: 'sit' }, { x: 2.8, z: 13.95, heading: 0, pose: 'sit' }, { x: 4.0, z: 13.95, heading: 0, pose: 'sit' },
  { x: 6.4, z: 17.75, heading: Math.PI * 0.85, pose: 'beanbag' }, { x: 7.9, z: 17.95, heading: Math.PI, pose: 'beanbag' }, { x: 9.1, z: 17.45, heading: -Math.PI * 0.8, pose: 'beanbag' },
  { x: 5.55, z: 15.76, heading: Math.PI / 2, pose: 'stand' }, { x: 9.2, z: 15.76, heading: -Math.PI / 2, pose: 'stand' },
]
/** Mỗi vai một chỗ rảnh cố định (8 chỗ cho 8 vai). */
export const IDLE_OF_ROLE: Record<number, number> = { 1: 0, 2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 6, 8: 7 }
export const PM_VISIT = { x: 27.7, z: 2.5 }
export const LEAD_STAND = { x: 8.85, z: 5.95 }
