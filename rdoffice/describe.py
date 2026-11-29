"""Mô tả tool bằng câu tiếng Việt + phân loại prompt (mục 4, 6.1)."""
import os

SKIP_LOG_TOOLS = ("SubagentHandback", "ToolSearch")


def base(p):
    return os.path.basename(str(p).rstrip("\\/")) or str(p)


def describe(tool, ti):
    ti = ti if isinstance(ti, dict) else {}
    if tool == "Read":
        return f"Đọc {base(ti.get('file_path', ''))}"
    if tool == "Write":
        return f"Viết {base(ti.get('file_path', ''))}"
    if tool == "Edit":
        return f"Sửa {base(ti.get('file_path', ''))}"
    if tool in ("Bash", "PowerShell"):
        return ti.get("description") or str(ti.get("command") or "")[:80] or "Chạy lệnh"
    if tool == "Grep":
        return f"Tìm “{ti.get('pattern', '')}”"
    if tool == "Glob":
        return f"Tìm file {ti.get('pattern', '')}"
    if tool == "Agent":
        return f"Giao việc: {ti.get('description', '')}"
    if tool == "Skill":
        return f"Dùng skill {ti.get('skill', '')}"
    if tool == "SendMessage":
        return "Nhắn tiếp cho agent đang làm"
    if tool == "Monitor":
        return "Theo dõi hộp thư"
    if tool == "ToolSearch":
        return "Tìm công cụ"
    if tool == "SubagentHandback":
        return "Bàn giao kết quả cho Team Lead"
    if tool in ("WebFetch", "WebSearch"):
        return f"Tra cứu web {ti.get('url', '') or ''}".strip()
    if tool == "PermissionRequest":
        return "Chờ cấp quyền"
    return tool or ""


_SYSTEM_TAGS = ("<agent-message", "<task-notification", "<system-reminder", "<command-",
                "<local-command", "<bash-")


def classify_prompt(p):
    p = p or ""
    if p.startswith("<agent-message") and "[Subagent hand-back]" in p:
        return "handback"
    if p.startswith(_SYSTEM_TAGS):
        return "system"
    return "pm"
