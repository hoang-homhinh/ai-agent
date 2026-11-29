"""Hook ghi sự kiện Claude Code ra events.jsonl cho dashboard RD Office.

Chạy async, không bao giờ làm hỏng phiên: mọi lỗi đều bị nuốt, luôn exit 0.
Chỉ giữ các trường cần cho dashboard, cắt ngắn chuỗi dài để file nhỏ.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "events.jsonl")
MAX_BYTES = 20 * 1024 * 1024  # quá 20MB thì xoay vòng

KEEP = ("hook_event_name", "session_id", "cwd", "agent_id", "agent_type",
        "tool_name", "tool_use_id", "prompt", "last_assistant_message",
        "stop_hook_active", "transcript_path", "agent_transcript_path",
        "message", "notification_type")
CUT = {"prompt": 600, "message": 600, "last_assistant_message": 4000}  # CR-05: còn lại cắt 300
INPUT_KEEP = ("subagent_type", "description", "file_path", "command", "pattern",
              "path", "url", "skill", "run_in_background", "prompt", "to")


def cut(v, n=300):
    if isinstance(v, str) and len(v) > n:
        return v[:n] + "…"
    return v


def main():
    raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    data = json.loads(raw) if raw.strip() else {}
    ev = {"ts": time.time()}
    for k in KEEP:
        if k in data:
            ev[k] = cut(data[k], CUT.get(k, 300))
    ti = data.get("tool_input")
    if isinstance(ti, dict):
        ev["tool_input"] = {k: cut(ti[k], 200) for k in INPUT_KEEP if k in ti}
    tr = data.get("tool_response")
    if isinstance(tr, dict):
        # với tool Agent: giữ id/trạng thái/usage nếu có
        small = {k: cut(tr[k], 200) for k in ("agentId", "status", "totalTokens",
                                               "totalDurationMs", "totalToolUseCount", "isAsync")
                 if k in tr and not isinstance(tr[k], (dict, list))}
        if small:
            ev["tool_response"] = small
    if os.path.exists(LOG) and os.path.getsize(LOG) > MAX_BYTES:
        os.replace(LOG, LOG + ".old")
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
