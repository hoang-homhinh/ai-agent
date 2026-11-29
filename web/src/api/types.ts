/** Kiểu dữ liệu của GET /api/state (spec mục 7.1, 7.5). Chỉ liệt kê phần giao diện dùng. */
export type RunStatus = 'running' | 'waiting_perm' | 'stale' | 'done'
export type PersonStatus = 'idle' | 'running' | 'waiting_perm' | 'stale' | 'done' | 'skipped' | 'working' | 'waiting_pm'
export type FeatureState = 'running' | 'stale' | 'gate' | 'queued' | 'ready' | 'idle'

export interface Tokens { new: number; cache_read: number; model: string | null; models: string[]; messages: number }
export interface Run {
  run_id: string; agent_id: string; session: string; role: number; feature: string | null; sym: string | null
  round: number; desc: string; start: number; end: number | null; start_inferred: boolean; end_source: string | null
  status: RunStatus; duration_s: number; last_event_ts: number; tools: number; tool_counts: Record<string, number>
  files: string[]; current_tool: { name: string; text: string; since: number } | null; activity: string
  waiting_perm: { tool_name: string | null; message: string; ts: number } | null; tokens: Tokens | null
}
export interface DocRef { name: string; url: string }
export interface Folder { at: string; waiting: boolean; since: number | null }
export interface BoardFeature {
  feature: string; sym: string | null; root: string; branch: string; current: string; state: FeatureState
  need_role: number | 'gate' | null; folder: Folder; complete: boolean; running_runs: string[]; gate: number | null
}
export interface Person {
  role: number; agent_type: string; status: PersonStatus
  doing: { feature: string | null; run_id: string; tool: { name: string; text: string; since: number } | null; since: number } | null
  queue: { feature: string; since: number; from_role: number | null }[]
  last_done: { feature: string | null; end: number; verdict: string | null } | null
  runs: Run[]
}
export interface Gate {
  feature: string; sym?: string | null; index: number; label: string; files: DocRef[]; summary: string
  summary_ts: number | null; pending_approve_id: string | null
}
export interface Warning { code: string; text: string; roles?: number[]; features?: string[] }
export interface TimelineRun {
  run_id: string; role: number; feature: string | null; sym: string | null; round: number; start: number
  end: number | null; status: RunStatus; verdict: string | null
}
export interface Board {
  mode: 'all' | 'feature'; features: BoardFeature[]; people: Person[]; gates: Gate[]; timeline: TimelineRun[]
  warnings: Warning[]; attention: string[]
}
export interface LogEntry {
  ts: number; who: string; role: number | null; kind: 'start' | 'stop' | 'tool' | 'pm' | 'handback' | 'perm' | 'reply'
  text: string; detail: string | null; feature: string | null; sym: string | null
}
export interface ChatMsg {
  id: string; ts: number; kind: string; feature: string | null; role: string | null; gate: number | null
  title: string | null; text: string | null; status: 'sent' | 'received' | 'replied'; received_ts: number | null
  reply: { ts: number; text: string; truncated: boolean } | null
}
export interface Room { role: number; title: string; status: string; verdict: string | null; outputs: DocRef[]; runs: Run[] }
export interface State {
  v: number; now: number
  server: { log: string; events_total: number; bad_lines: number; rotations: number; roots: string[] }
  features: { name: string; root: string; last_activity: number; current: string }[]
  sessions: { id: string; short: string; cwd: string | null; last_ts: number; features: string[] }[]
  selected: { feature: string | null; session: string | null; mode: 'all' | 'feature' }
  rooms: Room[] | null
  gate_box: Gate | null
  lead: { session: string | null; state: string; activity: string; since: number | null; waiting_perm: unknown }
  attention: string[]
  warnings: Warning[]
  log: LogEntry[]
  team: Record<string, { name: string }>
  unassigned_runs: number
  chat: { watcher_alive: boolean; watcher_seen: number | null; messages: ChatMsg[] }
  board: Board
}
export const ROLE_TYPES = ['rd-1-brse-ba', 'rd-2-architect', 'rd-3-dev', 'rd-4-ai-ocr', 'rd-5-reviewer', 'rd-6-qc', 'rd-7-writer', 'rd-8-devops']
export const roleKey = (n: number) => (n === 0 ? 'lead' : ROLE_TYPES[n - 1])
