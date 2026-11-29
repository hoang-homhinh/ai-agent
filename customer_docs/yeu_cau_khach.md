# Yêu cầu của khách (PM) – Dashboard "RD Office"

## Lời khách (nguyên văn, 2026-11-29)
> "có cách nào chạy local để t xem đc view lên ko, kiểu có cái fe gì đó, chạy local thôi, để biết agent nào đang làm gì,
> lúc nào xong kiểu thế, kiểu hiển thị lên cho đẹp, phòng ban này qua phòng ban khác, kiểu thế"

## Bối cảnh
- Khách đã có "phòng R&D ảo" gồm 8 subagent Claude Code chạy LẦN LƯỢT:
  rd-1-brse-ba → rd-2-architect → rd-3-dev → rd-4-ai-ocr → rd-5-reviewer → rd-6-qc → rd-7-writer → rd-8-devops
  (định nghĩa ở `~/.claude/agents/rd-*.md`, quy trình ở `~/.claude/skills/rd-pipeline/SKILL.md`).
- Có 3 chốt duyệt của PM (requirement, thiết kế, deploy). Phiên chính đóng vai Team Lead.
- Tiến độ mỗi feature ghi ở `docs/rd/<feature>/STATUS.md` trong repo dự án.
- Máy khách: Windows 10, Python 3.14 (`C:/Python314/python.exe`), trình duyệt thông thường. Chạy local, không deploy.

## Đã có sẵn (đã test, không cần làm lại)
- Hook Claude Code đã cấu hình trong `~/.claude/settings.json` (async, không làm chậm phiên) gọi `hook.py`,
  ghi mỗi sự kiện thành 1 dòng JSON vào `~/.claude/rd-office/events.jsonl`.
- Sự kiện ghi: SubagentStart, SubagentStop, PreToolUse, PostToolUse (mọi tool), Stop, UserPromptSubmit.
- Trường dữ liệu đã kiểm chứng (ví dụ thật):
  - `{"hook_event_name":"SubagentStart","agent_id":"a4d6…","agent_type":"rd-8-devops","ts":…,"session_id":…,"cwd":…}`
  - Tool trong subagent: `{"hook_event_name":"PreToolUse","agent_id":…,"agent_type":"rd-8-devops","tool_name":"Read","tool_input":{"file_path":"…\docs\rd\agent-l\STATUS.md"}}`
  - `{"hook_event_name":"SubagentStop","agent_id":…,"agent_type":…,"agent_transcript_path":"…\subagents\agent-….jsonl"}`
  - Phiên chính gọi agent: PreToolUse `tool_name:"Agent"` có `tool_input.subagent_type`, `description`; PostToolUse có `tool_response.agentId`.
  - Sự kiện của phiên chính không có `agent_id`.
- Transcript subagent (jsonl) có `message.usage` (input_tokens, cache_creation_input_tokens, cache_read_input_tokens,
  output_tokens) và `message.model`; một message có thể lặp nhiều dòng (cùng `message.id`).
- `prototype/server_draft.py`: bản nháp server (Python stdlib) do Team Lead viết thử trước khi quyết định giao cho phòng R&D.
  CHƯA review, CHƯA test — chỉ để tham khảo, có thể dùng lại hoặc bỏ.

## Mong muốn hình ảnh (Team Lead ghi nhận, chưa chốt)
- Sơ đồ mặt bằng văn phòng 2D: 8 phòng theo thứ tự quy trình + bàn Team Lead + phòng duyệt của PM.
- Phòng đang làm "sáng đèn"; phòng xong đóng dấu hanko 「済」; hồ sơ feature di chuyển giữa các phòng.
- Nhật ký hoạt động, dòng thời gian từng vai, token/model mỗi vai.
