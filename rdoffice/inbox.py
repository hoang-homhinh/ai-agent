"""Hộp thư PM -> Team Lead (mục 6.6). append_message là hàm ghi inbox.jsonl duy nhất (BR-15)."""
import json
import os
import re
import secrets
import threading
import time

from .jsonl_reader import IncrementalJsonlReader
from .team import KEYS as TEAM_KEYS

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INBOX_PATH = os.path.join(HERE, "inbox.jsonl")
CURSOR_PATH = os.path.join(HERE, ".inbox_cursor.json")

ID_RE = re.compile(r"m\d{12}-[0-9a-f]{4}")
SUGGEST_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
ROLE_KEYS = tuple(k for k in TEAM_KEYS if k.startswith("rd-"))
KINDS = ("chat", "new_request", "approve", "feedback", "redo", "stop")
MAX_BODY = 16 * 1024
HEARTBEAT_SEC = 15

_lock = threading.Lock()


class ValidationError(ValueError):
    pass


def _text(body, key, lo, hi, required):
    v = body.get(key)
    if v is None or v == "":
        if required:
            raise ValidationError(f"Thiếu {key}")
        return None
    if not isinstance(v, str):
        raise ValidationError(f"{key} phải là chuỗi")
    v = v.strip()
    if required and len(v) < lo:
        raise ValidationError(f"Thiếu {key}")
    if len(v) > hi:
        raise ValidationError(f"{key} dài quá {hi} ký tự")
    return v or None


def normalize_role(role):
    """Nhận 'rd-3-dev' hoặc số 1..8; trả agent_type hoặc ném ValidationError."""
    if isinstance(role, bool):
        raise ValidationError("role không hợp lệ")
    if isinstance(role, int) and 1 <= role <= len(ROLE_KEYS):
        return ROLE_KEYS[role - 1]
    if isinstance(role, str) and role in ROLE_KEYS:
        return role
    raise ValidationError("role không hợp lệ")


def validate_message(body, known_features=(), active_gates=None):
    """body: dict từ JSON POST. known_features: tên feature đã biết.
    active_gates: dict feature -> (index, label) của chốt đang chờ.
    Trả dict đã chuẩn hóa (chưa có id/ts). Ném ValidationError nếu sai."""
    if not isinstance(body, dict):
        raise ValidationError("Body phải là object JSON")
    kind = body.get("kind")
    if kind not in KINDS:
        raise ValidationError("kind không hợp lệ")
    active_gates = active_gates or {}
    out = {"kind": kind, "feature": None, "role": None, "gate": None, "gate_label": None,
           "text": None, "title": None, "attachments": [], "feature_suggest": None}

    feature = body.get("feature")
    if feature in ("", None):
        feature = None
    elif not isinstance(feature, str) or feature not in known_features:
        raise ValidationError("feature không tồn tại")

    if kind == "chat":
        out["text"] = _text(body, "text", 1, 4000, True)
        out["feature"] = feature
        if body.get("role") not in (None, ""):
            out["role"] = normalize_role(body["role"])
    elif kind == "new_request":
        out["title"] = _text(body, "title", 1, 120, True)
        out["text"] = _text(body, "text", 1, 8000, True)
        att = body.get("attachments") or []
        if not isinstance(att, list) or len(att) > 5:
            raise ValidationError("attachments tối đa 5 đường dẫn")
        for a in att:
            if not isinstance(a, str) or not a.strip() or len(a) > 300:
                raise ValidationError("attachments: mỗi đường dẫn 1..300 ký tự")
        out["attachments"] = [a.strip() for a in att]
        sug = body.get("feature_suggest")
        if sug not in (None, ""):
            if not isinstance(sug, str) or not SUGGEST_RE.match(sug):
                raise ValidationError("Tên feature gợi ý chỉ gồm chữ thường, số, dấu gạch ngang")
            out["feature_suggest"] = sug
    elif kind in ("approve", "feedback"):
        if feature is None:
            raise ValidationError("Thiếu feature")
        out["feature"] = feature
        active = active_gates.get(feature)
        if kind == "approve":
            if not active:
                raise ValidationError("Feature này không có chốt đang chờ duyệt")
            gate = body.get("gate", active[0])
            if gate != active[0]:
                raise ValidationError("Chốt đã đổi, hãy tải lại trang")
            out["text"] = _text(body, "text", 1, 4000, False)
        else:
            out["text"] = _text(body, "text", 1, 4000, True)
        if active:
            out["gate"], out["gate_label"] = active[0], active[1]
    else:  # redo | stop
        if feature is None:
            raise ValidationError("Thiếu feature")
        out["feature"] = feature
        out["role"] = normalize_role(body.get("role"))
        out["text"] = _text(body, "text", 1, 4000, kind == "redo")
    return out


def new_id(now=None):
    t = time.localtime(now if now is not None else time.time())
    return "m" + time.strftime("%y%m%d%H%M%S", t) + "-" + secrets.token_hex(2)


def make_message(clean, session_id=None, now=None):
    now = time.time() if now is None else now
    msg = {"v": 1, "id": new_id(now), "ts": round(now, 3), "source": "dashboard"}
    msg.update(clean)
    msg["session_id"] = session_id
    return msg


def append_message(msg, path=INBOX_PATH):
    line = json.dumps(msg, ensure_ascii=False) + "\n"
    with _lock:
        with open(path, "a", encoding="utf-8", newline="\n") as f:
            f.write(line)
            f.flush()
    return msg


class InboxStore:
    """Đọc tăng dần inbox.jsonl; bỏ dòng hỏng."""

    def __init__(self, path=INBOX_PATH, cursor_path=CURSOR_PATH):
        self.path = path
        self.cursor_path = cursor_path
        self.reader = IncrementalJsonlReader(path)
        self.messages = []
        self.ids = set()

    def refresh(self):
        for line in self.reader.read_new():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if isinstance(d, dict) and isinstance(d.get("id"), str) and d["id"] not in self.ids:
                self.ids.add(d["id"])
                self.messages.append(d)
        return self.messages

    def cursor(self):
        try:
            with open(self.cursor_path, "r", encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def watcher(self, now):
        hb = self.cursor().get("heartbeat")
        if isinstance(hb, (int, float)) and not isinstance(hb, bool):
            return (now - hb <= HEARTBEAT_SEC), hb
        return False, None


def message_status(msg, main_events):
    """main_events: list dict {ts, name, session, command, prompt, text} của sự kiện main (đã sắp theo ts).
    -> {status, received_ts, received_session, reply}"""
    mid, mts = msg.get("id"), msg.get("ts") or 0
    recv = None
    for e in main_events:
        if e["ts"] < mts - 1:
            continue
        if e["name"] == "PreToolUse" and mid in (e.get("command") or ""):
            recv = e
            break
        if e["name"] == "UserPromptSubmit" and mid in (e.get("prompt") or ""):
            recv = e
            break
    res = {"status": "sent", "received_ts": None, "received_session": None, "reply": None}
    if not recv:
        return res
    res.update(status="received", received_ts=recv["ts"], received_session=recv["session"])
    for e in main_events:
        if e["name"] == "Stop" and e["session"] == recv["session"] and e["ts"] > recv["ts"]:
            text = e.get("text") or ""
            res["status"] = "replied"
            res["reply"] = {"ts": e["ts"], "text": text, "truncated": text.endswith("…")}
            break
    return res


def pending_approve_id(messages, statuses, feature, gate, gate_state):
    """Id tin approve mới nhất cùng feature+gate khi chốt chưa done và tin chưa replied, ngược lại None."""
    if gate_state == "done":
        return None
    for m in reversed(messages):
        if m.get("kind") == "approve" and m.get("feature") == feature and m.get("gate") == gate:
            st = statuses.get(m["id"])
            return m["id"] if st and st["status"] != "replied" else None
    return None
