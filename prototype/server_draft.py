"""RD Office – server local cho dashboard phòng R&D ảo.

Chạy:  python server.py            (mặc định http://127.0.0.1:4777)
       python server.py --port 5000 --no-open

Đọc events.jsonl (do hook.py ghi), dựng trạng thái từng phòng ban,
đọc STATUS.md của feature, trả JSON cho index.html.
Chỉ dùng thư viện chuẩn Python.
"""
import argparse
import json
import os
import re
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "events.jsonl")
INDEX = os.path.join(HERE, "index.html")

ROLE_RE = re.compile(r"^rd-(\d)-")
FEATURE_RE = re.compile(r"^(.*?)[\\/]docs[\\/]rd[\\/]([^\\/]+)[\\/]", re.I)

_cache = {"mtime": None, "size": None, "events": []}
_tok_cache = {}
_lock = threading.Lock()


# ---------------------------------------------------------------- đọc dữ liệu
def load_events():
    try:
        st = os.stat(LOG)
    except FileNotFoundError:
        return []
    with _lock:
        if _cache["mtime"] == st.st_mtime and _cache["size"] == st.st_size:
            return _cache["events"]
        evs = []
        with open(LOG, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    evs.append(json.loads(line))
                except ValueError:
                    pass
        _cache.update(mtime=st.st_mtime, size=st.st_size, events=evs)
        return evs


def transcript_usage(path):
    """Tổng token (input + cache ghi + output, không tính cache đọc) và model."""
    if not path:
        return None
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return None
    hit = _tok_cache.get(path)
    if hit and hit[0] == mt:
        return hit[1]
    seen, tokens, model = set(), 0, None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                m = e.get("message")
                if not isinstance(m, dict) or not m.get("usage"):
                    continue
                mid = m.get("id") or id(m)
                if mid in seen:
                    continue
                seen.add(mid)
                u = m["usage"]
                tokens += (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0) \
                    + (u.get("output_tokens") or 0)
                model = m.get("model") or model
    except OSError:
        return None
    res = {"tokens": tokens, "model": model}
    _tok_cache[path] = (mt, res)
    return res


def read_status(root, feature):
    p = os.path.join(root, "docs", "rd", feature, "STATUS.md")
    try:
        text = open(p, encoding="utf-8").read()
    except OSError:
        return None
    cur = re.search(r"Bước hiện tại:\s*(.+)", text)
    nxt = re.search(r"Bước tiếp theo:\s*(.+)", text)
    br = re.search(r"Branch:\s*(.+)", text)
    rows = []
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and line.strip().startswith("|") and not set(cells[0]) <= set("-: ") \
                and cells[0] not in ("Bước",):
            rows.append({"step": cells[0], "role": cells[1], "state": cells[2],
                         "date": cells[3] if len(cells) > 3 else "",
                         "note": cells[4] if len(cells) > 4 else ""})
    current = cur.group(1).strip() if cur else ""
    return {"feature": feature, "path": p, "current": current,
            "next": nxt.group(1).strip() if nxt else "",
            "branch": br.group(1).strip() if br else "",
            "gate": "⛔" in current, "rows": rows}


# ---------------------------------------------------------------- diễn giải
def base(p):
    return os.path.basename(str(p).rstrip("\\/")) or str(p)


def describe(tool, ti):
    ti = ti or {}
    if tool == "Read":
        return f"Đọc {base(ti.get('file_path', ''))}"
    if tool == "Write":
        return f"Viết {base(ti.get('file_path', ''))}"
    if tool == "Edit":
        return f"Sửa {base(ti.get('file_path', ''))}"
    if tool in ("Bash", "PowerShell"):
        return ti.get("description") or (ti.get("command") or "")[:80]
    if tool == "Grep":
        return f"Tìm “{ti.get('pattern', '')}”"
    if tool == "Glob":
        return f"Tìm file {ti.get('pattern', '')}"
    if tool == "Agent":
        return f"Giao việc: {ti.get('description', '')}"
    if tool == "Skill":
        return f"Dùng skill {ti.get('skill', '')}"
    if tool == "SubagentHandback":
        return "Bàn giao kết quả cho Team Lead"
    if tool in ("WebFetch", "WebSearch"):
        return f"Tra cứu web {ti.get('url', '') or ''}"
    return tool or ""


def build_state(session_filter=None):
    evs = load_events()
    sessions = {}
    for e in evs:
        sid = e.get("session_id") or "?"
        s = sessions.setdefault(sid, {"id": sid, "first": e["ts"], "last": e["ts"], "cwd": e.get("cwd"),
                                      "rd": False})
        s["last"] = e["ts"]
        if str(e.get("agent_type", "")).startswith("rd-") or \
                str((e.get("tool_input") or {}).get("subagent_type", "")).startswith("rd-"):
            s["rd"] = True
    if not sessions:
        return {"sessions": [], "session": None}

    if session_filter and session_filter in sessions:
        sid = session_filter
    else:
        rd = [s for s in sessions.values() if s["rd"]]
        sid = max(rd or sessions.values(), key=lambda s: s["last"])["id"]

    agents, pending_desc, log, features = {}, {}, [], {}
    main = {"activity": "", "ts": None, "waiting": False}
    pm = {"prompt": "", "ts": None}
    open_tools = {}

    for e in evs:
        if e.get("session_id") != sid:
            continue
        ev, ts = e.get("hook_event_name"), e["ts"]
        aid, atype = e.get("agent_id"), e.get("agent_type")
        ti = e.get("tool_input") or {}
        tool = e.get("tool_name")

        for v in (ti.get("file_path"), ti.get("path")):
            m = FEATURE_RE.match(str(v or ""))
            if m:
                features[(m.group(1), m.group(2))] = ts

        if ev == "PreToolUse" and tool == "Agent" and not aid:
            pending_desc[e.get("tool_use_id")] = ti
        if ev == "PostToolUse" and tool == "Agent" and not aid:
            r = e.get("tool_response") or {}
            if r.get("agentId"):
                a = agents.setdefault(r["agentId"], {"id": r["agentId"]})
                a["desc"] = ti.get("description", "")

        if ev == "SubagentStart" and aid:
            a = agents.setdefault(aid, {"id": aid})
            a.update(type=atype, start=ts, end=None, tools=0, activity="Nhận việc", status="running")
            log.append({"ts": ts, "who": atype, "text": "Bắt đầu làm việc", "kind": "start"})
        elif ev == "SubagentStop" and aid:
            a = agents.setdefault(aid, {"id": aid, "type": atype, "start": ts, "tools": 0})
            a.update(end=ts, status="done", transcript=e.get("agent_transcript_path"), activity="Đã xong")
            log.append({"ts": ts, "who": atype, "text": "Hoàn thành, bàn giao", "kind": "done"})
        elif ev == "PreToolUse":
            text = describe(tool, ti)
            if aid:
                a = agents.setdefault(aid, {"id": aid, "type": atype, "start": ts, "tools": 0,
                                            "status": "running"})
                a["tools"] = a.get("tools", 0) + 1
                a["activity"] = text
                a["activity_ts"] = ts
                open_tools[e.get("tool_use_id")] = aid
                if tool != "SubagentHandback":
                    log.append({"ts": ts, "who": atype, "text": text, "kind": "tool"})
            else:
                main.update(activity=text, ts=ts, waiting=False)
                log.append({"ts": ts, "who": "lead", "text": text, "kind": "tool"})
        elif ev == "UserPromptSubmit":
            pm.update(prompt=(e.get("prompt") or "")[:200], ts=ts)
            main.update(activity="Đọc tin nhắn của PM", ts=ts, waiting=False)
            log.append({"ts": ts, "who": "pm", "text": (e.get("prompt") or "")[:140], "kind": "pm"})
        elif ev == "Stop" and not aid:
            main.update(activity="Chờ PM trả lời", ts=ts, waiting=True)

    # gộp theo phòng (rd-N-…)
    rooms = {}
    for a in sorted(agents.values(), key=lambda a: a.get("start") or 0):
        t = a.get("type") or ""
        m = ROLE_RE.match(t)
        if not m:
            continue
        n = int(m.group(1))
        if a.get("transcript"):
            a["usage"] = transcript_usage(a["transcript"])
        r = rooms.setdefault(n, {"n": n, "type": t, "runs": []})
        r["runs"].append({k: a.get(k) for k in ("id", "desc", "start", "end", "status", "tools",
                                               "activity", "activity_ts", "usage")})
    for r in rooms.values():
        r["current"] = r["runs"][-1]

    status = None
    if features:
        (root, feat), _ = max(features.items(), key=lambda kv: kv[1])
        status = read_status(root, feat)

    others = [{"type": a.get("type"), "status": a.get("status"), "start": a.get("start"),
               "end": a.get("end")} for a in agents.values() if not ROLE_RE.match(a.get("type") or "")]

    return {
        "now": time.time(),
        "sessions": sorted(({"id": s["id"], "last": s["last"], "rd": s["rd"], "cwd": s["cwd"]}
                            for s in sessions.values()), key=lambda s: -s["last"])[:12],
        "session": sid,
        "rooms": rooms,
        "lead": main,
        "pm": pm,
        "status": status,
        "others": others[-5:],
        "log": log[-120:],
    }


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path, _, query = self.path.partition("?")
        if path in ("/", "/index.html"):
            try:
                body = open(INDEX, "rb").read()
            except OSError:
                return self._send(500, b"index.html missing", "text/plain")
            return self._send(200, body, "text/html; charset=utf-8")
        if path == "/api/state":
            params = dict(p.split("=", 1) for p in query.split("&") if "=" in p)
            try:
                data = build_state(params.get("session"))
                body = json.dumps(data, ensure_ascii=False).encode("utf-8")
                return self._send(200, body, "application/json; charset=utf-8")
            except Exception as ex:  # trả lỗi rõ ràng cho giao diện
                body = json.dumps({"error": str(ex)}).encode("utf-8")
                return self._send(500, body, "application/json")
        self._send(404, b"not found", "text/plain")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=4777)
    ap.add_argument("--no-open", action="store_true")
    args = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"RD Office đang chạy: {url}  (Ctrl+C để dừng)")
    if not args.no_open:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
